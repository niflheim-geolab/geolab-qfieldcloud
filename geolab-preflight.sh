#!/usr/bin/env bash
set -euo pipefail
here=$(dirname "$(realpath "$0")")
umask 077
base="$HOME/geolab-qfield"
mkdir -p "$base"
log="$base/deployment.md"
echo "Log: $log"
exec > >(tee -a "$log") 2>&1
printf '\n## %s | Preflight\n\n```text\n' "$(date -Is)"
trap 'echo "Exit code $?"; echo "\`\`\`"' EXIT
docker inspect geolab_postgis --format '{{range .Mounts}}{{println .Type .Destination}}{{end}}'
docker exec -i geolab_postgis sh -c 'exec psql -X -w -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-${POSTGRES_USER:-postgres}}"' <<'SQL'
BEGIN READ ONLY;
SHOW data_directory;
SELECT current_database(), current_user, rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user;
SELECT datname FROM pg_database WHERE NOT datistemplate;
SELECT name,default_version,installed_version FROM pg_available_extensions WHERE name IN ('postgis','hstore','pg_trgm','uuid-ossp','btree_gist');
ROLLBACK;
SQL
cd "$base"
if [[ ! -e QFieldCloud ]]; then
  "$here/checkout.sh"
fi
cd QFieldCloud
git rev-parse HEAD
grep '^COMPOSE_FILE=' .env.example || true
unset COMPOSE_FILE COMPOSE_PROFILES
docker compose --env-file .env.example config --no-env-resolution --format json | python3 -c '
import json,sys
cfg=json.load(sys.stdin)
for name,s in cfg["services"].items():
    ports=[(p.get("host_ip","*"),p.get("published"),p.get("target")) for p in s.get("ports",[])]
    keys=[k for k in s.get("environment",{}) if k.startswith(("DB_","POSTGRES","DATABASE","PG","QFIELDCLOUD_DB"))]
    print(name,"ports",ports,"depends",list(s.get("depends_on",{})),"networks",list(s.get("networks",{})),"DB keys",keys)
'
