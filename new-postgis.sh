#!/usr/bin/env bash
# Optional dedicated server for a new lab. Never adopt an existing DB or volume.
set -euo pipefail
umask 077
docker info >/dev/null
base="$HOME/geolab-qfield"
mkdir -p -m 700 "$base"
cd "$base"
if docker container inspect geolab_postgis >/dev/null 2>&1 || docker volume inspect geolab_qfc_pg17 >/dev/null 2>&1 || [[ -e pg-admin.env || -e qfc-db.env || -e qfc ]]; then
  echo "Existing lab resources detected. No changes made." >&2
  exit 1
fi
docker pull postgis/postgis:17-3.5
docker network inspect geolab_default >/dev/null 2>&1 || docker network create geolab_default
set -C
secret=$(openssl rand -hex 32)
printf 'POSTGRES_USER=gis\nPOSTGRES_DB=gis\nPOSTGRES_PASSWORD=%s\n' "$secret" >pg-admin.env
docker run -d --name geolab_postgis --network geolab_default --restart unless-stopped \
  --env-file pg-admin.env --mount type=volume,src=geolab_qfc_pg17,dst=/var/lib/postgresql/data postgis/postgis:17-3.5
for i in {1..90}; do
  if docker exec geolab_postgis pg_isready -h 127.0.0.1 -U gis -d gis; then exit 0; fi
  sleep 2
done
echo 'Check docker logs geolab_postgis' >&2
exit 1
