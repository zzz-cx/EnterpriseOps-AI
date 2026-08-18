package main

import (
	"log"
	"os"

	"github.com/enterpriseops-ai/tool-runner/internal/config"
	"github.com/enterpriseops-ai/tool-runner/internal/server"
)

func main() {
	cfg := config.Load()
	srv := server.New(cfg)
	addr := cfg.HTTPAddr
	if addr == "" {
		addr = ":8081"
	}
	log.Printf("tool-runner listening on %s (env=%s)", addr, cfg.Env)
	if err := srv.ListenAndServe(addr); err != nil {
		log.Printf("server stopped: %v", err)
		os.Exit(1)
	}
}
