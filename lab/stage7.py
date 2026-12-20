import os,sys,socket,threading,sqlite3,time,secrets,tempfile,json,subprocess,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from contextlib import closing
import httpx,uvicorn
from docx import Document
from PIL import Image
base=Path(__file__).resolve().parents[1]
if not __debug__ or (len(sys.argv)==1 and any(k.startswith('LESOVOD_') for k in os.environ)):
 raise RuntimeError('Нужен чистый процесс без LESOVOD_* и с включёнными assert')
os.environ['DIST']=str(base/'frontend/dist')
assert (base/'frontend/dist/index.html').is_file()
sys.path[:0]=[str(base/'backend'),str(Path(os.environ['QGIS_SOURCE']))]
def local(sock,addr):
 if sock.family in (socket.AF_INET,socket.AF_INET6) and addr[0]!='127.0.0.1': raise RuntimeError('external')
def guard(event,args):
 if event=='socket.connect':local(*args)
sys.addaudithook(guard)
if len(sys.argv)>1:
 assert sys.argv[1].isdigit() and Path(os.environ['LESOVOD_APP_DIR']).parent.name.startswith('tmp')
 from app import main,bot_scheduler_fon,database
 import config,forest_map
 assert database.DB_PATH==os.environ['LESOVOD_DB_PATH'] or str(database.DB_PATH)==os.environ['LESOVOD_DB_PATH']
 config.LCH_MAP={'А':1,'Б':2}
 main.signaly.zapustit_fon=bot_scheduler_fon.zapustit_fon=forest_map.warm_layer_cache=lambda *a:None
 from fastapi.staticfiles import StaticFiles
 main.app.mount('/',StaticFiles(directory=os.environ['DIST'],html=True))
 uvicorn.run(main.app,host='127.0.0.1',port=int(sys.argv[1]),access_log=False)
 sys.exit()
from lesovod_bridge import publisher as p
tmp=tempfile.TemporaryDirectory();root=Path(tmp.name)
d=root/'first';d.mkdir()
key=secrets.token_hex();pin=str(100000+secrets.randbelow(900000));pwd=secrets.token_hex()
def setup(d):
 os.environ.update(LESOVOD_DB_PATH=str(d/'lesovod.db'),LESOVOD_APP_DIR=str(d),LESOVOD_RESOURCE_DIR=str(base/'backend/legacy/templates'),LESOVOD_STORAGE_DIR=str(d/'storage'),LESOVOD_MAP_IMPORT_SERVICE_TOKEN=key)
setup(d)
from app import database
import webext
def start(d):
 global proc,url
 setup(d)
 with socket.socket() as s:
  s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 url='http://127.0.0.1:'+str(port)
 proc=subprocess.Popen([sys.executable,__file__,str(port)],stdout=subprocess.DEVNULL)
 for i in range(150):
  assert proc.poll() is None
  try:
   if httpx.get(url+'/api/health').json()['status']=='ok':return
  except httpx.ConnectError:time.sleep(.1)
 raise RuntimeError('startup')
def stop():
 if proc.poll() is None:proc.terminate();proc.wait(10)
def rows():
 with closing(sqlite3.connect(d/'lesovod.db')) as c:
  return c.execute('select batch_id,properties_json,geom_geojson from imported_map_layer order by id').fetchall()
def features(n):
 for i in range(n):
  x=24+(i%100)*.01;y=51+i//100*.01
  yield dict(type='Feature',properties=dict(num_lch=1,uid=i),geometry=dict(type='Polygon',coordinates=[[[x,y],[x+.005,y],[x,y+.005],[x,y]]]))
class Fault(BaseHTTPRequestHandler):
 log_message=lambda *a:None
 def do_GET(self):
  self.forward(None)
 def do_POST(self):
  self.forward(self.rfile.read(int(self.headers['Content-Length'])))
 def forward(self,data):
  r=httpx.request(self.command,url+self.path,headers={'Authorization':self.headers.get('Authorization',''),'Content-Type':'application/json'},content=data,timeout=30)
  if data:
   trace.append((hashlib.sha256(data).hexdigest(),r.status_code,r.json().get('replayed')))
   if len(trace)==1:self.connection.close();return
  self.send_response(r.status_code);self.end_headers();self.wfile.write(r.content)
def android():
 login=url+'/api/auth/worker-login'
 assert httpx.post(login,json=dict(login='field',pin='')).status_code==401
 j=httpx.post(login,json=dict(login='field',pin=pin)).json()
 assert j['worker']['app_identity']==f'app:{sid}' and j['expires_at']
 h={'Authorization':'Bearer '+j['token']}
 for path,params in [('my-delyanki',{}),('reports/duplicate',dict(telegram_id=f'app:{sid}',tip_raboty='lab'))]:
  r=httpx.get(url+'/api/bot/'+path,params=params,headers=h)
  print('mobile',path,r.status_code,type(r.json()),list(r.json())[:4] if isinstance(r.json(),dict) else len(r.json()))
  assert r.is_success
  if params:assert r.json()['duplicate']==None
 if d.name=='first':
  photo=httpx.post(url+'/api/bot/photo',headers=h,files={'file':('lab.jpg',(store/'photo.jpg').read_bytes(),'image/jpeg')}).json()['photo_path']
  report=httpx.post(url+'/api/bot/reports',headers=h,json=dict(telegram_id=f'app:{sid}',tip_raboty='photo',kvartal='12',vydels=['1'],photo_path=photo,lat=51.0,lon=24.0)).json()
  assert report['id'] and report['photo_path']==photo and report['lat']==51
 with closing(sqlite3.connect(d/'lesovod.db')) as c:
  photo,=c.execute("select photo_path from raw_reports where tip_raboty='photo'").fetchone()
 wh={'Authorization':'Bearer '+httpx.post(url+'/api/auth/login',json={'login':'webcheck','password':pwd}).json()['token']}
 res=httpx.get(url+'/api/ai-log/photo',params={'path':photo},headers=wh)
 print('photo',res.status_code)
 assert res.content==(d/'storage/photo.jpg').read_bytes()
