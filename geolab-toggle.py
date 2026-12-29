#!/usr/bin/python3
"""KDE launcher for the local GeoLab QFieldCloud stack."""
import datetime,fcntl,json,os,shutil,subprocess,sys,time
from pathlib import Path
os.umask(0o077)
base=Path.home()/'geolab-qfield'
tool=base/'geolab-toggle.py'
qfc=str(base/'qfc')
db='geolab_postgis'
services=['rustfs','memcached','app','worker_wrapper','nginx']
url='https://localhost/api/v1/status/'
def run(*cmd,soft=False):
    p=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if p.returncode and not soft:
        raise RuntimeError(' '.join(cmd[:3])+' failed. '+p.stderr.strip()[-450:])
    return p.stdout.strip() if not p.returncode else ''
def event(msg):
    print(msg,flush=True)
    with (base/'toggle.log').open('a') as f:
        print(datetime.datetime.now().astimezone().isoformat(),msg,file=f)
def states():
    return set(run(qfc,'ps','--services','--status','running',*services).splitlines()).intersection(services)
def healthy():
    raw=run('curl','--noproxy','localhost','--fail','--silent','--max-time','4',url,soft=True)
    try: data=json.loads(raw)
    except ValueError: return False
    return isinstance(data,dict) and data.get('database')=='ok' and data.get('storage')=='ok'
def wait(label,fn,seconds=90):
    print('Waiting for '+label+' ...',flush=True)
    end=time.monotonic()+seconds
    while True:
        if fn():return
        if time.monotonic()>=end:raise RuntimeError('Timed out waiting for '+label+'. Check status and logs.')
        time.sleep(2)
def start():
    event('Starting QFieldCloud')
    if run('docker','inspect','-f','{{.State.Running}}',db)!='true':
        run('docker','start',db)
    wait('PostgreSQL',lambda: run('docker','exec',db,'pg_isready','-U','qfc_app','-d','qfieldcloud_db',soft=True).endswith('accepting connections'))
    for group in [services[:2],services[2:4],services[4:]]:
        print('Starting '+' '.join(group),flush=True)
        run(qfc,'up','-d','--no-deps','--no-build','--no-recreate','--wait','--wait-timeout','120',*group)
    wait('verified HTTPS, database and storage',lambda:healthy() and len(states())==5)
    event('ON | All five services running. HTTPS, database and storage OK.')
def stop():
    event('Stopping QFieldCloud')
    run(qfc,'stop','-t','900','nginx','worker_wrapper','app')
    run(qfc,'stop','rustfs','memcached')
    if states():raise RuntimeError('Some services are still running.')
    event('OFF | QFieldCloud stopped. Shared PostgreSQL left unchanged.')
def install():
    desktop=Path(run('xdg-user-dir','DESKTOP')).expanduser()
    if not desktop.is_absolute() or desktop==Path.home():raise RuntimeError('KDE Desktop folder unavailable.')
    paths=[desktop/'GeoLab-QFieldCloud.desktop',Path.home()/'.local/share/applications/GeoLab-QFieldCloud.desktop']
    entry='''[Desktop Entry]
Type=Application
Name=GeoLab QFieldCloud
Comment=Start or stop the local QFieldCloud services
Icon=network-server
Terminal=true
Exec=/usr/bin/python3 "'''+str(tool)+'''" desktop
Categories=Utility;
Actions=Status;Start;Stop;Restart;
'''
    for action in ['Status','Start','Stop','Restart']:
        entry+='\n[Desktop Action '+action+']\nName='+action+'\nExec=/usr/bin/python3 "'+str(tool)+'" desktop '+action.lower()+'\n'
    for p in paths:
        if p.exists() and p.read_text()!=entry:raise RuntimeError('Existing launcher left unchanged: '+str(p))
    if tool.exists() and tool.read_bytes()!=Path(__file__).read_bytes():raise RuntimeError('Different installed script exists: '+str(tool))
    if not tool.exists():shutil.copyfile(__file__,tool)
    tool.chmod(0o700)
    for p in paths:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(entry);p.chmod(0o700);print(p)
    with (base/'deployment.md').open('a') as f:
        print('\n'+datetime.datetime.now().astimezone().isoformat()+' | KDE QFieldCloud toggle installed. Docker restart policies unchanged.',file=f)
    event('Launcher installed. No containers changed.')
def main(action):
    if not os.access(qfc,os.X_OK):raise RuntimeError('Missing executable '+qfc)
    os.chdir(base)
    lock=(base/'toggle.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise RuntimeError('Another GeoLab action is running.')
    if action=='install':return install()
    if action=='logs':
        return subprocess.run([qfc,'logs','--tail=15',*services]).returncode
    active=states()
    if action=='status':
        print(run(qfc,'ps','-a',*services))
        print('Running:',len(active),'/ 5. HTTPS database and storage:', 'OK' if healthy() else 'unavailable')
        ids=run(qfc,'ps','-aq',*services).splitlines()
        print(run('docker','inspect','-f','{{.Name}} restart={{.HostConfig.RestartPolicy.Name}}',db,*ids))
        return
    if action=='toggle':
        action='stop' if len(active)==5 else 'start'
        if active and len(active)<5:print('Partial stack detected. Completing startup.')
    if action in ('stop','restart'):stop()
    if action in ('start','restart'):start()
    if action not in ('stop','start','restart'):raise RuntimeError('Use install, status, start, stop, restart, toggle or logs.')
if __name__=='__main__':
    args=sys.argv[1:]
    desktop=args[:1]==['desktop']
    if desktop:args=args[1:]
    action=args[0] if args else ('toggle' if desktop else 'status')
    code=0
    try:code=main(action) or 0
    except (OSError,RuntimeError,KeyboardInterrupt) as exc:
        print('Error:',exc,flush=True)
        if base.is_dir():event('FAILED | '+action)
        code=1
    if desktop:
        if code or action=='status':
            try:input('Press Enter to close ...')
            except EOFError:pass
        else:time.sleep(4)
    sys.exit(code)
