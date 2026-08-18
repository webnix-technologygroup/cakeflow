.PHONY: up down logs migrate seed test reset
up:
	docker compose up --build -d

down:
	docker compose down
logs:
	docker compose logs -f
migrate:
	docker compose run --rm backend alembic upgrade head
seed:
	docker compose run --rm backend python -m app.seed
test:
	docker compose run --rm backend pytest -q
reset:
	docker compose down -v
