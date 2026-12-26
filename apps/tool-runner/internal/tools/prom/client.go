package prom

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"regexp"
	"strconv"
	"strings"
	"time"
)

var safeLabelRe = regexp.MustCompile(`^[a-zA-Z0-9._:/-]{1,128}$`)

// Client queries a Prometheus HTTP API with strict window and series caps.
type Client struct {
	BaseURL      string
	HTTPClient   *http.Client
	MaxWindowMin int
	MaxSeries    int
	DefaultNS    string
}

// NewClient constructs a bounded read-only Prometheus client.
func NewClient(baseURL, defaultNS string, maxWindowMin, maxSeries int, timeout time.Duration) *Client {
	if maxWindowMin <= 0 || maxWindowMin > 360 {
		maxWindowMin = 60
	}
	if maxSeries <= 0 || maxSeries > 50 {
		maxSeries = 20
	}
	if timeout <= 0 {
		timeout = 15 * time.Second
	}
	if defaultNS == "" {
		defaultNS = "default"
	}
	return &Client{
		BaseURL:      strings.TrimRight(baseURL, "/"),
		HTTPClient:   &http.Client{Timeout: timeout},
		MaxWindowMin: maxWindowMin,
		MaxSeries:    maxSeries,
		DefaultNS:    defaultNS,
	}
}

type promResponse struct {
	Status string `json:"status"`
	Error  string `json:"error"`
	Data   struct {
		ResultType string       `json:"resultType"`
		Result     []promSeries `json:"result"`
	} `json:"data"`
}

type promSeries struct {
	Metric map[string]string `json:"metric"`
	Value  []any             `json:"value,omitempty"`
}

func sanitizeLabel(v string) (string, error) {
	v = strings.TrimSpace(v)
	if v == "" {
		return "", nil
	}
	if !safeLabelRe.MatchString(v) {
		return "", fmt.Errorf("invalid label value %q: disallowed characters", v)
	}
	return v, nil
}

func (c *Client) clampWindow(args map[string]any) int {
	win := intArg(args, "window_minutes", 15)
	if win <= 0 {
		win = 15
	}
	if win > c.MaxWindowMin {
		win = c.MaxWindowMin
	}
	return win
}

func (c *Client) clampLimit(args map[string]any) int {
	lim := intArg(args, "max_series", c.MaxSeries)
	if lim <= 0 || lim > c.MaxSeries {
		lim = c.MaxSeries
	}
	return lim
}

