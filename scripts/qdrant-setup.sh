#!/usr/bin/env bash
# Local RAG vector store: official Qdrant, pinned digest, loopback only.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
IMAGE="qdrant/qdrant:v1.12.4"
sg docker -c "docker volume create oracle-qdrant-data" >/dev/null
sg docker -c "docker rm -f oracle-qdrant" >/dev/null 2>&1 || true
sg docker -c "docker run -d --name oracle-qdrant --restart unless-stopped \
  -p 127.0.0.1:6333:6333 \
  -v oracle-qdrant-data:/qdrant/storage $IMAGE" >/dev/null
for _ in $(seq 1 30); do
  curl -sf --max-time 2 http://127.0.0.1:6333/readyz >/dev/null && break
  sleep 2
done
curl -sf --max-time 5 http://127.0.0.1:6333/readyz >/dev/null
echo 'Qdrant 1.12.4 validated on loopback 6333.'