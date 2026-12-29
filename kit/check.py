from qgis.core import QgsProject
from pathlib import Path
import datetime,uuid
def verify():
    p=QgsProject.instance()
    l=p.mapLayersByName('Observations')[0]
    g=p.mapLayersByName('SurveyGrid')[0]
    rows=list(l.getFeatures())
    if len(rows)!=1: return 'Expected one observation, found '+str(len(rows))
    r=rows[0]
    if r['comment']!='QF-001' or r['substrate']!='Sand': return 'Check comment and substrate'
    uuid.UUID(str(r['obs_uuid']))
    if not r['observed_at'] or not r['observed_at'].isValid(): return 'Missing timestamp'
    if not any(c['cell']=='B2' and c.geometry().contains(r.geometry()) for c in g.getFeatures()): return 'Point outside B2'
    root=Path(p.absolutePath()).resolve()
    photo=Path(str(r['photo']))
    dst=(root/photo).resolve()
    if photo.is_absolute() or root not in dst.parents or not dst.is_file() or dst.stat().st_size==0: return 'Missing photo or invalid relative photo path'
    return 'PASS | QF-001, B2, Sand, UUID, timestamp and nonempty local attachment verified'
try: result=verify()
except Exception as exc: result='Check project or fields: '+str(exc)
print(result)
log=Path.home()/'geolab-qfield/deployment.md'
if log.is_file():
    with log.open('a') as out: print('\n'+datetime.datetime.now().astimezone().isoformat()+' | Step 16 | '+result,file=out)