func (c *Client) instantQuery(ctx context.Context, expr string, maxSeries int) ([]map[string]any, bool, error) {
	u, err := url.Parse(c.BaseURL + "/api/v1/query")
	if err != nil {
		return nil, false, err
	}
	q := u.Query()
	q.Set("query", expr)
	u.RawQuery = q.Encode()

	req, err := http.NewRequestWithContext(ctx, http.MethodGet, u.String(), nil)
	if err != nil {
		return nil, false, err
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return nil, false, fmt.Errorf("prometheus request failed: %w", err)
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(io.LimitReader(resp.Body, 512*1024))
	if err != nil {
		return nil, false, err
	}
	if resp.StatusCode != http.StatusOK {
		return nil, false, fmt.Errorf("prometheus HTTP %d: %s", resp.StatusCode, strings.TrimSpace(string(body)))
	}
	var pr promResponse
	if err := json.Unmarshal(body, &pr); err != nil {
		return nil, false, fmt.Errorf("prometheus decode: %w", err)
	}
	if pr.Status != "success" {
		return nil, false, fmt.Errorf("prometheus error: %s", pr.Error)
	}

	truncated := false
	results := pr.Data.Result
	if len(results) > maxSeries {
		results = results[:maxSeries]
		truncated = true
	}

	out := make([]map[string]any, 0, len(results))
	for _, s := range results {
		val := ""
		if len(s.Value) >= 2 {
			val = fmt.Sprint(s.Value[1])
		}
		out = append(out, map[string]any{
			"metric": s.Metric,
			"value":  val,
		})
	}
	return out, truncated, nil
}

// QueryPodMetrics queries CPU usage (cores), memory working set (bytes), and restart increase
// for pods in a namespace (optionally filtered by workload prefix).
func (c *Client) QueryPodMetrics(ctx context.Context, args map[string]any) (any, error) {
	ns, err := sanitizeLabel(strArg(args, "namespace", c.DefaultNS))
	if err != nil {
		return nil, err
	}
	workload, err := sanitizeLabel(strArg(args, "workload", strArg(args, "pod", "")))
	if err != nil {
		return nil, err
	}
	win := c.clampWindow(args)
	limit := c.clampLimit(args)

	podFilter := fmt.Sprintf(`namespace="%s"`, ns)
	if workload != "" {
		podFilter += fmt.Sprintf(`,pod=~"%s.*"`, workload)
	}

	cpuExpr := fmt.Sprintf(`topk(%d, sum by (pod) (rate(container_cpu_usage_seconds_total{%s,container!="",image!=""}[%dm])))`, limit, podFilter, win)
	memExpr := fmt.Sprintf(`topk(%d, sum by (pod) (container_memory_working_set_bytes{%s,container!="",image!=""}))`, limit, podFilter)
	restartExpr := fmt.Sprintf(`topk(%d, sum by (pod) (increase(kube_pod_container_status_restarts_total{%s}[%dm])))`, limit, podFilter, win)

	cpu, cpuTrunc, err := c.instantQuery(ctx, cpuExpr, limit)
	if err != nil {
		return nil, err
	}
	mem, memTrunc, err := c.instantQuery(ctx, memExpr, limit)
	if err != nil {
		return nil, err
	}
	restarts, rstTrunc, err := c.instantQuery(ctx, restartExpr, limit)
	if err != nil {
		return nil, err
	}

	return map[string]any{
		"namespace":      ns,
		"workload":       workload,
		"window_minutes": win,
		"max_series":     limit,
		"truncated":      cpuTrunc || memTrunc || rstTrunc,
		"cpu_cores":      cpu,
		"memory_bytes":   mem,
		"restarts":       restarts,
	}, nil
}

// QueryHTTPErrorRate queries HTTP 5xx error ratio and P95 request latency for a namespace/service.
func (c *Client) QueryHTTPErrorRate(ctx context.Context, args map[string]any) (any, error) {
	ns, err := sanitizeLabel(strArg(args, "namespace", c.DefaultNS))
	if err != nil {
		return nil, err
	}
	service, err := sanitizeLabel(strArg(args, "service", strArg(args, "workload", "")))
	if err != nil {
		return nil, err
	}
	win := c.clampWindow(args)
	limit := c.clampLimit(args)

	selector := fmt.Sprintf(`namespace="%s"`, ns)
	if service != "" {
		selector += fmt.Sprintf(`,service=~".*%s.*"`, service)
	}

	errRateExpr := fmt.Sprintf(
		`topk(%d, sum by (service) (rate(http_requests_total{%s,status=~"5.."}[%dm])) / clamp_min(sum by (service) (rate(http_requests_total{%s}[%dm])), 1e-9))`,
		limit, selector, win, selector, win,
	)
	p95Expr := fmt.Sprintf(
		`topk(%d, histogram_quantile(0.95, sum by (service, le) (rate(http_request_duration_seconds_bucket{%s}[%dm]))))`,
		limit, selector, win,
	)

	errRate, errTrunc, err := c.instantQuery(ctx, errRateExpr, limit)
	if err != nil {
		return nil, err
	}
	p95, p95Trunc, err := c.instantQuery(ctx, p95Expr, limit)
	if err != nil {
		return nil, err
	}

	return map[string]any{
		"namespace":        ns,
		"service":          service,
		"window_minutes":   win,
		"max_series":       limit,
		"truncated":        errTrunc || p95Trunc,
		"error_5xx_ratio":  errRate,
		"latency_p95_secs": p95,
	}, nil
}

func strArg(args map[string]any, key, fallback string) string {
	if v, ok := args[key]; ok {
		if s, ok := v.(string); ok && s != "" {
			return s
		}
	}
	return fallback
}

func intArg(args map[string]any, key string, fallback int) int {
	if v, ok := args[key]; ok {
		switch t := v.(type) {
		case float64:
			return int(t)
		case int:
			return t
		case int64:
			return int(t)
		case string:
			if n, err := strconv.Atoi(t); err == nil {
				return n
			}
		}
	}
	return fallback
}
