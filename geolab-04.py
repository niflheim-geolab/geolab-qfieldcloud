"""GeoLab staging only. Does not launch Compose or edit the checkout."""
import os, sys, json, secrets, subprocess, datetime, hashlib, base64, hmac
from pathlib import Path
os.umask(0o077)
base=Path.home()/'geolab-qfield'
repo=base/'QFieldCloud'
os.chdir(repo)
log=(base/'deployment.md').open('a')
def say(msg):
    print(msg,flush=True)
    print(msg,file=log,flush=True)
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def run(args,data=None):
    r=subprocess.run(args,input=data,text=True,capture_output=True)
    if r.returncode:
        if args[0:2]==['docker','compose']:
            say(r.stderr[:1200].replace(os.environ.get('GEOLAB_QFC_PASSWORD','unused'),'[hidden]'))
        else:
            for line in r.stderr.splitlines():
                if 'ERROR:' in line or 'FATAL:' in line: say(line.split('PASSWORD')[0][:180])
        raise RuntimeError('Command failed: '+' '.join(args[:3]))
    return r.stdout.strip()
def sql(query):
    return run(['docker','exec','-i','geolab_postgis','psql','-X','-w','-qAt','-v','ON_ERROR_STOP=1','-U','gis','-d','gis'],query+'\n')
def verifier(p):
    enc=lambda x:base64.b64encode(x).decode()
    salt=secrets.token_bytes(16)
    key=hashlib.pbkdf2_hmac('sha256',p.encode(),salt,4096)
    mac=lambda s:hmac.digest(key,s,'sha256')
    stored=hashlib.sha256(mac(b'Client Key')).digest()
    return 'SCRAM-SHA-256$4096:'+enc(salt)+'$'+enc(stored)+':'+enc(mac(b'Server Key'))
def main():
    rev=run(['git','rev-parse','HEAD'])
    say('Checkout '+rev)
    check(rev=='2539535c9d3a73b76d41eea3594dc277f9ea360b','Revision changed. Repeat preflight.')
    override=base/'compose.geolab.stage.yml'
    secret=base/'qfc-db.env'
    content="""services:
  db:
    profiles: !override [unused-bundled-db]
    ports: !reset []
  app:
    ports: !reset []
    depends_on: !reset {}
    networks: !override [default, geolab]
    environment: &pg
      POSTGRES_HOST: geolab_postgis
      POSTGRES_PORT: "5432"
      POSTGRES_USER: qfc_app
      POSTGRES_DB: qfieldcloud_db
      POSTGRES_PASSWORD: "${GEOLAB_QFC_PASSWORD:?missing database password}"
      POSTGRES_SSLMODE: disable
  worker_wrapper:
    ports: !reset []
    networks: !override [default, geolab]
    environment: *pg
  nginx:
    ports: !override ["127.0.0.1:80:80", "127.0.0.1:443:443"]
  rustfs:
    ports: !override ["127.0.0.1:8009:9000", "127.0.0.1:8010:9001"]
  smtp4dev:
    ports: !override ["127.0.0.1:8012:80"]
  webdav:
    ports: !override ["127.0.0.1:8020:80"]
networks:
  geolab:
    external: true
    name: geolab_default
"""
    if override.exists(): check(override.read_text()==content,'Staging file differs. Left unchanged.')
    else:
        with override.open('x') as f: f.write(content)
    os.environ.pop('COMPOSE_PROFILES',None)
    os.environ['GEOLAB_QFC_PASSWORD']='validation-only'
    cmd=['docker','compose','--env-file','.env.example']
    for file in ['docker-compose.yml','docker-compose.override.local.yml','docker-compose.override.standalone.yml',str(override)]:
        cmd+=['-f',file]
    cfg=json.loads(run(cmd+['config','--no-env-resolution','--format','json']))
    services=cfg['services']
    check('db' not in services,'Bundled database still active')
    ports=set()
    for name,s in services.items():
        check('db' not in (s.get('depends_on') or {}),name+' still requires db')
        for port in s.get('ports',[]):
            check(port.get('host_ip')=='127.0.0.1',name+' has non-local binding')
            ports.add(str(port['published']))
    check({'80','443'}<=ports and not ports.intersection({'5432','5433','9000','9443'}),'Unexpected port mapping')
    for name in ['app','worker_wrapper']:
        s=services[name]
        check('geolab' in s['networks'] and 'default' in s['networks'],'Network mismatch')
        e=s['environment']
        check([e[k] for k in ['POSTGRES_HOST','POSTGRES_USER','POSTGRES_DB','POSTGRES_PASSWORD']]==['geolab_postgis','qfc_app','qfieldcloud_db','validation-only'],'Database configuration mismatch')
    say('Compose staging validated. Loopback ports '+', '.join(sorted(ports,key=int)))
    say('No bundled DB active. No Compose services started.')
    state=sql("SELECT EXISTS(SELECT FROM pg_roles WHERE rolname='qfc_app'), EXISTS(SELECT FROM pg_database WHERE datname='qfieldcloud_db');")
    if state=='f|f' and not secret.exists():
        password=secrets.token_hex(32)
        with secret.open('x') as f: f.write('GEOLAB_QFC_PASSWORD='+password+'\n')
        sql("CREATE ROLE qfc_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '"+verifier(password)+"';")
        say('Created role qfc_app. Credential saved outside checkout in qfc-db.env.')
        sql('CREATE DATABASE qfieldcloud_db OWNER qfc_app TEMPLATE template0;')
        say('Created qfieldcloud_db.')
        sql('REVOKE ALL ON DATABASE qfieldcloud_db FROM PUBLIC;')
    else:
        check(state=='t|t' and secret.is_file(),'Existing or partial setup. No credentials replaced.')
        password=secret.read_text().strip().split('=',1)[1]
    check(sql("SELECT pg_get_userbyid(datdba)='qfc_app' AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole FROM pg_database,pg_roles WHERE datname='qfieldcloud_db' AND rolname='qfc_app';")=='t','Owner or privileges unexpected')
    os.environ['PGPASSWORD']=password
    result=run(['docker','exec','-e','PGPASSWORD','geolab_postgis','psql','-X','-w','-At','-h','geolab_postgis','-U','qfc_app','-d','qfieldcloud_db','-c',"SELECT current_database(),current_user,has_schema_privilege('public','CREATE');"])
    check(result=='qfieldcloud_db|qfc_app|t','TCP or schema test failed')
    say('PASS 04 | PostgreSQL TCP check from DB container: '+result)
    say('Pending: extensions, service secrets, TLS and connection from app container.')
    for p in sorted((repo/'docker-app').glob('**/migrations/*.py')):
        for line in p.read_text(errors='replace').splitlines():
            if any(k in line for k in ('Extension(', 'CREATE EXTENSION','CreateExtension','TrigramExtension','BtreeGistExtension')):
                say(p.name+' '+line.strip()[:120])
say('\n## '+datetime.datetime.now().astimezone().isoformat()+' | Step 04 and Compose staging')
try: main()
except Exception as error:
    say('STOP | '+str(error))
    sys.exit(1)
