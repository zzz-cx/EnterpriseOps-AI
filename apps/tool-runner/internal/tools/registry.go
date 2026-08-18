package tools

import (
	"context"
	"fmt"
	"sort"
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

// DefaultRegistry registers stub tools. Real K8s/Prom/Loki handlers land in Phase 3.
func DefaultRegistry() *Registry {
	r := NewRegistry()
	r.Register(Meta{
		Name:        "ping",
		Description: "Health/echo stub tool for wiring checks",
		RiskLevel:   RiskRead,
	}, func(_ context.Context, args map[string]any) (any, error) {
		return map[string]any{"pong": true, "args": args}, nil
	})
	r.Register(Meta{
		Name:        "k8s.get_pod",
		Description: "Get pod status (stub)",
		RiskLevel:   RiskRead,
	}, func(_ context.Context, args map[string]any) (any, error) {
		return map[string]any{
			"stub":      true,
			"namespace": args["namespace"],
			"name":      args["name"],
			"phase":     "Unknown",
			"note":      "Implement with client-go in Phase 3",
		}, nil
	})
	return r
}
