import io
import os
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import database
from app.main import app
from app.auth import get_current_user
from app.requests_xlsx import volumes


class Applications(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=str(Path(tmp.name)/'trial.db')
        override=patch.object(database,'DB_PATH',path)
        override.start()
        self.addCleanup(override.stop)
        database.init_db()
        self.c=c=sqlite3.connect(path)
        self.addCleanup(c.close)
        for k,v in [('nazvanie_leshoza','Учебный'),('nazvanie_lesnichestva','Тестовое')]:
            c.execute('INSERT OR REPLACE INTO kniga_lvlr_nastroyki VALUES(?,?)',(k,json.dumps(v)))
        raw=json.dumps({'poroda_volumes':{'Е':{'krupnaya':8,'srednyaya':2,'melkaya':0,'drovyanaya':4}}})
        for did,group in enumerate(['бюджет','хозрасчёт',None,'бюджет','бюджет'],1):
            c.execute("""INSERT INTO delyanka(id,nazvanie,status,hoz_sekciya,nomer_lesorubochnogo_bileta,
              data_lesorubochnogo_bileta,srok_okonchaniya_zagotovki,srok_okonchaniya_vyvozki)
              VALUES(?,?,'активна',?,?,'01.01.2026','30.01.2026','01.02.2026')""",(did,str(did),group,'00'+str(did)))
            for v,cut in ([(1,1),(2,1),(2,2)] if did==1 else [(1,1)]):
                c.execute("""INSERT INTO delyanka_item(delyanka_id,kvartal,vydel,lesoseka_nomer,ploshad,
                    lesxoz,lesnichestvo,vid_rubki_kod,mdo_raw_json) VALUES(?,79,?,?,1.2,?,?,'ССР',?)""",
                    (did,v,cut,'Учебный' if did!=4 else 'Другой','Тестовое' if did!=5 else 'Иное',raw))
        c.commit()
        self.client=TestClient(app)
        self.addCleanup(self.client.close)
        app.dependency_overrides[get_current_user]=lambda:{'role':'admin','login':'test'}
        self.addCleanup(app.dependency_overrides.pop,get_current_user)
        self.url='/api/otsrochka/requests/'
        r=self.client.get(self.url+'list')
        self.assertEqual(r.status_code,200,r.text[:120])
        self.data=r.json()
        self.payload=dict(issued='2026-02-12',until='2026-03-17',forester='Тест',director='Директор',fingerprint=self.data['fingerprint'])

    def send(self,ids,**options):
        return self.client.post(self.url+'export',json={**self.payload,'ids':ids,**options})

    def test_selection(self):
        self.assertEqual([p['id'] for p in self.data['plots']],[1,2,3])
        for ids in ([],[3],[1,4],[5],[999]):
            self.assertGreaterEqual(self.send(ids).status_code,400)
        self.assertEqual(self.send([1],until='2026-01-02').status_code,422)
        self.c.execute("update delyanka set hoz_sekciya='хозрасчёт' where id=1")
        self.c.commit()
        self.assertEqual(self.send([1]).status_code,409)

    def test_workbook(self):
        before=self.c.execute('select * from delyanka').fetchall()
        for ids in ([1],[2],[1,2],[1,2,1]):
            r=self.send(ids,other='2026-04-01')
            self.assertEqual(r.status_code,200,r.content[:60])
            b=load_workbook(io.BytesIO(r.content))
            self.assertEqual(b.sheetnames,['БТ','ХТ'])
            for i,s in enumerate(b,1):
                self.assertEqual(s.page_setup.orientation,'landscape')
                self.assertIn('A6:O7',str(s.merged_cells))
                if i not in ids:
                    self.assertIsNone(s['A10'].value)
                    continue
                self.assertEqual(s['A10'].value,'00'+str(i))
                self.assertEqual(s['G10'].value,10)
                self.assertEqual(s['H10'].value,4)
                self.assertEqual(s['O10'].value.month,i+2)
                self.assertIsNone(s['I10'].value)
                self.assertIsNone(s['J10'].value)
                if i==1:
                    self.assertEqual(s['G13'].value,'=SUM(G10:G12)')
                    self.assertEqual(s['D12'].comment.text,'Лесосека №2')
                    self.assertEqual(s['D11'].value,'2')
            if i in ids and 1 in ids and os.getenv('EXAMPLE'):
                Path(os.environ['EXAMPLE']).write_bytes(r.content)
        self.assertEqual(self.c.execute('select count(*) from otsrochka_requests').fetchone()[0],3)
        self.assertEqual(before,self.c.execute('select * from delyanka').fetchall())

    def test_scope_and_permission(self):
        app.dependency_overrides[get_current_user]=lambda:{"role":"worker","login":"worker"}
        self.assertEqual(self.client.get(self.url+'list').status_code,403)
        self.assertEqual(self.send([1]).status_code,403)

    def test_missing(self):
        self.assertTrue(self.data['plots'][0]['warnings'])
        self.assertEqual(volumes({},{}),([None]*3,[None]*3))

    def test_complete(self):
        item={'mdo_raw_json':json.dumps({'poroda_volumes':{'Е':dict(krupnaya=10,srednyaya=0,melkaya=0,drovyanaya=2)}})}
        limits,rest=volumes(item,{'Е':{'KR':dict(limit=10,fakt=1,fakt_egais=3),'DROVA':dict(limit=2,fakt=1),'HVOROST':dict(limit=4,fakt=3)}})
        self.assertEqual((limits,rest),([10,2,4],[7,1,1]))

    def test_profile(self):
        self.c.execute('DELETE FROM kniga_lvlr_nastroyki')
        self.c.commit()
        url=self.url+'settings'
        values=dict(org='Учебный',forest='Тестовое',director='Директор',forester='Лесничий')
        self.assertIn(['Учебный','Тестовое'],self.client.get(url).json()['choices'])
        self.assertEqual(self.client.put(url,json={**values,'org':'XXX'}).status_code,422)
        self.assertEqual(self.client.put(url,json=values).status_code,200)
        self.assertEqual(self.client.get(url).json()['values'],values)
        data=self.client.get(self.url+'list').json()
        self.assertEqual([x['id'] for x in data['plots']],[1,2,3])
        self.assertEqual(self.send([1],fingerprint=data['fingerprint']).status_code,200)
        self.assertEqual(self.c.execute('select count(*) from kniga_lvlr_nastroyki').fetchone()[0],0)
        app.dependency_overrides[get_current_user]=lambda:{"role":"lesovod","login":"test"}
        self.assertEqual(self.client.put(url,json={**values,'org':'Другой'}).status_code,403)
