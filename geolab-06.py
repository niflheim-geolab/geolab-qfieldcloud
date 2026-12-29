import os,sys,re,json,secrets,subprocess,socket,datetime
from pathlib import Path
os.umask(0o077)
base=Path.home()/'geolab-qfield'
repo=base/'QFieldCloud'
os.chdir(repo)
log=(base/'deployment.md').open('a')
def say(s):
    print(s,flush=True); print(s,file=log,flush=True)
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def save(p,s):
    if p.exists():
        check(p.read_text()==s,'Existing file differs: '+p.name)
    else:
        with p.open('x') as f: f.write(s)
def command(args):
    r=subprocess.run(args,capture_output=True,text=True)
    if r.returncode:
        raise RuntimeError('Command failed: '+args[0]+' '+args[1]+' | '+str(r.returncode)+' | '+re.sub(r'[^ ]{18,}','[redacted]',r.stderr.splitlines()[0])[:150] if r.stderr.strip() else 'Command failed')
    return r.stdout.strip()
def main():
    check(command(['git','rev-parse','HEAD'])=='2539535c9d3a73b76d41eea3594dc277f9ea360b','Checkout changed')
    check(not Path('.env').exists(),'Existing .env requires review')
    db=(base/'qfc-db.env').read_text().strip().split('=',1)[1]
    check(re.fullmatch('[a-f0-9]{64}',db),'DB credential format')
    name='qfc-storage.test'
    check({x[4][0] for x in socket.getaddrinfo(name,8009)}=={'127.0.0.1'},'Check /etc/hosts storage alias')
    env=base/'geolab.env'
    override=base/'storage.yml'
    files=['docker-compose.yml','docker-compose.override.local.yml','docker-compose.override.standalone.yml','../compose.geolab.stage.yml','../storage.yml']
    save(override,"""services:
  rustfs:
    networks:
      default:
        aliases: [qfc-storage.test]
    environment:
      RUSTFS_ADDRESS: "0.0.0.0:8009"
    ports: !override ["127.0.0.1:8009:8009", "127.0.0.1:8010:9001"]
    healthcheck:
      test: ["CMD-SHELL", "curl -fsS http://localhost:8009/health && curl -fsS http://localhost:9001/rustfs/console/health"]
""")
    if not env.exists():
        template=Path('.env.example').read_text()
        m=re.search(r"(?ms)^STORAGES=\s*'(.+?)'",template)
        check(m,'Unexpected STORAGES format')
        obj=json.loads(m[1])
        user='qfc'+secrets.token_hex(8)
        pw=secrets.token_hex(20)
        found=[]
        def replace(o):
            if isinstance(o,dict):
                if {'access_key','secret_key','endpoint_url'}<=o.keys():
                    o.update(access_key=user,secret_key=pw,endpoint_url='http://qfc-storage.test:8009')
                    found.append(True)
                for v in o.values(): replace(v)
            if isinstance(o,list):
                for v in o: replace(v)
        replace(obj)
        check(len(found)==1,'Unexpected storage count')
        template=template[:m.start()]+"STORAGES='"+json.dumps(obj,separators=(',',':'))+"'"+template[m.end():]
        values=dict(SECRET_KEY=secrets.token_hex(40),SALT_KEY=secrets.token_hex(18),OBJECT_STORAGE_ROOT_USER=user,
            OBJECT_STORAGE_ROOT_PASSWORD=pw,WEBDAV_PASSWORD=secrets.token_hex(20),POSTGRES_HOST='geolab_postgis',
            POSTGRES_DB='qfieldcloud_db',POSTGRES_USER='qfc_app',POSTGRES_PASSWORD=db,POSTGRES_PORT='5432',
            POSTGRES_SSLMODE='disable',QFIELDCLOUD_HOST='localhost',COMPOSE_FILE=':'.join(files))
        for k,v in values.items():
            template,n=re.subn('(?m)^'+k+'=.*$',k+'='+v,template)
            check(n==1,'Check template key '+k)
        save(env,template)
    check(env.stat().st_mode&0o077==0,'Check geolab.env permissions')
    launcher=base/'qfc'
    save(launcher,'''#!/usr/bin/env bash
set -eu
cd "$HOME/geolab-qfield/QFieldCloud"
unset COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME GEOLAB_QFC_PASSWORD
exec docker compose --env-file ../qfc-db.env --env-file ../geolab.env -f docker-compose.yml -f docker-compose.override.local.yml -f docker-compose.override.standalone.yml -f ../compose.geolab.stage.yml -f ../storage.yml "$@"
''')
    launcher.chmod(0o700)
    cfg=json.loads(command([str(launcher),'config','--format','json']))
    s=cfg['services']
    check('db' not in s and all(p.get('host_ip')=='127.0.0.1' for v in s.values() for p in v.get('ports',[])),'Port isolation failed')
    rust=s['rustfs']['environment']
    check(rust['RUSTFS_ADDRESS']=='0.0.0.0:8009','RustFS port mismatch')
    for service in ('app','worker_wrapper','createbuckets'):
        e=s[service]['environment']
        if service!='createbuckets':
            check(e['POSTGRES_PASSWORD']==db and e['POSTGRES_HOST']=='geolab_postgis','DB mismatch')
        if 'STORAGES' in e:
            storage=e['STORAGES']
            check(all(v in storage for v in [rust['RUSTFS_ACCESS_KEY'],rust['RUSTFS_SECRET_KEY'],'http://qfc-storage.test:8009']),'Storage mismatch')
        else: check(service=='worker_wrapper','Missing STORAGES')
    say('PASS 06 | Compose validated, database override active, storage settings match. No services started.')
    say('Build targets: '+', '.join(k for k,v in s.items() if v.get('build')))
    for k,v in s['nginx'].get('environment',{}).items():
        if k in ['QFIELDCLOUD_TLS_CERT','QFIELDCLOUD_TLS_KEY','QFIELDCLOUD_TLS_DHPARAMS'] and re.fullmatch(r'/[a-zA-Z0-9._/-]+',v or ''): say(k+' '+v)
    say('mkcert active in default profile: '+str('mkcert' in s))
    say('TLS files present: '+str([p.name for p in Path('conf/nginx/certs').glob('*.pem')]))
    say('Next: TLS and build. Runtime storage and HTTPS still untested.')
say('\n## '+datetime.datetime.now().astimezone().isoformat()+' | Step 06')
try: main()
except Exception as e:
    say('STOP | '+str(e) if isinstance(e,(RuntimeError,KeyError,OSError,json.JSONDecodeError)) else 'STOP | '+type(e).__name__)
    sys.exit(1)
