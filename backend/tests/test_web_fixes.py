"""Из backend запустить python -m unittest discover -s tests -p test_web_fixes.py."""
import json
import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import database, kniga_lvlr as book
from app.main import app
import webext


class WebFixes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = str(Path(tmp.name) / "test.db")
        change = patch.object(database, "DB_PATH", db)
        change.start()
        self.addCleanup(change.stop)
        database.init_db()
        self.c = c = sqlite3.connect(db)
        self.addCleanup(c.close)
        c.execute("INSERT INTO delyanka(id,nazvanie,nomer_lesorubochnogo_bileta) VALUES(79,'Тест','001')")
        c.execute("""INSERT INTO delyanka_item(delyanka_id,kvartal,vydel,lesoseka_nomer,
                     vid_rubki_kod,ploshad,lesnichestvo) VALUES(79,79,'1','1','СПЛ',3.4,'Учебное')""")
        c.commit()

    def test_patch(self):
        c = self.c
        c.execute("ALTER TABLE delyanka DROP COLUMN hoz_sekciya")
        database.init_db()
        database.init_db()
        password = secrets.token_hex()
        webext.create_user(c, "synthetic", password, "Тест", "admin")
        c.commit()
        # Без запуска фоновых интеграций и жизненного цикла сервера.
        api = TestClient(app)
        self.addCleanup(api.close)
        path = "/api/delyanki/79"
        self.assertEqual(api.patch(path, json={"hoz_sekciya": "бюджет"}).status_code, 401)
        login = api.post("/api/auth/login", json={"login": "synthetic", "password": password})
        api.headers["Authorization"] = "Bearer " + login.json()["token"]
        for value in ("бюджет", "хозрасчёт", None, "бюджет"):
            self.assertEqual(api.patch(path, json={"hoz_sekciya": value}).status_code, 200)
            self.assertEqual(api.get(path).json()["delyanka"]["hoz_sekciya"], value)
            self.assertEqual(api.get("/api/delyanki/").json()[0]["hoz_sekciya"], value)
        self.assertEqual(api.patch(path, json={"hoz_sekciya": "??????"}).status_code, 422)
        self.assertEqual(c.execute("SELECT hoz_sekciya,nazvanie FROM delyanka").fetchone(), ("бюджет", "Тест"))

    def test_all_columns(self):
        self.assertEqual(set(book.NAZVANIYA), set(range(1, 30)))
        g = {k: str(k) for k in book.GRAFY}
        g[3] = "вырубка"
        z = book.sozdat(self.c, grafy=g)
        self.assertEqual(z["grafy"], g)
        self.assertEqual(book.ne_na_bumage(z), book.GRAFY)
        self.assertEqual(book.ne_na_bumage(book.otmetit_na_bumage(self.c, z["id"])), [])
        current = {k: "новое" for k in book.AVTO_GRAFY}
        self.assertIn(("proverit",3), [(kind,x["grafa"]) for kind,x in book._compare(z,current,{})])
        current[3] = "гарь"
        changes = list(book._compare(z, current, {}))
        self.assertEqual({x["grafa"] for kind, x in changes if kind == "rashozhdeniya"}, book.AVTO_GRAFY)

    def test_snapshot(self):
        c = self.c
        z = book.sozdat(c, delyanka_id=79)
        self.assertEqual(z["grafy"], {2:"кв.79 в.1 л.1", 3:"вырубка", 5:"№001", 6:"3,4"})
        book.obnovit(c, z["id"], {6:"3.40", 3:" Вырубка "})
        self.assertFalse(book.chto_vpisat(c)["rashozhdeniya"])
        c.execute("UPDATE delyanka_item SET ploshad=5,lesoseka_nomer='2'")
        c.execute("UPDATE delyanka SET nomer_lesorubochnogo_bileta='002'")
        saved = c.execute("SELECT * FROM kniga_lvlr").fetchall()
        for _ in range(2):
            changes = book.chto_vpisat(c)["rashozhdeniya"]
            self.assertEqual([(x["id"],x["grafa"]) for x in changes], [(z["id"],k) for k in (2,5,6)])
        self.assertEqual(c.execute("SELECT * FROM kniga_lvlr").fetchall(), saved)

    def test_old_rows(self):
        c = self.c
        for i, raw in enumerate(['{"3":"???????","6":0,"29":null}', '{', '{"x":1}', '{"2":[]}']):
            c.execute("INSERT INTO kniga_lvlr(nomer,grafy_json) VALUES(?,?)", (847+i,raw))
        rows = book.zapisi(c)
        self.assertEqual(rows[0]["grafy"][6], "0")
        self.assertEqual(len(book.chto_vpisat(c)["proverit"]), 5)
        with self.assertRaises(ValueError):
            book.obnovit(c, rows[1]["id"], {2:"новое"})
        self.assertEqual(c.execute("SELECT grafy_json FROM kniga_lvlr WHERE nomer=848").fetchone()[0], "{")

    def test_taxation(self):
        c = self.c
        original = book.legacy_db.get_active_taxation_version(c)
        for i, name in enumerate(["Учебное", "Учебное 2"], 1):
            c.execute("INSERT INTO lesnichestvo(id,name,version_id) VALUES(?,?,?)", (i,name,original))
            c.execute("INSERT INTO kvartal(id,lesnichestvo_id,nomer) VALUES(?,?,79)", (i,i))
            c.execute("INSERT INTO vydel(kvartal_id,nomer,tlu) VALUES(?,'1',?)", (i,"А"+str(i)))
        self.assertFalse(book._vydel(c, "", 79, "1"))
        self.assertFalse(book._vydel(c, "Учеб", 79, "1"))
        self.assertFalse(book._vydel(c, "Учебное", "79.5", "1"))
        z = book.sozdat(c, delyanka_id=79)
        self.assertEqual(z["grafy"][8],"А1")
        c.execute("UPDATE taxation_version SET is_active=0")
        c.execute("INSERT INTO taxation_version(nazvanie,is_active) VALUES('Новая',1)")
        self.assertEqual(book.avto(c, z)[8], "А1")
        self.assertNotIn(8, book.avto(c, {"delyanka_id":79}))

    def test_formats(self):
        for k, a, b in [(2,"квартал 79 выдел 1 лесосека 1","кв.79 в.1 л.1"),
                        (5,"№ 001 / 2026","001/2026"), (9,"0.0 / 0,50","0/0.5"),
                        (22,"3.40 С, акт № 01, 2026-03-20","3,4 С, акт №01, 20.03.26")]:
            self.assertEqual(book._normal(k,a),book._normal(k,b))
        self.assertNotEqual(book._normal(5,"№001 / 2026"),book._normal(5,"№1 / 2026"))
        self.assertIsNone(book._god("31.02.2026"))
        self.assertIsNone(book._num("неизвестно 5"))
        self.assertEqual(book._num("0,0"),0)

    def test_land_and_documents(self):
        c = self.c
        c.execute("""INSERT INTO lesokultury_uchastok(id,kvartal,vydel,kategoriya_ploshadi,
                     ploshad,tlu) VALUES(7,79,'1','погибшие лесные культуры',1.2,'А2')""")
        for name in book.VIDY_ZEMEL:
            c.execute("UPDATE lesokultury_uchastok SET kategoriya_ploshadi=?", (name.upper(),))
            self.assertEqual(book.avto_iz_uchastka(c,7)[3],name)
        c.execute("UPDATE lesokultury_uchastok SET kategoriya_ploshadi='погибшие неизвестные'")
        self.assertNotIn(3,book.avto_iz_uchastka(c,7))
        self.assertFalse(book.avto_iz_spisaniya(c,7))
        c.execute("""INSERT INTO lesokultury_meropriyatiya(uchastok_id,tip,data,dannye_json)
                     VALUES(7,'Списание','2026-03-05',?)""", (json.dumps({"akt_nomer":"003"}),))
        self.assertEqual(book.avto_iz_spisaniya(c,7)[3],"погибшие лесные культуры")
        self.assertIn("акт №003 от 05.03.26",book.avto_iz_uchastka(c,7)[22])
        self.assertTrue(any(x["tip"]=="spisanie" for x in book.chto_vpisat(c)["novye"]))

    def test_unknown_source_and_harvest(self):
        c = self.c
        for code in book.SPLOSHNYE_KODY:
            c.execute("UPDATE delyanka_item SET vid_rubki_kod=?", (code,))
            self.assertEqual(book.avto_iz_delyanki(c,79)[3],"вырубка")
        for code in ("ПСТ","неизвестно",None):
            c.execute("UPDATE delyanka_item SET vid_rubki_kod=?", (code,))
            self.assertNotIn(3,book.avto_iz_delyanki(c,79))
        c.execute("UPDATE delyanka SET status='удалена'")
        self.assertFalse(book.chto_vpisat(c)["novye"])
        self.assertFalse(book._sovpadaet("Лесное восток","Лесное запад"))
        self.assertEqual(book.god_dokumenta_delyanki({}, {"act_date":"2026-09-01"}),2026)

    def test_old_schema_and_102_rows(self):
        c = self.c
        c.execute("ALTER TABLE kniga_lvlr DROP COLUMN taxation_version_id")
        c.executemany("INSERT INTO kniga_lvlr(nomer,delyanka_id,grafy_json) VALUES(?,79,?)",
                      [(i,json.dumps({3:"вырубка",6:"3.40",5:"№001",2:"кв.79 в.1 л.1"})) for i in range(847,949)])
        before = c.execute("SELECT nomer,grafy_json FROM kniga_lvlr").fetchall()
        self.assertEqual(book.chto_vpisat(c)["rashozhdeniya"],[])
        c.execute("UPDATE delyanka_item SET ploshad=4.7")
        changes = book.chto_vpisat(c)["rashozhdeniya"]
        self.assertEqual([x["nomer"] for x in changes],list(range(847,949)))
        self.assertEqual(c.execute("SELECT nomer,grafy_json FROM kniga_lvlr").fetchall(),before)
        self.assertEqual(c.execute("SELECT COUNT(taxation_version_id) FROM kniga_lvlr").fetchone()[0],0)

    def test_empty_and_stale(self):
        z = book.sozdat(self.c, delyanka_id=79)
        book.obnovit(self.c,z["id"],{6:"  ",29:"ручная запись"})
        result = book.chto_vpisat(self.c)
        self.assertEqual([row["grafa"] for row in result["dopisat"]],[6])
        self.assertFalse(result["rashozhdeniya"])
        self.c.execute("UPDATE kniga_lvlr SET taxation_version_id=9999")
        self.assertEqual(book.chto_vpisat(self.c)["proverit"][0]["grafa"],8)
        self.c.execute("UPDATE kniga_lvlr SET vid='zamazana'")
        self.assertFalse(book.chto_vpisat(self.c)["proverit"])
