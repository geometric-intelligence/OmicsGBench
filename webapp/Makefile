SHELL := /bin/bash

.PHONY: help dev build preview stats results lint clean install deps deploy

DIST_DIR ?= dist
NPM ?= npm
PYTHON ?= python3
PAGES_REPO ?= ../../omicsgbench.github.io
PAGES_BRANCH ?= main
SOURCE_REV := $(shell git describe --always --dirty --abbrev=12 --exclude '*' 2>/dev/null)

help:
	@echo "Available targets:"
	@echo "  dev      - Start development server"
	@echo "  build    - Build for production from the committed public/data/*.json"
	@echo "  preview  - Preview production build"
	@echo "  stats    - Install a stats.json from dataset_stats_analysis.py: make stats STATS=/path/to/stats.json"
	@echo "  results  - Build results.json from the aggregated CSVs (needs pandas): make results GNN_CSV=... BASELINE_CSV=..."
	@echo "  lint     - Typecheck (astro check)"
	@echo "  clean    - Clean build artifacts"
	@echo "  install  - Install dependencies"
	@echo "  deps     - Alias for install"
	@echo "  deploy   - Build and push dist/ to the omicsgbench.github.io clone at PAGES_REPO"
	@echo ""
	@echo "Config:"
	@echo "  DIST_DIR=$(DIST_DIR)"
	@echo "  PAGES_REPO=$(PAGES_REPO)"
	@echo "  PAGES_BRANCH=$(PAGES_BRANCH)"

dev: build
	$(NPM) run dev

stats:
	@test -n "$(STATS)" || { echo "usage: make stats STATS=/path/to/stats.json"; exit 1; }
	$(PYTHON) scripts/import_stats.py "$(STATS)"

results:
	@test -n "$(GNN_CSV)" -a -n "$(BASELINE_CSV)" || { echo "usage: make results GNN_CSV=... BASELINE_CSV=..."; exit 1; }
	$(PYTHON) scripts/transform_csv_to_json.py --gnn-csv "$(GNN_CSV)" --baseline-csv "$(BASELINE_CSV)"

build:
	$(NPM) run build

preview:
	$(NPM) run preview

lint:
	$(NPM) run lint

clean:
	rm -rf "$(DIST_DIR)/" .astro/ node_modules/.vite/

install:
	$(NPM) install

deps: install

# PAGES_REPO only ever holds build output: everything but .git is replaced on each deploy.
deploy: lint build
	@test -d "$(PAGES_REPO)/.git" || { echo "No clone at $(PAGES_REPO). Run: git clone https://github.com/omicsgbench/omicsgbench.github.io.git $(PAGES_REPO)"; exit 1; }
	@test "$$(git -C "$(PAGES_REPO)" symbolic-ref --short HEAD)" = "$(PAGES_BRANCH)" || { echo "$(PAGES_REPO) is not on $(PAGES_BRANCH)"; exit 1; }
	@test -z "$$(git -C "$(PAGES_REPO)" status --porcelain)" || { echo "$(PAGES_REPO) has uncommitted changes"; exit 1; }
	@if git -C "$(PAGES_REPO)" ls-remote --exit-code --heads origin "$(PAGES_BRANCH)" >/dev/null; then \
		git -C "$(PAGES_REPO)" pull -q --ff-only origin "$(PAGES_BRANCH)"; \
	fi
	rsync -a --delete --exclude .git "$(DIST_DIR)/" "$(PAGES_REPO)/"
	git -C "$(PAGES_REPO)" add -A
	@if git -C "$(PAGES_REPO)" diff --cached --quiet; then \
		echo "No changes since the last deploy"; \
	else \
		git -C "$(PAGES_REPO)" commit -q -m "Deploy OmicsGBench@$(SOURCE_REV)"; \
	fi
	git -C "$(PAGES_REPO)" push -q origin "HEAD:$(PAGES_BRANCH)"
