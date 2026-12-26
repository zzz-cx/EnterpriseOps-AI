package server

import (
	"context"
	"encoding/json"
	"log"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/enterpriseops-ai/tool-runner/internal/audit"
	"github.com/enterpriseops-ai/tool-runner/internal/auth"
	"github.com/enterpriseops-ai/tool-runner/internal/config"
	"github.com/enterpriseops-ai/tool-runner/internal/redact"
	"github.com/enterpriseops-ai/tool-runner/internal/tools"
	"github.com/google/uuid"
)

type Server struct {
	cfg        config.Config
	registry   *tools.Registry
	authorizer *auth.Authorizer
	limiter    *ConcurrencyLimiter
	audit      *audit.Logger
}

func New(cfg config.Config) *Server {
	var store auth.TicketStore
	if cfg.RedisURL != "" {
		rs, err := auth.NewRedisTicketStore(cfg.RedisURL)
		if err != nil {
			log.Printf("redis ticket store init failed: %v", err)
		} else {
			store = rs
		}
	}
	return NewWithDeps(
		cfg,
		tools.NewRegistryFromConfig(cfg),
		auth.NewAuthorizer(store, cfg.AllowedNamespaces),
		NewConcurrencyLimiter(cfg.RateLimitQPS, cfg.RateLimitBurst, cfg.MaxConcurrent),
		audit.NewLogger(cfg.AuditLogPath, 200),
	)
}

// NewWithDeps allows injecting fake K8s/Prometheus registries and in-memory ticket stores in tests.
func NewWithDeps(
	cfg config.Config,
	reg *tools.Registry,
	authorizer *auth.Authorizer,
	limiter *ConcurrencyLimiter,
	aud *audit.Logger,
) *Server {
	return &Server{
		cfg:        cfg,
		registry:   reg,
		authorizer: authorizer,
		limiter:    limiter,
		audit:      aud,
	}
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", s.handleHealth)
	mux.HandleFunc("GET /v1/tools", s.handleListTools)
	mux.HandleFunc("POST /v1/tools/invoke", s.handleInvoke)
	mux.HandleFunc("GET /v1/audit", s.handleListAudit)
	return s.authMiddleware(mux)
}

func (s *Server) ListenAndServe(addr string) error {
	return http.ListenAndServe(addr, s.Handler())
}

func (s *Server) authMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/health" {
			next.ServeHTTP(w, r)
			return
		}
		token := r.Header.Get("X-Tool-Token")
		if token == "" || token != s.cfg.SharedToken {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		next.ServeHTTP(w, r)
	})
}

func (s *Server) handleHealth(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"status":     "ok",
		"service":    "tool-runner",
		"kubeconfig": s.cfg.KubeconfigPath != "",
		"prometheus": s.cfg.PrometheusURL != "",
		"default_ns": s.cfg.DefaultNS,
	})
}

func (s *Server) handleListTools(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{"tools": s.registry.List()})
}

func (s *Server) handleListAudit(w http.ResponseWriter, r *http.Request) {
	limit := 50
	if raw := r.URL.Query().Get("limit"); raw != "" {
		if n, err := strconv.Atoi(raw); err == nil && n > 0 {
			limit = n
		}
	}
	writeJSON(w, http.StatusOK, map[string]any{"entries": s.audit.Recent(limit)})
}

type invokeRequest struct {
	Tool           string         `json:"tool"`
	Args           map[string]any `json:"args"`
	ApprovalTicket string         `json:"approval_ticket,omitempty"`
	TraceID        string         `json:"trace_id,omitempty"`
}

