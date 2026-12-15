# Despliegue en un servidor propio (VPS OVH)

La app corre en el VPS con Docker Compose: **Neo4j** y la **app Streamlit** en contenedores, y **Caddy** en
el host para el HTTPS. Nada de Streamlit Cloud ni AuraDB.

```
Internet ──https──> Caddy (host, 80/443) ──> 127.0.0.1:8501 app Streamlit ──bolt──> Neo4j (red interna)
                                                     │                                  │
                                         /opt/memoria-vial/datos            /opt/memoria-vial/neo4j-data
```

| Pieza | Dónde | Notas |
|---|---|---|
| Caddy | host (`apt`) | Certificado Let's Encrypt automático. Sitio en `/etc/caddy/sitios/memoria-vial.caddy` |
| App | contenedor `app` | Solo escucha en `127.0.0.1:8501`. Límite 2 CPU y 2,5 GB |
| Neo4j 5.26 + APOC | contenedor `neo4j` | Sin puertos a internet; `127.0.0.1:7474` para túnel SSH. Límite 1,5 CPU y 2 GB |
| Datos | `/opt/memoria-vial/` | `neo4j-data/`, `datos/` (reportes y boletines), `corpus/`, `respaldos/` |
| Cron | `/etc/cron.d/memoria-vial` | Flujo diario 06:15 y respaldo 03:00, hora de Lima |

Los datos van en carpetas del host y no en volúmenes de Docker a propósito: si el servidor ejecuta
`docker volume prune` (el servidor de CI de EGnova lo hace cada noche), el grafo no se pierde.

## Requisitos

- Ubuntu 24.04 con Docker y el plugin Compose. En el VPS de EGnova ya están (`infra/server/20-docker.sh`).
- Unos 4 GB de RAM libres y 10 GB de disco (la imagen pesa unos 3 GB por torch y spaCy).
- Acceso SSH con `sudo`.

## Pasos

### 1. Clonar el repositorio en el VPS

```bash
sudo install -d -o ubuntu -g ubuntu /opt/memoria-vial
git clone https://github.com/Danerick1512/memoria-vial-segura.git /opt/memoria-vial/app
```

El repositorio es privado: usa una *deploy key* de solo lectura o `gh auth login` en el VPS.

### 2. Subir el corpus desde tu PC (PowerShell)

Solo hacen falta 3 archivos (unos 20 MB) de la carpeta `corpus`:

```powershell
cd C:\2026-2\GestionDelConocimiento\Proyecto\corpus
ssh ubuntu@IP_DEL_VPS "sudo install -d -o ubuntu /opt/memoria-vial/corpus/vigia-lima-nlp/output"
scp paginas.jsonl inventario.csv ubuntu@IP_DEL_VPS:/opt/memoria-vial/corpus/
scp vigia-lima-nlp/output/tripletas_extraidas.json ubuntu@IP_DEL_VPS:/opt/memoria-vial/corpus/vigia-lima-nlp/output/
```

### 3. Instalar

```bash
cd /opt/memoria-vial/app
sudo bash deploy/instalar.sh                          # dominio gratuito memoria-vial.<ip>.sslip.io
# o: sudo bash deploy/instalar.sh --dominio memoria-vial.tudominio.com
```

El script se puede repetir. La primera vez tarda entre 10 y 15 minutos: construye la imagen y carga el
grafo con `preparar.py`. Al final muestra la URL.

**Dominio gratuito:** [sslip.io](https://sslip.io) responde cualquier nombre que contenga la IP, por ejemplo
`memoria-vial.51-79-10-20.sslip.io` → `51.79.10.20`, y Let's Encrypt emite el certificado para él. Para usar
un dominio propio, crea un registro A hacia la IP del VPS y pasa `--dominio`.

### Detrás de Cloudflare (recomendado con dominio propio)

Así la IP del VPS no aparece en la URL ni en el DNS, y el servidor solo acepta tráfico web que pase por Cloudflare.

1. En Cloudflare › DNS: registro **A** `memoria-vial` → IP del VPS, con el proxy activado (nube naranja).
2. En Cloudflare › Rules › Configuration Rules: para `memoria-vial.<dominio>`, **SSL: Full**. Solo afecta a
   ese subdominio, no al resto del dominio.
3. En el VPS: `sudo bash deploy/instalar.sh --dominio memoria-vial.<dominio> --cloudflare`.

Con `--cloudflare`, ufw deja 80 y 443 abiertos solo a los rangos de https://www.cloudflare.com/ips/ y Caddy usa
un certificado propio (`tls internal`) para el tramo Cloudflare → VPS. El visitante ve el certificado de
Cloudflare. Vuelve a ejecutar el instalador si Cloudflare publica rangos nuevos.

### 4. Modo administrador

Los botones que modifican el grafo (ejecutar el ciclo diario y revertir) solo aparecen tras entrar con la
clave en **Administración** (barra lateral). La clave está en `.env.prod`:

```bash
sudo grep ADMIN_PASSWORD /opt/memoria-vial/app/.env.prod
```

### 5. Activar Claude (opcional)

Pon `ANTHROPIC_API_KEY=` en `.env.prod` y aplica: `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d`.

## Operación

| Qué | Comando (en `/opt/memoria-vial/app`) |
|---|---|
| Estado | `docker compose -f docker-compose.prod.yml --env-file .env.prod ps` |
| Logs de la app | `docker compose -f docker-compose.prod.yml --env-file .env.prod logs -f app` |
| Actualizar a la última versión | `git pull && sudo bash deploy/instalar.sh` |
| Reiniciar | `docker compose -f docker-compose.prod.yml --env-file .env.prod restart` |
| Respaldo manual | `sudo bash deploy/respaldo.sh` |
| Neo4j Browser | desde tu PC: `ssh -L 7474:127.0.0.1:7474 -L 7687:127.0.0.1:7687 ubuntu@IP_DEL_VPS` y abre http://localhost:7474 |

### Restaurar un respaldo

```bash
C="docker compose -f docker-compose.prod.yml --env-file .env.prod"
$C stop app neo4j
sudo cp /opt/memoria-vial/respaldos/neo4j-AAAA-MM-DD.dump /opt/memoria-vial/respaldos/neo4j.dump
$C run --rm --no-deps neo4j neo4j-admin database load neo4j --from-path=/respaldos --overwrite-destination=true
$C up -d
```

## Si el VPS también es el servidor de CI de EGnova

Ese VPS (OVHcloud VPS-3: 6 núcleos, 12 GB) fue configurado **solo para CI** (ADR-101 de EGnova). Esta app
convive con el runner así:

- **CPU y memoria acotadas:** app 2 CPU / 2,5 GB y Neo4j 1,5 CPU / 2 GB. Quedan unos 2,5 núcleos y 7 GB para el
  E2E, que ya tarda unos 25 minutos; si empieza a pasar su tope, baja `cpus` en `docker-compose.prod.yml`.
- **Puertos:** el `daemon.json` de ese servidor publica los contenedores solo en `127.0.0.1` y la cadena
  `DOCKER-USER` bloquea el acceso desde internet. Por eso Caddy va en el host y no en un contenedor.
- **Limpieza nocturna (05:30):** borra volúmenes sin uso; los datos de esta app viven en carpetas del host.
- **Seguridad:** el runner usa Docker, que equivale a root, y podría leer estos contenedores. Para una demo con
  datos sintéticos es aceptable; para datos reales, usa un VPS aparte.
