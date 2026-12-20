"""Запуск из корня интеграционной ветки этапа 7."""
from pathlib import Path
import os
script=Path('lab/stage7.py').resolve()
scope={'__file__':str(script)}
exec(compile(script.read_text().split('def android():')[0],str(script),'exec'),scope)
globals().update(scope)
trace=scope["trace"]=[]
class Drop(Fault):
 def do_POST(self):
  if len(trace)>=3:
   self.rfile.read(int(self.headers['Content-Length']))
   trace.append(('cut',0,None))
   self.close_connection=True
   return
  super().do_POST()
try:
 scope["start"](d)
 globals().update(scope)
 proxy=ThreadingHTTPServer(('127.0.0.1',0),Drop)
 threading.Thread(target=proxy.serve_forever,daemon=True).start()
 env=dict(PATH=os.environ['PATH'],LANG='C.UTF-8',HOME=str(root),QGIS_SOURCE=os.environ['QGIS_SOURCE'],PROXY='http://127.0.0.1:'+str(proxy.server_port),TEST_KEY=key,TEST_DB=str(d/'lesovod.db'),http_proxy='http://127.0.0.1:1',https_proxy='http://127.0.0.1:1',no_proxy='127.0.0.1')
 result=subprocess.run(['xvfb-run','-a','qgis','--nologo','--noplugins','--noversioncheck','--profiles-path',str(root/'profiles'),'--code',os.environ['GUI_SCRIPT']],env=env,timeout=55)
 print('trace',[(x[1],x[2]) for x in trace])
 assert result.returncode==0 and trace[0][0]==trace[1][0] and [x[1] for x in trace]==[200,200,400,0,0] and trace[1][2]
finally:
 if 'proc' in scope:scope['stop']()
 tmp.cleanup()