def browser():
 if os.getenv('PLAYWRIGHT_LIB'):sys.path.append(os.environ['PLAYWRIGHT_LIB'])
 from playwright.sync_api import sync_playwright
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--disable-background-networking','--disable-dev-shm-usage','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
  page=b.new_page(service_workers='block');errors=[];calls=[]
  page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url+'/') else r.abort())
  page.on('pageerror',lambda e:errors.append(type(e).__name__))
  page.on('response',lambda r:calls.append((r.url.split('?')[0][len(url):],r.status)) if '/api/' in r.url else None)
  page.goto(url)
  page.locator('input').first.fill('webcheck');page.locator('input[type=password]').fill(pwd)
  page.locator('input[type=password]').press('Enter');page.wait_for_timeout(1700)
  assert page.get_by_text('Делянки',exact=True).first.is_visible()
  page.reload();page.wait_for_timeout(1800)
  for label in ('Делянки','Бригады','Задачи'):
   page.get_by_text(label,exact=True).first.click(timeout=4000);page.wait_for_timeout(850)
   print('section',label,calls[-3:])
  assert ('/api/work-plan/',200) in calls and all(code<400 for _,code in calls),calls[-4:]
  print('web',calls[:18],errors)
  assert ('/api/auth/login',200) in calls and not page.locator('input[type=password]').count() and not errors
  b.close()
try:
 start(d)
 store=d/'storage';store.mkdir(exist_ok=True)
 doc=Document();doc.add_paragraph('lab');doc.save(store/'test.docx')
 Image.new('RGB',(20,30)).save(store/'photo.jpg')
 with closing(database.get_connection()) as c:
  webext.create_user(c,'webcheck',pwd,role='lesovod')
  sid=webext.create_sotrudnik(c,'field',pin,'Тест')
  did=c.execute("insert into documents(doc_type,file_name,file_path) values('lab','test.docx',?)",(str(store/'test.docx'),)).lastrowid;c.commit()
 android()
 browser()
 try:p.revision(url,'wrong')
 except p.PublishError as e:print('deny',str(e))
 else:raise AssertionError
 trace=[];proxy=ThreadingHTTPServer(('127.0.0.1',0),Fault)
 threading.Thread(target=proxy.serve_forever,daemon=True).start()
 p.publish('http://127.0.0.1:'+str(proxy.server_port),key,list(features(2)))
 proxy.shutdown()
 assert trace[0][0]==trace[1][0] and [i[2] for i in trace]==[False,True] and len(rows())==2
 print('retry OK')
 rev=p.revision(url,key);bar=threading.Barrier(2)
 def race(n):
  bar.wait()
  try:p.publish(url,key,list(features(n)),expected=rev);return 200
  except p.PublishError as e:
   print('race',e)
   assert 'изменены' in str(e);return 409
 with ThreadPoolExecutor(2) as pool:assert sorted(pool.map(race,[30,40]))==[200,409]
 assert len(rows()) in (30,40)
 big=list(features(10000));t=time.monotonic();p.publish(url,key,big)
 before=rows();print('large',len(before),round(time.monotonic()-t,2))
 assert len(before)==len(big) and all(json.loads(r[1])==f['properties'] and json.loads(r[2])==f['geometry'] for r,f in zip(before,big))
 rev=p.revision(url,key)
 import uuid
 data=json.dumps(dict(operation_id=str(uuid.uuid4()),revision=rev,count=len(big),groups={'1':big})).encode()
 with socket.create_connection(('127.0.0.1',port:=int(url.split(':')[-1]))) as sock:
  sock.sendall(f'POST /api/map/import-layer/replace HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer {key}\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n'.encode()+data[:len(data)//2])
 time.sleep(.5);assert rows()==before and p.revision(url,key)==rev
 print('cut OK',len(data))
 stop()
 def backup(*args):
  subprocess.run([sys.executable,base/'deploy/backup_verify.py',*args],check=True)
 snap=root/'copy';other=root/'trial'
 backup('--db',d/'lesovod.db','--storage',store,'--destination',snap)
 backup('--verify',snap)
 backup('--restore',snap,'--destination',other)
 expected=(store/'test.docx').read_bytes()
 d.rename(root/'offline')
 d=other;start(d)
 assert rows()==before and p.revision(url,key)==rev
 android()
 h={'Authorization':'Bearer '+httpx.post(url+'/api/auth/login',json={'login':'webcheck','password':pwd}).json()['token']}
 assert httpx.get(url+f'/api/documents/{did}/download',headers=h).content==expected
 assert (d/'storage/photo.jpg').read_bytes()==(root/'offline/storage/photo.jpg').read_bytes()
 print('RESTORED SERVER OK')
finally:
 if 'proc' in globals():stop()
 tmp.cleanup()
