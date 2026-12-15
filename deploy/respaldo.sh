#!/usr/bin/env bash
# Respaldo nocturno: volcado de Neo4j (neo4j-admin dump, con la base detenida ~1 min) y copia de data/.
# Guarda 7 días en $MV_BASE/respaldos. Lo programa deploy/instalar.sh (03:00 hora de Lima).
set -euo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO"
BASE=$(grep -E '^MV_BASE=' .env.prod | cut -d= -f2-)
BASE=${BASE:-/opt/memoria-vial}
HOY=$(date +%F)
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.prod)

echo "$(date -Is) respaldo $HOY"
"${COMPOSE[@]}" stop app neo4j
trap '"${COMPOSE[@]}" up -d neo4j app' EXIT
"${COMPOSE[@]}" run --rm --no-deps neo4j neo4j-admin database dump neo4j --to-path=/respaldos --overwrite-destination=true
mv "$BASE/respaldos/neo4j.dump" "$BASE/respaldos/neo4j-$HOY.dump"
tar -czf "$BASE/respaldos/datos-$HOY.tar.gz" -C "$BASE" datos
find "$BASE/respaldos" -name 'neo4j-*.dump' -mtime +7 -delete
find "$BASE/respaldos" -name 'datos-*.tar.gz' -mtime +7 -delete
echo "$(date -Is) listo: $(du -sh "$BASE/respaldos" | cut -f1) en respaldos"
