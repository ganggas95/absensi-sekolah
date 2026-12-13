#!/usr/bin/env bash
# Membuat CA internal + sertifikat TLS server untuk akses intranet (HTTPS).
#
#   INTRANET_HOST=intranet.bca.local SCHOOL_HOST_IP=192.168.8.10 \
#     ./scripts/generate_intranet_cert.sh
#
# Hasil:
#   cert/myCA.key    -> kunci CA, JANGAN dibagikan
#   cert/myCA.pem    -> pasang di perangkat guru sebagai CA tepercaya
#   cert/server.key  -> kunci server, JANGAN dibagikan
#   cert/server.crt  -> dipasang nginx
#
# Sertifikat server berlaku 397 hari (batas umum browser untuk TLS server).
# Jalankan ulang dengan --force sebelum kedaluwarsa, lalu distribusikan ulang
# CA hanya bila CA ikut dibuat ulang.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CERT_DIR="${CERT_DIR:-$ROOT/cert}"
HOST="${INTRANET_HOST:-intranet.bca.local}"
HOST_IP="${SCHOOL_HOST_IP:-}"
DAYS="${CERT_DAYS:-397}"
CA_DAYS="${CA_DAYS:-3650}"
FORCE=0

if [[ "${1:-}" == "--force" ]]; then
    FORCE=1
elif [[ $# -gt 0 ]]; then
    echo "error: argumen tidak dikenal: $1 (gunakan --force)" >&2
    exit 2
fi

for path in "$CERT_DIR/server.key" "$CERT_DIR/server.crt" "$CERT_DIR/myCA.key" "$CERT_DIR/myCA.pem"; do
    if [[ -d "$path" ]]; then
        if [[ -z "$(ls -A "$path")" ]]; then
            rmdir "$path"
        else
            echo "error: $path adalah direktori tidak kosong; pindahkan dulu isinya." >&2
            exit 1
        fi
    fi
done

if [[ -e "$CERT_DIR/server.crt" || -e "$CERT_DIR/server.key" ]] && [[ "$FORCE" -ne 1 ]]; then
    echo "error: sertifikat sudah ada. Gunakan --force untuk membuat ulang." >&2
    exit 1
fi

command -v openssl >/dev/null 2>&1 || {
    echo "error: openssl tidak ditemukan." >&2
    exit 1
}

umask 077
mkdir -p "$CERT_DIR"
cd "$CERT_DIR"

openssl req -x509 -newkey rsa:4096 -sha256 -days "$CA_DAYS" -nodes \
    -keyout myCA.key -out myCA.pem \
    -subj "/C=ID/O=Absensi Siswa SMPI/CN=$HOST Internal CA"

openssl req -newkey rsa:2048 -nodes \
    -keyout server.key -out server.csr \
    -subj "/C=ID/O=Absensi Siswa SMPI/CN=$HOST"

{
    echo "basicConstraints=CA:FALSE"
    echo "keyUsage=digitalSignature,keyEncipherment"
    echo "extendedKeyUsage=serverAuth"
    echo "subjectAltName=@alt_names"
    echo "[alt_names]"
    echo "DNS.1=$HOST"
    echo "DNS.2=localhost"
    echo "IP.1=127.0.0.1"
    if [[ -n "$HOST_IP" ]]; then
        echo "IP.2=$HOST_IP"
    fi
} > server.ext

openssl x509 -req -in server.csr \
    -CA myCA.pem -CAkey myCA.key -CAcreateserial \
    -out server.crt -days "$DAYS" -sha256 -extfile server.ext

openssl verify -CAfile myCA.pem server.crt
rm -f server.csr server.ext myCA.srl
chmod 600 myCA.key server.key
chmod 644 myCA.pem server.crt

echo
echo "Sertifikat dibuat di $CERT_DIR"
echo "  Host : $HOST"
echo "  SAN  : DNS:$HOST, DNS:localhost, IP:127.0.0.1${HOST_IP:+, IP:$HOST_IP}"
echo "  Aktif: $DAYS hari"
echo
echo "Langkah berikutnya:"
echo "  1. Pasang $CERT_DIR/myCA.pem sebagai CA tepercaya di perangkat guru."
echo "  2. Jalankan: docker compose --env-file .env.production -f docker-compose.prod.yml up -d"
echo "  3. Buka https://$HOST dan pastikan tidak ada peringatan sertifikat."
echo "  4. Jangan commit atau membagikan myCA.key/server.key."
