package server

import (
	"encoding/json"
	"net/http"
	"time"

	"github.com/enterpriseops-ai/tool-runner/internal/config"
	"github.com/enterpriseops-ai/tool-runner/internal/tools"
	"github.com/google/uuid"
)

type Server struct {
	cfg      config.Config
	registry *tools.Registry
}

func New(cfg config.Config) *Server {
	return &Server{
		cfg:      cfg,
		registry: tools.DefaultRegistry(),
	}
}

func (s *Server) ListenAndServe(addr string) error {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", s.handleHealth)
	mux.HandleFunc("GET /v1/tools", s.handleListTools)
	mux.HandleFunc("POST /v1/tools/invoke", s.handleInvoke)
	return http.ListenAndServe(addr, s.authMiddleware(mux))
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
	writeJSON(w, http.StatusOK, map[string]string{
		"status":  "ok",
		"service": "tool-runner",
	})
}

func (s *Server) handleListTools(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{"tools": s.registry.List()})
}

type invokeRequest struct {
	Tool string         `json:"tool"`
	Args map[string]any `json:"args"`
}

func (s *Server) handleInvoke(w http.ResponseWriter, r *http.Request) {
	var req invokeRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "invalid json", http.StatusBadRequest)
		return
	}
	started := time.Now()
	data, err := s.registry.Invoke(r.Context(), req.Tool, req.Args)
	latency := time.Since(started).Milliseconds()
	if err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]any{
			"ok":           false,
			"tool":         req.Tool,
			"latency_ms":   latency,
			"evidence_ref": uuid.NewString(),
			"error":        err.Error(),
		})
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"ok":           true,
		"tool":         req.Tool,
		"latency_ms":   latency,
		"data":         data,
		"evidence_ref": uuid.NewString(),
		"error":        nil,
	})
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}
