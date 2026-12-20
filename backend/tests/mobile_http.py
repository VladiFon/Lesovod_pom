"""Самостоятельный HTTP-стенд. Использует только временные файлы и loopback."""
import os
import sys
import socket
import secrets
import sqlite3
import tempfile
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import httpx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def guard(event,args):
    if event=='socket.connect' and args[0].family in (socket.AF_INET,socket.AF_INET6):
        if args[1][0]!='127.0.0.1':
            raise RuntimeError('Внешнее соединение запрещено')


sys.addaudithook(guard)
if len(sys.argv)>1:
    import uvicorn
    from app import main, bot_scheduler_fon
    import forest_map
    main.signaly.zapustit_fon = bot_scheduler_fon.zapustit_fon = forest_map.warm_layer_cache = lambda *a: None
    uvicorn.run(main.app,host='127.0.0.1',port=int(sys.argv[1]),access_log=False)
    sys.exit()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db = root/'test.db'
        env = dict(PATH=os.environ['PATH'],HOME=tmp,LANG='C.UTF-8',LESOVOD_DB_PATH=str(db),
                   LESOVOD_STORAGE_DIR=str(root/'storage'),LESOVOD_APP_DIR=tmp)
        os.environ.update(env)
        from app import database
        import webext
        assert Path(database.DB_PATH)==db
        database.init_db()
        pin = str(100000+secrets.randbelow(900000))
        with closing(database.get_connection()) as c:
            sid = webext.create_sotrudnik(c,'field',pin,'Тест','Мастер леса')
            task = webext.create_work_plan_item(c,sid,'2026-01-01','test')
            import db as legacy
            site = legacy.create_lesokultury_uchastok(c,kvartal='12',vydel='1',ploshad=1)
            webext.create_sotrudnik(c,'other',pin,'Другой')
            c.commit()
        def sql(query):
            with closing(sqlite3.connect(db)) as c:
                rows=c.execute(query).fetchall()
                c.commit()
                return rows
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            port=s.getsockname()[1]
        url='http://127.0.0.1:'+str(port)
        with httpx.Client(base_url=url,timeout=15,trust_env=False,limits=httpx.Limits(max_keepalive_connections=0)) as client:
            def start():
                proc=subprocess.Popen([sys.executable,__file__,str(port)],env=env,stdout=subprocess.DEVNULL)
                try:
                    for _ in range(200):
                        assert proc.poll() is None
                        try:
                            if client.get('/api/health').is_success:return proc
                        except httpx.ConnectError:time.sleep(.1)
                    raise RuntimeError('Стенд не запустился')
                except BaseException:
                    proc.terminate()
                    proc.wait()
                    raise
            def login(name):
                r=client.post('/api/auth/worker-login',json={'login':name,'pin':pin})
                return {'Authorization':'Bearer '+r.json()['token']}
            proc=start()
            try:
                headers=login('field')
                key={'Idempotency-Key':str(uuid4())}
                path='/api/bot/reports'
                body=dict(telegram_id=f'app:{sid}',tip_raboty='lab',kvartal='12',vydels=['1'])
                def send():
                    return client.post(path,headers={**headers,**key},json=body)
                assert client.post(path,headers=key,json=body).status_code==401
                photo=dict(headers={**headers,'Idempotency-Key':str(uuid4())},files={'file':('a.jpg',b'image')})
                upload=client.post('/api/bot/photo',**photo)
                assert upload.status_code==200,upload.status_code
                assert client.post('/api/bot/photo',**photo).json()==upload.json()
                assert len(list(root.rglob('*.jpg')))==1
                body.update(upload.json())
                with ThreadPoolExecutor(6) as pool:
                    replies=list(pool.map(lambda _:send(),range(6)))
                assert all(r.status_code==200 for r in replies),[r.status_code for r in replies]
                assert len({r.json()['id'] for r in replies})==1
                assert sql('SELECT count(*) FROM raw_reports')==[(1,)]
                print('HTTP_RACE_OK')
                proc.terminate()
                proc.wait()
                proc=start()
                headers=login('field')
                assert send().json()==replies[0].json()
                assert client.post('/api/bot/photo',**photo).json()==upload.json()
                assert client.post(path,headers={**headers,**key},json={**body,'kvartal':'13'}).status_code==409
                assert client.post(path,headers=headers,json=body).is_success
                key={'Idempotency-Key':str(uuid4())}
                assert send().json()['id']!=replies[0].json()['id']
                assert sql('SELECT count(*) FROM raw_reports')==[(3,)]
                print('RESTART_LEGACY_NEW_OK')
                key={'Idempotency-Key':str(uuid4())}
                sql("CREATE TRIGGER fail BEFORE INSERT ON mobile_receipts_v1 BEGIN SELECT RAISE(ABORT,'test'); END")
                assert send().status_code==500
                assert sql('SELECT count(*) FROM raw_reports')==[(3,)]
                sql('DROP TRIGGER fail')
                assert send().is_success
                assert sql('SELECT count(*) FROM raw_reports')==[(4,)]
                print('ROLLBACK_OK')
                for endpoint,payload in [('notes',dict(text='test')),('breakdowns',dict(telegram_id=f'app:{sid}',detail_text='test')),
                                         ('geo-notes',dict(telegram_id=f'app:{sid}',lat=51,lon=24,note_text='lab'))]:
                    h={**headers,'Idempotency-Key':str(uuid4())}
                    r=client.post('/api/bot/'+endpoint,json=payload,headers=h)
                    assert r.is_success,(endpoint,r.status_code)
                    assert client.post('/api/bot/'+endpoint,json=payload,headers=h).json()==r.json()
                print('NOTES_BREAKDOWNS_GEO_OK')
                for endpoint,payload in [
                    ('bot/attendance',dict(status='работаю')),
                    ('bot/trelevka',dict(otkuda='1',kuda='2',obyom=2)),
                    ('bot/smena',dict(vid='remont',chasy=1,tehnika='test',client_id=str(uuid4()))),
                    ('proby',dict(lat=51,lon=24,radius_m=10))]:
                    h={**headers,'Idempotency-Key':str(uuid4())}
                    r=client.post('/api/'+endpoint,json=payload,headers=h)
                    assert r.is_success,(endpoint,r.status_code)
                    assert client.post('/api/'+endpoint,json=payload,headers=h).json()==r.json()
                    print(endpoint,'REPLAY_OK')
                # Один UUID у разных работников не объединяет их заметки.
                key={'Idempotency-Key':str(uuid4())}
                def note(who):
                    r=client.post('/api/bot/notes',headers={**login(who),**key},json={'text':'test'})
                    assert r.is_success
                    return r.json()
                assert note('other')!=note('field')
                print('ACTOR_OK')
                assert client.post(path,headers={**login('other'),**key},json=body).status_code==403
                # Прокси принимает ответ после фиксации, но закрывает канал к клиенту.
                from http.server import BaseHTTPRequestHandler, HTTPServer
                from threading import Thread
                key={'Idempotency-Key':str(uuid4())}
                saved=[]
                class Drop(BaseHTTPRequestHandler):
                    def do_POST(self):
                        raw=self.rfile.read(int(self.headers['Content-Length']))
                        r=client.post(path,content=raw,headers={**headers,**key,'Content-Type':'application/json'})
                        saved.append(r.json()['id'])
                        self.close_connection=True
                with HTTPServer(('127.0.0.1',0),Drop) as proxy:
                    thread=Thread(target=proxy.handle_request,daemon=True)
                    thread.start()
                    try:
                        httpx.post('http://127.0.0.1:'+str(proxy.server_port)+path,json=body,trust_env=False,timeout=15)
                    except httpx.RemoteProtocolError:
                        pass
                    else:
                        raise AssertionError('Нет обрыва')
                    thread.join(15)
                assert saved==[send().json()['id']]
                assert sql('SELECT count(*) FROM raw_reports')==[(5,)]
                print('LOST_REPLY_OK')
                photo2=client.post('/api/bot/photo',headers={**headers,'Idempotency-Key':str(uuid4())},files=photo['files']).json()
                assert photo2!=upload.json()
                card=dict(proby=[dict(nomer='1',razmer=2)],rezultaty=[dict(poroda='С',vysazheno=10,prizhilos=8)])
                for endpoint,payload in [
                    (f'bot/work-plan/{task}/complete',None),
                    (f'lesokultury/{site}/inventarizatsiya',dict(**card,god=1)),
                    (f'lesokultury/{site}/perevod',dict(**card,reshenie='доработать')),
                    (f'lesokultury/{site}/polya',dict(podvydel='2')),
                    ('uhody/proby',dict(kvartal='12',vydel='1',ploshad_vydela=1,
                        rows=[dict(poroda='С',shirina=1,vysota=1,dlina=1)],
                        form=dict(kol_ploshadok=1,ploshad_ploshadki=100,ploshad_lesoseki=1),
                        foto_stolb_delyanki=upload.json()['photo_path'],foto_stolb_proby=photo2['photo_path']))]:
                    h={**headers,'Idempotency-Key':str(uuid4())}
                    method=client.patch if endpoint.endswith('/polya') else client.post
                    r=method('/api/'+endpoint,json=payload,headers=h)
                    assert r.is_success,(endpoint,r.status_code,r.text[:140])
                    assert method('/api/'+endpoint,json=payload,headers=h).json()==r.json()
                    print(endpoint,'REPLAY_OK')
                # Незавершённый отчёт и квитанции переживают смену обоих каталогов.
                proc.terminate()
                proc.wait()
                migrated = root / "moved"
                migrated.mkdir()
                db = db.rename(migrated / "copy.db")
                storage = (root / "storage").rename(migrated / "storage")
                env.update(LESOVOD_DB_PATH=str(db), LESOVOD_STORAGE_DIR=str(storage))
                proc = start()
                headers = login("field")
                photo["headers"].update(headers)
                new = client.post("/api/bot/photo", **photo)
                assert new.status_code == 200, new.text
                dst = Path(new.json()["photo_path"])
                assert storage in dst.parents and dst.read_bytes() == b"image"
                report = dict(telegram_id=f"app:{sid}", tip_raboty="test", photo_path=upload.json()["photo_path"])
                replay = {**headers, "Idempotency-Key":str(uuid4())}
                first = client.post("/api/bot/reports", headers=replay, json=report)
                assert first.is_success, first.text
                report.update(new.json())
                second = client.post("/api/bot/reports", headers=replay, json=report)
                assert second.json() == first.json(), second.text
                assert sql("SELECT photo_path FROM raw_reports ORDER BY id DESC LIMIT 1") == [(str(dst),)]
                dst.rename(dst.with_suffix(".absent"))
                assert client.post("/api/bot/photo", **photo).status_code == 409
                print("MOVE_RETRY_OK")
            finally:
                proc.terminate()
                proc.wait()


if __name__=='__main__':
    assert __debug__
    main()
