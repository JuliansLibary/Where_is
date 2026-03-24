.PHONY: help up down build logs shell-backend shell-db migrate seed clean reset

# ──────────────────────────────────────────────────────────────
# Help
# ──────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  Where_is – Makefile Targets"
	@echo "  ─────────────────────────────────────────────────"
	@echo "  make up           Start all services"
	@echo "  make up-mock      Start with mock camera (no real RTSP)"
	@echo "  make down         Stop all services"
	@echo "  make build        Rebuild all Docker images"
	@echo "  make logs         Follow logs for all services"
	@echo "  make logs-b       Follow backend logs only"
	@echo "  make logs-v       Follow vision pipeline logs only"
	@echo "  make logs-s       Follow voice service logs only"
	@echo "  make migrate      Run database migrations"
	@echo "  make seed         Seed default categories"
	@echo "  make shell-db     Open psql shell"
	@echo "  make shell-b      Open backend shell"
	@echo "  make clean        Remove containers and volumes (DESTRUCTIVE)"
	@echo "  make reset        Full reset: stop, remove, rebuild, start"
	@echo ""

# ──────────────────────────────────────────────────────────────
# Core
# ──────────────────────────────────────────────────────────────
up:
	@cp -n .env.example .env 2>/dev/null || true
	docker compose up -d

up-mock:
	@cp -n .env.example .env 2>/dev/null || true
	MOCK_MODE=true docker compose up -d

down:
	docker compose down

build:
	docker compose build --no-cache

restart:
	docker compose restart

# ──────────────────────────────────────────────────────────────
# Logs
# ──────────────────────────────────────────────────────────────
logs:
	docker compose logs -f

logs-b:
	docker compose logs -f backend

logs-v:
	docker compose logs -f vision

logs-s:
	docker compose logs -f voice

logs-f:
	docker compose logs -f frontend

# ──────────────────────────────────────────────────────────────
# Database
# ──────────────────────────────────────────────────────────────
migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -c "from app.startup import seed_categories; import asyncio; asyncio.run(seed_categories())"

shell-db:
	docker compose exec db psql -U ${POSTGRES_USER:-whereis} ${POSTGRES_DB:-whereis}

# ──────────────────────────────────────────────────────────────
# Shells
# ──────────────────────────────────────────────────────────────
shell-b:
	docker compose exec backend bash

shell-v:
	docker compose exec vision bash

# ──────────────────────────────────────────────────────────────
# Cleanup
# ──────────────────────────────────────────────────────────────
clean:
	@echo "WARNING: This will delete all data volumes!"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ]
	docker compose down -v --remove-orphans

reset: down build up
	@echo "Reset complete."
