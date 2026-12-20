"""HTTP на временной БД. Не стартуем планировщик и не подменяем авторизацию."""
import json
import os
import secrets
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

URL = '/api/map/import-layer/'


def feature(num=1, uid=1):
    return dict(type='Feature', properties=dict(uid=uid, num_lch=num),
                geometry=dict(type='Polygon', coordinates=[[[1,1],[2,1],[2,2],[1,1]]]))


class Layers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'test.db'
        key = secrets.token_hex()
        env = patch.dict(os.environ, LESOVOD_DB_PATH=str(self.path), LESOVOD_APP_DIR=tmp.name,
                         LESOVOD_STORAGE_DIR=tmp.name, LESOVOD_MAP_IMPORT_SERVICE_TOKEN=key)
        env.start()
        self.addCleanup(env.stop)
        from app import database
        from app.routers import map as router
        import db
        import config
        import map_import
        self.mi = map_import
        for obj, attr, value in [(database, 'DB_PATH', str(self.path)), (config, 'DB_PATH', str(self.path)),
                                 (config, 'LCH_MAP', {'А': 1, 'Б': 2})]:
            change = patch.object(obj, attr, value)
            change.start()
            self.addCleanup(change.stop)
        c = sqlite3.connect(self.path)
        db.migrate_schema(c)
        import webext
        webext.ensure_webext_schema(c)
        self.old = map_import.create_import_batch(c, 'qgis_lesoseki', 'А', [feature()])['batch_id']
        map_import.create_import_batch(c, 'лесосеки_qgis', 'Б', [feature(2)])
        c.close()
        app = FastAPI()
        app.include_router(router.router)
        self.client = TestClient(app, raise_server_exceptions=False)
        self.addCleanup(self.client.close)
        self.headers = {'Authorization': 'Bearer '+key}
        self.before = self.rows()

    def rows(self):
        c = sqlite3.connect(self.path)
        try:
            return c.execute('SELECT * FROM imported_map_layer ORDER BY id').fetchall()
        finally:
            c.close()

    def body(self, uid=2):
        state = self.client.get(URL+'revision', headers=self.headers)
        self.assertEqual(state.status_code, 200)
        return dict(revision=state.json()['revision'], operation_id=uuid4().hex,
                    count=1, groups={'1': [feature(uid=uid)]})

    def send(self, body):
        return self.client.post(URL+'replace', json=body, headers=self.headers)

    def test_auth(self):
        for h in [{}, {'Authorization':'Bearer wrong'}]:
            self.assertIn(self.client.post(URL+'replace', json=self.body(), headers=h).status_code, (401,403))
        self.assertEqual(self.rows(), self.before)

    def test_old_plugin(self):
        old = '/api/map/import-layers/'+self.old
        self.assertEqual(self.client.delete(old, headers=self.headers).status_code, 409)
        r = self.client.post('/api/map/import-layer', params=dict(layer_name='лесосеки_qgis'),
                             files={'file':('a.geojson',b'{}')}, headers=self.headers)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.rows(), self.before)

    def test_invalid(self):
        for bad in [dict(count=0),dict(count=2),dict(groups={'1':[]}),dict(groups={'1':[feature(2)]}),
                    dict(groups={'3':[feature(3)]}),dict(groups={'1':[dict(feature(), geometry={})]}),
                    dict(count=2, groups={'1':[feature(),feature()]})]:
            self.assertIn(self.send({**self.body(), **bad}).status_code,(400,422))
            self.assertEqual(self.rows(), self.before)

    def test_retry_restore_and_isolation(self):
        b = self.body()
        receipt = self.send(b).json()
        rows = self.rows()
        self.assertIn(self.before[1],rows)
        self.assertNotIn(self.before[0],rows)
        self.assertEqual(len(rows),2)
        retry = self.send(b).json()
        self.assertTrue(retry['replayed'])
        self.assertEqual(receipt['revision'],retry['revision'])
        self.assertEqual(self.rows(),rows)
        self.assertEqual(self.send({**b,'groups':{'1':[feature()]}}).status_code,409)
        restore = lambda: self.client.post(URL+'restore',json={'revision':receipt['revision']},headers=self.headers)
        self.assertEqual(restore().status_code,200)
        self.assertEqual(self.rows(),self.before)
        self.assertEqual(restore().status_code,409)
        self.assertEqual(self.send(b).status_code,409)
        self.assertEqual(self.send(self.body()).status_code,200)

    def test_rollback_after_first_group(self):
        b = self.body()
        b['groups']['2'] = [feature(2)]
        b['count'] = 2
        with sqlite3.connect(self.path) as c:
            c.execute("""CREATE TRIGGER fail_second BEFORE INSERT ON imported_map_layer
                         WHEN NEW.lesnichestvo='Б' BEGIN SELECT RAISE(ABORT,'test'); END""")
        self.assertEqual(self.send(b).status_code,500)
        self.assertEqual(self.rows(),self.before)
        with sqlite3.connect(self.path) as c:
            c.execute('DROP TRIGGER fail_second')
        self.assertEqual(self.send(b).status_code,200)

    def race(self, bodies):
        barrier = Barrier(2)
        def writer(b):
            barrier.wait(timeout=10)
            return self.send(b).status_code
        with ThreadPoolExecutor(2) as pool:
            return sorted(pool.map(writer,bodies))

    def test_concurrent(self):
        self.assertEqual(self.race([self.body(),self.body(3)]),[200,409])
        self.assertEqual(len(self.rows()),2)
        self.assertIn(self.before[1],self.rows())

    def test_concurrent_same_operation(self):
        self.assertEqual(self.race([self.body()]*2),[200,200])
        self.assertEqual(len(self.rows()),2)
