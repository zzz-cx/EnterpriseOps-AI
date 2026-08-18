package config

import "os"

type Config struct {
	Env         string
	HTTPAddr    string
	SharedToken string
}

func Load() Config {
	return Config{
		Env:         getenv("APP_ENV", "development"),
		HTTPAddr:    getenv("TOOL_RUNNER_HTTP_ADDR", ":8081"),
		SharedToken: getenv("TOOL_RUNNER_SHARED_TOKEN", "dev-tool-token"),
	}
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
