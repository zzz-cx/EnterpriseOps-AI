package tools

import (
	"context"
	"fmt"
	"log"
	"sort"

	"github.com/enterpriseops-ai/tool-runner/internal/config"
	"github.com/enterpriseops-ai/tool-runner/internal/tools/k8s"
	"github.com/enterpriseops-ai/tool-runner/internal/tools/prom"
)

type RiskLevel string

const (
	RiskRead     RiskLevel = "read"
	RiskLow      RiskLevel = "low"
	RiskHigh     RiskLevel = "high"
	RiskCritical RiskLevel = "critical"
)

type Meta struct {
	Name        string    `json:"name"`
	Description string    `json:"description"`
	RiskLevel   RiskLevel `json:"risk_level"`
}

type Handler func(ctx context.Context, args map[string]any) (any, error)

type Registry struct {
	meta     map[string]Meta
	handlers map[string]Handler
}

func NewRegistry() *Registry {
	return &Registry{
		meta:     map[string]Meta{},
		handlers: map[string]Handler{},
	}
}

func (r *Registry) Register(m Meta, h Handler) {
	r.meta[m.Name] = m
	r.handlers[m.Name] = h
}

func (r *Registry) GetMeta(name string) (Meta, bool) {
	m, ok := r.meta[name]
	return m, ok
}

func (r *Registry) List() []Meta {
	out := make([]Meta, 0, len(r.meta))
	for _, m := range r.meta {
		out = append(out, m)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out
}

func (r *Registry) Invoke(ctx context.Context, name string, args map[string]any) (any, error) {
	h, ok := r.handlers[name]
	if !ok {
		return nil, fmt.Errorf("unknown tool: %s", name)
	}
	return h(ctx, args)
}

// NewRegistryFromConfig builds ping + K8s (read & controlled write) + Prometheus read tools.
func NewRegistryFromConfig(cfg config.Config) *Registry {
	r := NewRegistry()
	r.Register(Meta{
		Name:        "ping",
		Description: "Health/echo stub tool for wiring checks",
		RiskLevel:   RiskRead,
	}, func(_ context.Context, args map[string]any) (any, error) {
		return map[string]any{"pong": true, "args": args}, nil
	})

	registerProm(r, cfg)

	var client *k8s.Client
	var err error
	if cfg.KubeconfigPath != "" {
		client, err = k8s.NewFromKubeconfig(cfg.KubeconfigPath, cfg.KubeContext, cfg.DefaultNS)
	} else {
		client, err = k8s.NewInCluster(cfg.DefaultNS)
		if err != nil {
			log.Printf("k8s client unavailable (set KUBECONFIG for VM cluster): %v", err)
			registerK8sStubs(r)
			return r
		}
	}
	if err != nil {
		log.Printf("k8s client init failed: %v", err)
		registerK8sStubs(r)
		return r
	}
	client.WritePolicy = k8s.WritePolicy{
		MinReplicas:   cfg.ScaleMinReplicas,
		MaxReplicas:   cfg.ScaleMaxReplicas,
		VerifyTimeout: cfg.VerifyTimeout,
	}
	log.Printf("k8s client ready (default_ns=%s kubeconfig=%s)", cfg.DefaultNS, cfg.KubeconfigPath)
	registerK8sLive(r, client)
	return r
}

func registerProm(r *Registry, cfg config.Config) {
	if cfg.PrometheusURL != "" {
		pc := prom.NewClient(cfg.PrometheusURL, cfg.DefaultNS, cfg.PromMaxWindowMin, cfg.PromMaxSeries, cfg.RequestTimeout)
		r.Register(Meta{
			Name:        "prom.query_pod_metrics",
			Description: "Query pod CPU cores, memory working set bytes, and restarts from Prometheus (bounded window/series)",
			RiskLevel:   RiskRead,
		}, pc.QueryPodMetrics)
		r.Register(Meta{
			Name:        "prom.query_http_error_rate",
			Description: "Query HTTP 5xx error ratio and P95 latency from Prometheus (bounded window/series)",
			RiskLevel:   RiskRead,
		}, pc.QueryHTTPErrorRate)
		log.Printf("prometheus client ready (url=%s max_window=%dm max_series=%d)", cfg.PrometheusURL, cfg.PromMaxWindowMin, cfg.PromMaxSeries)
		return
	}
	for _, n := range []string{"prom.query_pod_metrics", "prom.query_http_error_rate"} {
		name := n
		r.Register(Meta{
			Name:        name,
			Description: name + " (stub — PROMETHEUS_URL not configured)",
			RiskLevel:   RiskRead,
		}, func(_ context.Context, args map[string]any) (any, error) {
			return map[string]any{
				"stub": true,
				"tool": name,
				"args": args,
				"note": "Set PROMETHEUS_URL to enable live Prometheus metric queries",
			}, nil
		})
	}
}

func registerK8sLive(r *Registry, c *k8s.Client) {
	r.Register(Meta{
		Name:        "k8s.list_pods",
		Description: "List pods in a namespace (phase/ready/restarts)",
		RiskLevel:   RiskRead,
	}, c.ListPods)
	r.Register(Meta{
		Name:        "k8s.get_pod",
		Description: "Get one pod status and container states",
		RiskLevel:   RiskRead,
	}, c.GetPod)
	r.Register(Meta{
		Name:        "k8s.get_events",
		Description: "List namespace events, optional workload filter",
		RiskLevel:   RiskRead,
	}, c.GetEvents)
	r.Register(Meta{
		Name:        "k8s.get_logs",
		Description: "Get pod logs (tail_lines, previous supported; redacted & bounded)",
		RiskLevel:   RiskRead,
	}, c.GetLogs)
	r.Register(Meta{
		Name:        "k8s.get_deployment",
		Description: "Get deployment replica/image summary",
		RiskLevel:   RiskRead,
	}, c.GetDeployment)
	r.Register(Meta{
		Name:        "k8s.restart_deployment",
		Description: "Trigger rolling restart of a Deployment (requires one-time approval ticket)",
		RiskLevel:   RiskHigh,
	}, c.RestartDeployment)
	r.Register(Meta{
		Name:        "k8s.scale_deployment",
		Description: "Scale a Deployment within min/max replica guardrails (requires one-time approval ticket)",
		RiskLevel:   RiskHigh,
	}, c.ScaleDeployment)
}

func registerK8sStubs(r *Registry) {
	readStubs := []string{
		"k8s.list_pods", "k8s.get_pod", "k8s.get_events", "k8s.get_logs", "k8s.get_deployment",
	}
	for _, n := range readStubs {
		name := n
		r.Register(Meta{
			Name:        name,
			Description: name + " (stub — kubeconfig not configured)",
			RiskLevel:   RiskRead,
		}, func(_ context.Context, args map[string]any) (any, error) {
			return map[string]any{
				"stub": true,
				"tool": name,
				"args": args,
				"note": "Set KUBECONFIG to your VM cluster kubeconfig (see scripts/fetch-kubeconfig.ps1)",
			}, nil
		})
	}
	writeStubs := []string{"k8s.restart_deployment", "k8s.scale_deployment"}
	for _, n := range writeStubs {
		name := n
		r.Register(Meta{
			Name:        name,
			Description: name + " (requires approval ticket; kubeconfig not configured)",
			RiskLevel:   RiskHigh,
		}, func(_ context.Context, _ map[string]any) (any, error) {
			return nil, fmt.Errorf("%s unavailable: kubeconfig not configured", name)
		})
	}
}
