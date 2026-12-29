#!/usr/bin/env bash
set -euo pipefail
here=$(dirname "$(realpath "$0")")
umask 077
base="$HOME/geolab-qfield"
mkdir -p "$base"
log="$base/deployment.md"
if [[ ! -s "$log" ]]; then
cat > "$log" <<'HEADER'
# Marine Grunnkart | GeoLab deployment
Local deployment. Target is local desktop sync through QFieldCloud and QFieldSync. Test with a copy of mgk_qfield_v1.qgz and mgk_qfield_v1.gpkg first. Keep a separate QField download folder.
Database layout — dedicated application database on existing PostgreSQL, marine_grunnkart schema for observations.
Pending checks — Compose bindings and worker network, storage, TLS trust, migrations, login, offline edit round trip, PostGIS write-back and restart. A successful command alone does not verify sync.
HEADER
fi
mode=${1:-audit}
case "$mode" in audit|client|source|note) ;; *) echo 'Use audit, client, source or note'; exit 2;; esac
printf '\n## %s — %s\n\n```text\n' "$(date -Is)" "$mode" >> "$log"
echo "Deployment log: $log"
exec > >(tee -a "$log") 2>&1
trap 'rc=$?; printf "\nExit code %s\n" "$rc"; echo "\`\`\`"' EXIT
case "$mode" in
audit)
  grep '^PRETTY_NAME=' /etc/os-release
  uname -m
  nproc
  free -h
  df -h "$HOME"
  for tool in qgis git curl python3 docker; do command -v "$tool" || echo "$tool unavailable"; done
  ls /dev/fuse || true
  ss -H -ltn | awk '$4 ~ /:(80|443|5432|5433|8011|9000|9001)$/ {print "Listening", $4}' || true
  docker version --format 'Docker server {{.Server.Version}}'
  docker compose version
  docker compose ls
  docker ps -a --format '{{.Names}} {{.Image}} {{.Status}} {{.Ports}}'
  docker network ls
  db=${2:-geolab_postgis}
  docker inspect --format '{{range $k,$v := .NetworkSettings.Networks}}Network {{$k}} {{end}}' "$db"
  docker exec "$db" sh -c 'exec psql -X -w -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-${POSTGRES_USER:-postgres}}" -At -c "SHOW server_version" -c "SELECT datname FROM pg_database WHERE NOT datistemplate" -c "SELECT extname,extversion FROM pg_extension"'
  ;;
client)
  [[ $(uname -m) == x86_64 ]] || { echo 'Requires Linux x86_64'; exit 1; }
  python3 - <<'PY'
import hashlib,json,os,pathlib,tempfile,urllib.request
def fetch(url):
    return urllib.request.urlopen(url,timeout=90)
r=json.load(fetch('https://api.github.com/repos/opengisch/QField/releases/latest'))
assets=[a for a in r['assets'] if a['name'].lower().endswith('.appimage') and any(k in a['name'].lower() for k in ('x64','x86_64','amd64'))]
if len(assets)!=1: raise SystemExit('No unique x64 AppImage. Review official release assets.')
a=assets[0]
print(r['tag_name'],a['browser_download_url'])
if not a.get('digest','') or not a['digest'].startswith('sha256:'): raise SystemExit('Missing release digest')
d=pathlib.Path.home()/'Applications'/'QField'
d.mkdir(parents=True,exist_ok=True)
target=d/'QField.AppImage'
if target.exists(): raise SystemExit('Existing installation left unchanged')
with tempfile.TemporaryDirectory(dir=d) as tmp:
    p=pathlib.Path(tmp)/'download'
    h=hashlib.sha256()
    with fetch(a['browser_download_url']) as response,p.open('wb') as out:
        while chunk:=response.read(1048576):
            out.write(chunk)
            h.update(chunk)
    if 'sha256:'+h.hexdigest()!=a['digest']: raise SystemExit('Checksum mismatch')
    print('Verified',a['digest'])
    p.chmod(0o700)
    os.link(p,target)
print(target)
launcher=pathlib.Path.home()/'.local/share/applications/geolab-qfield.desktop'
launcher.parent.mkdir(parents=True,exist_ok=True)
if not launcher.exists():
    launcher.write_text(f'[Desktop Entry]\nType=Application\nName=QField (GeoLab)\nExec="{target}"\nTerminal=false\nCategories=Science;Geography;\n')
PY
  ;;
source)
  cd "$base"
  if [[ ! -e QFieldCloud ]]; then
    "$here/checkout.sh"
  fi
  cd QFieldCloud
  git rev-parse HEAD
  grep '^COMPOSE_FILE=' .env.example || true
  grep -nE '(^  [a-zA-Z0-9_-]+:|ports:|depends_on:|543[23]|POSTGRES_HOST|DB_HOST|network_mode:)' docker-compose{,.override.local,.override.standalone}.yml
  ;;
note) printf '%s\n' "${2:?Provide a short note without credentials}" ;;
esac