func (s *Server) handleInvoke(w http.ResponseWriter, r *http.Request) {
	var req invokeRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "invalid json", http.StatusBadRequest)
		return
	}
	if req.Args == nil {
		req.Args = map[string]any{}
	}
	if req.ApprovalTicket == "" {
		req.ApprovalTicket = strings.TrimSpace(r.Header.Get("X-Approval-Ticket"))
	}
	if req.TraceID == "" {
		req.TraceID = strings.TrimSpace(r.Header.Get("X-Trace-ID"))
	}

	ctx := r.Context()
	if s.cfg.RequestTimeout > 0 {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, s.cfg.RequestTimeout)
		defer cancel()
	}

	release, err := s.limiter.Acquire(ctx)
	if err != nil {
		writeJSON(w, http.StatusTooManyRequests, map[string]any{
			"ok":           false,
			"tool":         req.Tool,
			"latency_ms":   0,
			"evidence_ref": uuid.NewString(),
			"error":        err.Error(),
		})
		return
	}
	defer release()

	started := time.Now()
	evRef := "ev_" + strings.ReplaceAll(uuid.NewString(), "-", "")[:16]
	ns := extractNamespace(req.Args, s.cfg.DefaultNS)
	meta, known := s.registry.GetMeta(req.Tool)
	risk := string(tools.RiskRead)
	if known {
		risk = string(meta.RiskLevel)
	}

	var ticketPayload *auth.TicketPayload
	var argsHash string
	if known && (meta.RiskLevel == tools.RiskHigh || meta.RiskLevel == tools.RiskCritical) {
		ticketPayload, argsHash, err = s.authorizer.VerifyWrite(ctx, req.ApprovalTicket, req.Tool, ns, req.Args)
		if err != nil {
			latency := time.Since(started).Milliseconds()
			s.audit.Record(audit.Entry{
				EvidenceRef: evRef,
				TraceID:     req.TraceID,
				Tool:        req.Tool,
				RiskLevel:   risk,
				Namespace:   ns,
				ArgsSHA256:  argsHash,
				LatencyMs:   latency,
				OK:          false,
				Error:       err.Error(),
			})
			writeJSON(w, http.StatusForbidden, map[string]any{
				"ok":           false,
				"tool":         req.Tool,
				"latency_ms":   latency,
				"evidence_ref": evRef,
				"error":        err.Error(),
			})
			return
		}
	}

	data, err := s.registry.Invoke(ctx, req.Tool, req.Args)
	latency := time.Since(started).Milliseconds()
	redactedData := redact.Value(data)

	entry := audit.Entry{
		EvidenceRef: evRef,
		TraceID:     req.TraceID,
		Tool:        req.Tool,
		RiskLevel:   risk,
		Namespace:   ns,
		ArgsSHA256:  argsHash,
		LatencyMs:   latency,
		OK:          err == nil,
	}
	if ticketPayload != nil {
		entry.ApprovalID = ticketPayload.ApprovalID
		entry.Approver = ticketPayload.Approver
	}
	if m, ok := redactedData.(map[string]any); ok {
		if bs, ok := m["before_state"].(map[string]any); ok {
			entry.BeforeState = bs
		}
		if as, ok := m["after_state"].(map[string]any); ok {
			entry.AfterState = as
		}
		if v, ok := m["verified"].(bool); ok {
			entry.Verified = &v
		}
	}
	if err != nil {
		entry.Error = redact.Text(err.Error())
		s.audit.Record(entry)
		writeJSON(w, http.StatusBadRequest, map[string]any{
			"ok":           false,
			"tool":         req.Tool,
			"latency_ms":   latency,
			"evidence_ref": evRef,
			"error":        entry.Error,
		})
		return
	}

	s.audit.Record(entry)
	writeJSON(w, http.StatusOK, map[string]any{
		"ok":           true,
		"tool":         req.Tool,
		"latency_ms":   latency,
		"data":         redactedData,
		"evidence_ref": evRef,
		"error":        nil,
	})
}

func extractNamespace(args map[string]any, fallback string) string {
	if v, ok := args["namespace"].(string); ok && strings.TrimSpace(v) != "" {
		return strings.TrimSpace(v)
	}
	return fallback
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}
