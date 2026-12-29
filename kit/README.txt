GeoLab local synchronisation test
Open source/GeoLab_Sync.qgz in QGIS. All locations are synthetic.
Convert the current project to a private QFieldCloud project using QFieldSync.
Keep its desktop sync directory separate from source. Include both GeoPackages.
Use offline editing for Observations. Keep SurveyGrid read-only and available offline.
Download the cloud project in QField. Add one point inside B2, Sand, comment QF-001.
Attach a non-sensitive test picture and save. Sync changes and wait for job completion.
In QGIS pull the cloud files including attachments into the linked desktop project.
Open that project and run check.py in the QGIS Python console editor.
The check appends to ~/geolab-qfield/deployment.md if present.
It checks the returned data and file presence. Open the photo to verify the actual image.
