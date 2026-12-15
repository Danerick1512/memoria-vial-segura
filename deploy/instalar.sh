#!/usr/bin/env bash
# Instala o actualiza Memoria Vial Segura en un VPS Ubuntu 24.04 que ya tiene Docker.
# Se puede repetir: no pisa claves ni datos que ya existen.
#
#   sudo bash deploy/instalar.sh                     # dominio gratuito <nombre>.<ip>.sslip.io
#   sudo bash deploy/instalar.sh --dominio mi.dominio.com
#   sudo bash deploy/instalar.sh --dominio memoria-vial.egnova.pe --cloudflare
#
# Con --cloudflare el dominio va detrás del proxy de Cloudflare (nube naranja) y la IP del VPS no se ve:
# los puertos 80 y 443 solo aceptan conexiones desde las IP de Cloudflare, y Caddy usa un certificado
# propio para el tramo Cloudflare → VPS (en Cloudflare, SSL/TLS en modo "Full" para ese subdominio).
#
# Hace: abre 80 y 443 en ufw, instala Caddy (HTTPS automático) en el host, prepara /opt/memoria-vial,
# crea .env.prod con claves aleatorias, levanta Neo4j + app, carga el grafo si está vacío y programa
# el flujo diario y el respaldo nocturno.
set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
BASE=${MV_BASE:-/opt/memoria-vial}
DOMINIO=""
CLOUDFLARE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dominio) DOMINIO=$2; shift 2 ;;
    --cloudflare) CLOUDFLARE=1; shift ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
done

