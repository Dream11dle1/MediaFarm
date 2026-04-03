.PHONY: run single-video dry-run test clean docker-build docker-run

NICHE ?= space_facts
LANG ?= ru
MODERATION ?= false

# Run full pipeline
run:
	python -m src.orchestrator --config config/settings.yaml

# Generate a single video
single-video:
	python -m src.orchestrator --count 1 --niche $(NICHE) --lang $(LANG)

# Dry run (generate without publishing)
dry-run:
	python -m src.orchestrator --dry-run

# Run with moderation
moderation:
	python -m src.orchestrator --moderation

# Run tests
test:
	python -m pytest tests/ -v

# Clean temp files and outputs
clean:
	rm -rf output/.tmp
	rm -rf __pycache__ src/__pycache__ src/**/__pycache__

# Docker
docker-build:
	docker compose build

docker-run:
	docker compose up -d

docker-stop:
	docker compose down

# Install dependencies
install:
	pip install -r requirements.txt

# Setup (create dirs, init DB)
setup:
	mkdir -p output data logs assets/music assets/fonts assets/templates
	python -c "from src.models.database import Database; Database('./data/content_farm.db')"
	@echo "Setup complete. Edit .env with your API keys."
