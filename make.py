from qgis.core import *
from qgis.PyQt.QtCore import QVariant
from pathlib import Path
import os
a=QgsApplication([],False);a.initQgis()
d=Path('kit/source').resolve()
d.mkdir(parents=True,exist_ok=True)
if any(d.iterdir()): raise SystemExit("Use an empty kit/source directory")
p=QgsProject.instance()
p.setFileName(str(d/'GeoLab_Sync.qgz'))
p.setFilePathStorage(Qgis.FilePathType.Relative)
p.setTitle('GeoLab | Synthetic survey')
crs=QgsCoordinateReferenceSystem('EPSG:25832')
p.setCrs(crs)
def create(name,geom,fields):
    m=QgsVectorLayer(geom+'?crs=EPSG:25832',name,'memory')
    m.dataProvider().addAttributes([QgsField(k,v) for k,v in fields])
    m.updateFields()
    if geom=='Polygon':
        for i in range(3):
            for j in range(3):
                f=QgsFeature(m.fields());f['cell']='ABC'[i]+str(3-j)
                x,y=294000+200*i,6700000+200*j
                f.setGeometry(QgsGeometry.fromRect(QgsRectangle(x,y,x+200,y+200)))
                assert m.dataProvider().addFeatures([f])[0]
    opt=QgsVectorFileWriter.SaveVectorOptions();opt.driverName='GPKG';opt.layerName=name
    path=str(d/(name+'.gpkg'))
    assert QgsVectorFileWriter.writeAsVectorFormatV3(m,path,p.transformContext(),opt)[0]==0
    l=QgsVectorLayer(path+'|layername='+name,name,'ogr');assert l.isValid()
    p.addMapLayer(l)
    return l
g=create('SurveyGrid','Polygon',[('cell',QVariant.String)])
g.setReadOnly(True)
g.renderer().setSymbol(QgsFillSymbol.createSimple(dict(color='#d9eef0',outline_color='#468695',outline_width='0.4')))
s=QgsPalLayerSettings();s.fieldName='cell';t=QgsTextFormat();t.setSize(16)
from qgis.PyQt.QtGui import QColor
t.setColor(QColor('#24546b'));s.setFormat(t);g.setLabeling(QgsVectorLayerSimpleLabeling(s));g.setLabelsEnabled(True)
l=create('Observations','Point',[(k,QVariant.String) for k in ['obs_uuid','observed_at','substrate','comment','photo']][:1]+[('observed_at',QVariant.DateTime)]+[(k,QVariant.String) for k in ['substrate','comment','photo']])
l.renderer().setSymbol(QgsMarkerSymbol.createSimple(dict(name='circle',color='#f15a24',outline_color='#842e14',size='4')))
l.setDisplayExpression('"comment"')
cfg=l.editFormConfig()
for k,typ,opts,expr in [('fid','Hidden',{},None),('obs_uuid','TextEdit',{},'uuid()'),('observed_at','DateTime',{'calendar_popup':True},'now()'),('substrate','ValueMap',{'map':[{k:k} for k in ['Sand','Gravel','Cobble','Rock']]},None),('comment','TextEdit',{},None),('photo','ExternalResource',{'RelativeStorage':1,'StorageMode':0,'DocumentViewer':1,'DocumentViewerHeight':180},None)]:
    idx=l.fields().indexOf(k);assert idx>=0
    l.setEditorWidgetSetup(idx,QgsEditorWidgetSetup(typ,opts))
    if expr:
        l.setDefaultValueDefinition(idx,QgsDefaultValue(expr,False));cfg.setReadOnly(idx,True)
l.setEditFormConfig(cfg)
p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(QgsRectangle(293950,6699950,294650,6700650),crs))
assert p.write()
