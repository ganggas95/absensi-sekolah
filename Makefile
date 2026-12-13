# Perintah rilis dan operasional Absensi Siswa SMPI.
# Semua target memakai Python/Node yang tersedia di host; Docker hanya untuk
# stack E2E dan produksi.

SHELL := /bin/bash
VERSION := $(shell cat VERSION)
TAG := v$(VERSION)
BACKEND := apps/backend
FRONTEND := apps/frontend

.PHONY: help version check sync bump-patch bump-minor bump-major \
	test-backend test-frontend build tag release prod-up prod-down prod-logs

help:
	@echo "Target yang tersedia:"
	@echo "  make version        Tampilkan versi dan status rilis"
	@echo "  make check          Validasi versi, changelog, dan migrasi"
	@echo "  make sync           Sinkronkan file turunan dari VERSION"
	@echo "  make bump-patch     Naikkan patch (bugfix)"
	@echo "  make bump-minor     Naikkan minor (fitur)"
	@echo "  make bump-major     Naikkan major (breaking change)"
	@echo "  make test-backend   Jalankan pytest"
	@echo "  make test-frontend  Jalankan unit test frontend"
	@echo "  make build          Build Next.js produksi"
	@echo "  make tag            Buat annotated tag $(TAG) (lokal)"
	@echo "  make release        check + tes + build + tag"
	@echo "  make prod-up        Jalankan stack produksi"
	@echo "  make prod-logs      Ikuti log stack produksi"

version:
	@python3 scripts/version.py info

check:
	@python3 scripts/version.py check

sync:
	@python3 scripts/version.py sync

bump-patch:
	@python3 scripts/version.py bump patch

bump-minor:
	@python3 scripts/version.py bump minor

bump-major:
	@python3 scripts/version.py bump major

test-backend:
	cd $(BACKEND) && .venv/bin/python -m pytest -q

test-frontend:
	cd $(FRONTEND) && npm run test:unit

build:
	cd $(FRONTEND) && NEXT_TELEMETRY_DISABLED=1 npm run build

tag:
	@test -z "$$(git status --porcelain)" || { echo "Working tree kotor; commit dulu sebelum tag."; exit 1; }
	@git rev-parse -q --verify refs/tags/$(TAG) >/dev/null && { echo "Tag $(TAG) sudah ada."; exit 1; } || true
	git tag -a $(TAG) -m "Absensi Siswa SMPI $(VERSION)"
	@echo "Tag $(TAG) dibuat. Push dengan: git push origin main $(TAG)"

release: check test-backend test-frontend build tag
	@echo "Rilis $(VERSION) siap. Catatan: python3 scripts/version.py notes"

prod-up:
	docker compose --env-file .env.production -f docker-compose.prod.yml up -d

prod-down:
	docker compose --env-file .env.production -f docker-compose.prod.yml down

prod-logs:
	docker compose --env-file .env.production -f docker-compose.prod.yml logs -f --tail=100
