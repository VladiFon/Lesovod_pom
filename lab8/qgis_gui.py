import os,sys,traceback,json,sqlite3
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from qgis.utils import iface
from qgis.core import Qgis
from qgis.PyQt.QtWidgets import QMessageBox,QAction
from qgis.PyQt.QtCore import QTimer
sys.path.insert(0,os.environ['QGIS_SOURCE'])
def test():
 import lesovod_bridge
 from lesovod_bridge import settings
 plugin=lesovod_bridge.classFactory(iface)
 plugin.initGui()
 action=next(a for a in iface.mainWindow().findChildren(QAction) if a.text()=='Опубликовать в Лесовод')
 def ring(x,y,s):
  return [[x,y],[x+s,y],[x+s,y+s],[x,y+s],[x,y]]
 def feat(uid,geom):
  return dict(type='Feature',properties=dict(num_lch=1,uid=uid),geometry=geom)
 fs=[feat(1,dict(type='Polygon',coordinates=[ring(22,50,2),ring(22.2,50.2,.5)[::-1]])),
     feat(2,dict(type='MultiPolygon',coordinates=[[ring(25,51,.3)],[ring(26,52,.3)]]))]
 messages=[]
 def notice(kind):
  return lambda *a:messages.append(kind)
 def rows():
  with closing(sqlite3.connect(Path(os.environ['TEST_DB']).as_uri()+'?mode=ro',uri=True)) as c:
   return c.execute('select batch_id,geom_geojson from imported_map_layer order by id').fetchall()
 values=dict(lesovod_base_url=os.environ['PROXY'],lesovod_token=os.environ['TEST_KEY'],lesnichestvo_num='',source_epsg=None)
 with patch.object(settings,'load',return_value=values),patch.object(plugin,'_read_lesoseki',return_value=(fs,[])),patch.object(QMessageBox,'information',notice('ok')),patch.object(QMessageBox,'critical',notice('error')),patch.object(QMessageBox,'warning',notice('warning')):
  action.trigger()
  initial=rows()
  assert messages==['ok'] and [json.loads(r[1]) for r in initial]==[f['geometry'] for f in fs],messages
  fs[0]['geometry']['coordinates']=[[[21,50],[23,52],[21,52],[23,50],[21,50]]]
  action.trigger()
  assert messages[-1]=='error' and rows()==initial
  fs[0]['geometry']['coordinates']=[ring(21,49,1)]
  action.trigger()
  assert messages==['ok','error','error'] and rows()==initial,messages
  print(Qgis.QGIS_VERSION,messages,flush=True)
 plugin.unload()
def run():
 try:test()
 except BaseException:
  traceback.print_exc()
  os._exit(1)
 os._exit(0)
QTimer.singleShot(300,run)
