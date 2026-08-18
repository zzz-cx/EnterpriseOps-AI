.PHONY: help compose-up compose-down api web tool-runner proto lint

help:
	@echo "Targets: compose-up | compose-down | api | web | tool-runner | proto"

compose-up:
	docker compose -f deploy/compose/docker-compose.yml up -d

compose-down:
	docker compose -f deploy/compose/docker-compose.yml down

api:
	cd apps/api && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

web:
	cd apps/web && pnpm dev

tool-runner:
	cd apps/tool-runner && go run ./cmd/server

proto:
	@echo "TODO: generate stubs from packages/proto (buf/protoc)"
