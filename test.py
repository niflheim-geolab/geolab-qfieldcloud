"""Run in an isolated home against a copy of the sample."""
import os, shutil, tempfile, runpy
from pathlib import Path
from qgis.core import (QgsApplication, QgsProject, QgsGeometry, QgsPointXY, QgsVectorLayerUtils)
from qgis.PyQt.QtGui import QImage
with tempfile.TemporaryDirectory() as tmp:
    os.environ['HOME']=tmp
    app=QgsApplication([],False)
    app.initQgis()
    folder=Path(tmp)/'project'
    shutil.copytree('kit/source',folder)
    project=QgsProject.instance()
    assert project.read(str(folder/'GeoLab_Sync.qgz'))
    assert all(x.isValid() for x in project.mapLayers().values())
    assert project.mapLayersByName('SurveyGrid')[0].featureCount()==9
    def check(prefix):
        assert runpy.run_path('kit/check.py')['result'].startswith(prefix)
    check('Expected one observation')
    layer=project.mapLayersByName('Observations')[0]
    assert layer.startEditing()
    f=QgsVectorLayerUtils.createFeature(layer,QgsGeometry.fromPointXY(QgsPointXY(294330,6700300)))
    f['comment']='QF-001'
    f['substrate']='Sand'
    f['photo']='DCIM/test.jpg'
    assert layer.addFeature(f) and layer.commitChanges()
    check('Missing photo')
    (folder/'DCIM').mkdir(exist_ok=True)
    img=QImage(32,32,QImage.Format_RGB32)
    img.fill(0xff226677)
    assert img.save(str(folder/'DCIM/test.jpg'))
    check('PASS')
    project.clear()
