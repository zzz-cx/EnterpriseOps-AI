package config

import (
	"os"
	"strconv"
	"strings"
	"time"
)

type Config struct {
	Env               string
	HTTPAddr          string
	SharedToken       string
	KubeconfigPath    string
	KubeContext       string
	DefaultNS         string
	RequestTimeout    time.Duration
	PrometheusURL     string
	PromMaxWindowMin  int
	PromMaxSeries     int
	RedisURL          string
	AllowedNamespaces []string
	RateLimitQPS      float64
	RateLimitBurst    int
	MaxConcurrent     int
	ScaleMinReplicas  int32
	ScaleMaxReplicas  int32
	VerifyTimeout     time.Duration
	AuditLogPath      string
}

func Load() Config {
	timeoutSec := envInt("TOOL_RUNNER_K8S_TIMEOUT_SEC", 30)
	verifySec := envInt("TOOL_RUNNER_VERIFY_TIMEOUT_SEC", 45)
	qps, err := strconv.ParseFloat(getenv("TOOL_RUNNER_RATE_QPS", "10"), 64)
	if err != nil || qps <= 0 {
		qps = 10
	}
	var allowedNS []string
	if raw := strings.TrimSpace(os.Getenv("TOOL_RUNNER_ALLOWED_NAMESPACES")); raw != "" {
		for _, p := range strings.Split(raw, ",") {
			if s := strings.TrimSpace(p); s != "" {
				allowedNS = append(allowedNS, s)
			}
		}
	}
	return Config{
		Env:               getenv("APP_ENV", "development"),
		HTTPAddr:          getenv("TOOL_RUNNER_HTTP_ADDR", ":8081"),
		SharedToken:       getenv("TOOL_RUNNER_SHARED_TOKEN", "dev-tool-token"),
		KubeconfigPath:    getenv("KUBECONFIG", getenv("TOOL_RUNNER_KUBECONFIG", "")),
		KubeContext:       getenv("TOOL_RUNNER_KUBE_CONTEXT", ""),
		DefaultNS:         getenv("TOOL_RUNNER_DEFAULT_NAMESPACE", "default"),
		RequestTimeout:    time.Duration(timeoutSec) * time.Second,
		PrometheusURL:     strings.TrimSpace(os.Getenv("PROMETHEUS_URL")),
		PromMaxWindowMin:  envInt("PROMETHEUS_MAX_WINDOW_MIN", 60),
		PromMaxSeries:     envInt("PROMETHEUS_MAX_SERIES", 20),
		RedisURL:          getenv("REDIS_URL", "redis://localhost:6379/0"),
		AllowedNamespaces: allowedNS,
		RateLimitQPS:      qps,
		RateLimitBurst:    envInt("TOOL_RUNNER_RATE_BURST", 20),
		MaxConcurrent:     envInt("TOOL_RUNNER_MAX_CONCURRENT", 16),
		ScaleMinReplicas:  int32(envInt("TOOL_RUNNER_SCALE_MIN_REPLICAS", 1)),
		ScaleMaxReplicas:  int32(envInt("TOOL_RUNNER_SCALE_MAX_REPLICAS", 10)),
		VerifyTimeout:     time.Duration(verifySec) * time.Second,
		AuditLogPath:      strings.TrimSpace(os.Getenv("TOOL_RUNNER_AUDIT_LOG_PATH")),
	}
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func envInt(key string, fallback int) int {
	v, err := strconv.Atoi(getenv(key, ""))
	if err != nil || v <= 0 {
		return fallback
	}
	return v
}
