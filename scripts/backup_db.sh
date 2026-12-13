#!/usr/bin/env bash
# Backup database produksi ke direktori backups/ (tidak di-commit).
#
#   ./scripts/backup_db.sh
#   ENV_FILE=/path/.env.production ./scripts/backup_db.sh
#
# Format: pg_dump custom (-Fc), dapat dipulihkan dengan pg_restore.
# Jadwalkan lewat cron harian, lalu salin hasilnya ke luar server.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env.production}"
COMPOSE_FILE="$ROOT/docker-compose.prod.yml"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups}"

if [[ ! -f "$ENV_FILE" ]]; then
    echo "error: $ENV_FILE tidak ditemukan." >&2
    exit 1
fi

mkdir -p "$BACKUP_DIR"
stamp="$(date +%Y%m%d-%H%M%S)"
output="$BACKUP_DIR/absensi-$stamp.dump"

docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T db \
    sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$output"

if [[ ! -s "$output" ]]; then
    rm -f "$output"
    echo "error: backup kosong; periksa status container db." >&2
    exit 1
fi

chmod 600 "$output"
echo "Backup database: $output ($(du -h "$output" | cut -f1))"
echo "Salin file ini ke penyimpanan di luar server dan uji restore secara berkala."
