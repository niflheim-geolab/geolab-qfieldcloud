import os, pathlib, re, subprocess, datetime, sys
os.umask(0o077)
base=pathlib.Path.home()/'geolab-qfield'
os.chdir(base/'QFieldCloud')
log=(base/'deployment.md').open('a')
def say(s):
    print(s,flush=True)
    print(s,file=log,flush=True)
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def run(*args,stdin=None):
    r=subprocess.run(args,input=stdin,text=True,capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.replace(password,'[hidden]')[:700] or 'Command failed')
    return r.stdout.strip()
def admin(query):
    return run('docker','exec','-i','geolab_postgis','psql','-XwqAt','-v','ON_ERROR_STOP=1','-U','gis','-d','qfieldcloud_db',stdin=query)
def probe(p):
    return run('docker','run','--rm','-i','--pull=never','--network','geolab_default','--entrypoint','sh',image,
      '-ec','read -r PGPASSWORD; export PGPASSWORD PGCONNECT_TIMEOUT=6 PGSSLMODE=disable; exec psql -XwqAt -v ON_ERROR_STOP=1 -h geolab_postgis -U qfc_app -d qfieldcloud_db',
      stdin=p+'\n'+"""SELECT current_database(),current_user,has_schema_privilege('public','CREATE');
SELECT extname,extversion FROM pg_extension WHERE extname IN ('btree_gist','postgis') ORDER BY extname;
""")
password='[unloaded]'
say('\n## '+datetime.datetime.now().astimezone().isoformat()+' | Step 05')
try:
    check(run('git','rev-parse','HEAD')=='2539535c9d3a73b76d41eea3594dc277f9ea360b','Checkout changed')
    match=re.fullmatch(r'GEOLAB_QFC_PASSWORD=([a-f0-9]{64})',(base/'qfc-db.env').read_text().strip())
    check(match,'Unexpected credential file format')
    password=match[1]
    image=run('docker','inspect','-f','{{.Image}}','geolab_postgis')
    check(re.fullmatch('sha256:[0-9a-f]{64}',image),'Unexpected image ID')
    check(admin("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database();")=='qfc_app','Unexpected database owner')
    check(probe(password).startswith('qfieldcloud_db|qfc_app|t'),'Network test failed')
    say('PASS | Temporary client on geolab_default reached geolab_postgis:5432 as qfc_app')
    paths=[p for p in pathlib.Path('docker-app').rglob('*.py') if 'settings' in str(p) and 'django.contrib.gis.db.backends.postgis' in p.read_text(errors='ignore')]
    if paths: say('PostGIS backend reference in '+str(paths[0]))
    else: say('PostGIS backend unconfirmed. Deferring postgis.')
    admin('BEGIN; CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public; '+('CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA public;' if paths else '')+' COMMIT;')
    result=probe(password)
    check('btree_gist|' in result and (not paths or 'postgis|' in result),'Extension check failed')
    say(result)
    sample=pathlib.Path('.env.example').read_text()
    names=re.findall(r'(?m)^\s*(?:export +)?([A-Za-z_]\w*)\s*=',sample)
    say('Template keys only: '+', '.join(names))
    for file in ['docker-compose.yml','docker-compose.override.local.yml','docker-compose.override.standalone.yml']:
        for line in pathlib.Path(file).read_text().splitlines():
            if re.search(r'(?i)mkcert|\.pem\b|/certs/|\.crt\b',line) and not re.search(r'(?i)password|secret|token|BEGIN ',line):
                say(file+' '+line.strip()[:160])
    say('PASS 05 | Network and listed extensions verified. Application startup pending.')
except Exception as e:
    say('STOP | '+str(e).replace(password,'[hidden]'))
    sys.exit(1)
