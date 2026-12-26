package prom

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestQueryPodMetricsAndClamping(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_ = json.NewEncoder(w).Encode(map[string]any{
			"status": "success",
			"data": map[string]any{
				"resultType": "vector",
				"result": []map[string]any{
					{"metric": map[string]string{"pod": "payment-1"}, "value": []any{1700000000, "0.42"}},
					{"metric": map[string]string{"pod": "payment-2"}, "value": []any{1700000000, "0.31"}},
					{"metric": map[string]string{"pod": "payment-3"}, "value": []any{1700000000, "0.20"}},
				},
			},
		})
	}))
	defer srv.Close()

	c := NewClient(srv.URL, "default", 30, 2, 5*time.Second)
	res, err := c.QueryPodMetrics(context.Background(), map[string]any{
		"namespace":      "ops-lab",
		"workload":       "payment",
		"window_minutes": 999, // should clamp to 30
		"max_series":     50,  // should clamp to 2
	})
	if err != nil {
		t.Fatalf("QueryPodMetrics error: %v", err)
	}
	m := res.(map[string]any)
	if m["window_minutes"].(int) != 30 {
		t.Fatalf("expected clamped window 30, got %v", m["window_minutes"])
	}
	if m["truncated"].(bool) != true {
		t.Fatalf("expected truncated=true when series > max_series")
	}
	cpu := m["cpu_cores"].([]map[string]any)
	if len(cpu) != 2 {
		t.Fatalf("expected 2 series, got %d", len(cpu))
	}
}

func TestRejectsPromQLInjection(t *testing.T) {
	c := NewClient("http://127.0.0.1:9090", "default", 30, 10, time.Second)
	_, err := c.QueryHTTPErrorRate(context.Background(), map[string]any{
		"namespace": `default"} or up{job="secret`,
	})
	if err == nil {
		t.Fatalf("expected error on malicious label value")
	}
}