paso() { printf '\n==> %s\n' "$*"; }
ok() { printf '  ✓ %s\n' "$*"; }
morir() { printf '  ✗ %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || morir "Ejecuta con sudo."
command -v docker > /dev/null || morir "Falta Docker (en el servidor de EGnova lo instala infra/server/20-docker.sh)."
docker compose version > /dev/null || morir "Falta el plugin docker compose."

paso "Carpetas en $BASE"
install -d -m 0755 "$BASE" "$BASE/corpus" "$BASE/neo4j-data"
# neo4j-admin escribe el volcado con el usuario neo4j (uid 7474) de la imagen oficial.
install -d -m 0750 -o 7474 -g 7474 "$BASE/respaldos"
install -d -m 0755 -o 10001 -g 10001 "$BASE/datos"
if [ -z "$(ls -A "$BASE/datos")" ]; then
  cp -a "$REPO/data/." "$BASE/datos/" && chown -R 10001:10001 "$BASE/datos"
  ok "datos iniciales copiados del repositorio"
fi
for f in paginas.jsonl inventario.csv vigia-lima-nlp/output/tripletas_extraidas.json; do
  [ -s "$BASE/corpus/$f" ] || morir "Falta $BASE/corpus/$f. Súbelo desde tu PC (docs/despliegue_vps.md, paso 2)."
done
ok "corpus completo"

paso "Dominio"
if [ -z "$DOMINIO" ]; then
  ip=$(ip -4 route get 1.1.1.1 | awk '{for (i = 1; i < NF; i++) if ($i == "src") print $(i + 1)}')
  [ -n "$ip" ] || morir "No encontré la IP pública; usa --dominio."
  DOMINIO="memoria-vial.${ip//./-}.sslip.io"
fi
ok "$DOMINIO"

paso "Archivo .env.prod"
ENV="$REPO/.env.prod"
if [ ! -f "$ENV" ]; then
  # Se crea ya con 0600; un umask global dejaría ilegibles para apt y caddy los archivos de más abajo.
  install -m 0600 /dev/null "$ENV"
  cat > "$ENV" << EOT
NEO4J_PASSWORD=$(openssl rand -hex 24)
ADMIN_PASSWORD=$(openssl rand -base64 12 | tr -dc 'A-Za-z0-9' | head -c 14)
DOMINIO=$DOMINIO
MV_BASE=$BASE
ANTHROPIC_API_KEY=
LLM_MODEL=claude-opus-5-5
EOT
  ok "creado con claves aleatorias (la clave de administrador está en $ENV)"
else
  sed -i "s/^DOMINIO=.*/DOMINIO=$DOMINIO/" "$ENV"
  ok "ya existía: se conservan las claves"
fi

paso "Cortafuegos: 80 y 443 para Caddy"
if command -v ufw > /dev/null; then
  if [ "$CLOUDFLARE" -eq 1 ]; then
    rangos=$(curl -fsS https://www.cloudflare.com/ips-v4; echo; curl -fsS https://www.cloudflare.com/ips-v6) \
      || morir "No pude descargar las IP de Cloudflare."
    # Quita las reglas abiertas a todo internet y las de Cloudflare anteriores, y pone las vigentes.
    ufw delete allow 80/tcp > /dev/null 2>&1 || true
    ufw delete allow 443/tcp > /dev/null 2>&1 || true
    while ufw status numbered | grep -q 'memoria-vial-cloudflare'; do
      num=$(ufw status numbered | grep 'memoria-vial-cloudflare' | head -1 | sed -E 's/^\[ *([0-9]+)\].*/\1/')
      ufw --force delete "$num" > /dev/null
    done
    for r in $rangos; do
      ufw allow proto tcp from "$r" to any port 80,443 comment memoria-vial-cloudflare > /dev/null
    done
    ok "80 y 443 solo desde Cloudflare ($(echo "$rangos" | wc -w) rangos)"
  else
    ufw allow 80/tcp > /dev/null && ufw allow 443/tcp > /dev/null
    ok "ufw permite 80 y 443"
  fi
fi

paso "Caddy (repositorio oficial)"
if ! command -v caddy > /dev/null; then
  apt-get update -qq
  apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https curl gnupg > /dev/null
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq && apt-get install -y -qq caddy > /dev/null
fi
install -d /etc/caddy/sitios
if ! grep -q '^import /etc/caddy/sitios/\*.caddy' /etc/caddy/Caddyfile 2> /dev/null; then
  [ -f /etc/caddy/Caddyfile ] && cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.antes-memoria-vial"
  printf '# Cada sitio en /etc/caddy/sitios/*.caddy\nimport /etc/caddy/sitios/*.caddy\n' > /etc/caddy/Caddyfile
fi
TLS=""
[ "$CLOUDFLARE" -eq 1 ] && TLS="tls internal"
sed -e "s/{{DOMINIO}}/$DOMINIO/" -e "s/{{TLS}}/$TLS/" "$REPO/deploy/Caddyfile.plantilla" > /etc/caddy/sitios/memoria-vial.caddy
# Como usuario caddy: validar abre el log y, si lo crea root, el servicio no puede escribirlo.
runuser -u caddy -- caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile > /dev/null
systemctl enable --now caddy > /dev/null 2>&1
systemctl reload caddy
ok "Caddy sirve https://$DOMINIO → 127.0.0.1:8501"

paso "Contenedores (la primera vez la imagen tarda varios minutos)"
cd "$REPO"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file .env.prod)
"${COMPOSE[@]}" up -d --build
ok "Neo4j y app en marcha"

paso "Grafo"
n=$("${COMPOSE[@]}" exec -T app python -c "from grafo.conexion import leer; print(leer('MATCH (n) RETURN count(n) AS n')[0]['n'])" 2> /dev/null | tail -1 || echo 0)
if [ "${n:-0}" -lt 1000 ]; then
  echo "  El grafo tiene ${n:-0} nodos: se carga con preparar.py (unos minutos)."
  "${COMPOSE[@]}" exec -T app python preparar.py
  ok "grafo cargado"
else
  ok "ya tiene $n nodos"
fi

paso "Tareas programadas (cron)"
cat > /etc/cron.d/memoria-vial << EOT
# Memoria Vial Segura (deploy/instalar.sh). Horas en UTC (Lima = UTC-5, sin horario de verano):
# el cron de Ubuntu no admite CRON_TZ y el servidor está en UTC. 11:15 = 06:15 Lima; 08:00 = 03:00 Lima.
15 11 * * * root cd $REPO && docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T app python flujo/run_daily.py --hoy >> /var/log/memoria-vial-diario.log 2>&1
0 8 * * * root bash $REPO/deploy/respaldo.sh >> /var/log/memoria-vial-respaldo.log 2>&1
EOT
chmod 0644 /etc/cron.d/memoria-vial
ok "flujo diario 06:15 y respaldo 03:00 (hora de Lima)"

printf '\nListo: https://%s\n' "$DOMINIO"
printf 'Clave de administrador: sudo grep ADMIN_PASSWORD %s\n' "$ENV"
