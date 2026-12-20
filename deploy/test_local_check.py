import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import backup_verify as b
import local_check as check


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b.configure_output()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/'Стенд 8'
        self.storage = self.root/'storage'
        self.photo = self.storage/'год'/'месяц'/'лес.jpg'
        self.photo.parent.mkdir(parents=True)
        self.photo.write_bytes(b'photo')
        self.doc = self.storage/'лес.docx'
        self.doc.write_bytes(b'document')
        self.db = self.root/'test.db'
        with closing(sqlite3.connect(self.db)) as c:
            c.execute('CREATE TABLE documents(id INTEGER PRIMARY KEY, file_path TEXT,status TEXT)')
            c.execute("INSERT INTO documents VALUES(1,?,'готов')",(str(self.doc),))
            c.execute('CREATE TABLE raw_reports(id INTEGER PRIMARY KEY,photo_path TEXT)')
            c.execute('INSERT INTO raw_reports VALUES(1,?)',(str(self.photo),))
            c.commit()

    def test_redirected_log(self):
        import io
        from contextlib import redirect_stdout
        raw = io.BytesIO()
        with io.TextIOWrapper(raw,encoding="cp1252") as log, redirect_stdout(log):
            b.configure_output()
            b.create(self.db,self.storage,self.root/"copy")
            log.flush()
            self.assertIn(b"COPY_OK",raw.getvalue())

    def test_legacy(self):
        outside = self.root/'legacy.jpg'
        outside.write_bytes(b'outside')
        empty = self.storage/'empty.jpg'
        empty.touch()
        paths = [outside,'год/лес.jpg',self.storage/'lost.jpg',empty,r'\\host\share\photo.jpg']
        with closing(sqlite3.connect(self.db)) as c:
            c.executemany('INSERT INTO raw_reports(photo_path) VALUES(?)',[(str(x),) for x in paths])
            c.commit()
        before = b.digest(self.db),self.db.stat().st_mtime_ns
        self.assertEqual(check.inspect(self.db,self.storage),
                         dict(документы=1,фото=6,относительные=1,внешние=2,отсутствуют=1,недоступны=1))
        self.assertEqual(before,(b.digest(self.db),self.db.stat().st_mtime_ns))
        with self.assertRaises(ValueError):
            b.create(self.db,self.storage,self.root/'bad')

    def test_refuse_active(self):
        with self.assertRaises(OSError):
            check.inspect(self.root/'missing', self.storage)
        Path(str(self.db)+'-wal').touch()
        with self.assertRaises(ValueError):
            check.inspect(self.db,self.storage)

    def test_detach(self):
        snap = self.root/'copy'
        dest = self.root/'other'
        b.create(self.db,self.storage,snap)
        self.storage.rename(self.root/'disconnected')
        self.db.rename(self.root/'offline.db')
        self.assertEqual(check.verify(snap),2)
        b.restore(snap,dest)
        self.assertEqual(check.inspect(dest/'lesovod.db',dest/'storage')['фото'],1)
        with closing(sqlite3.connect((dest/'lesovod.db').as_uri()+'?mode=ro',uri=True)) as c:
            for table,col,data in [('documents','file_path',b'document'),('raw_reports','photo_path',b'photo')]:
                path = Path(c.execute(f'SELECT {col} FROM {table}').fetchone()[0])
                self.assertTrue(path.is_relative_to(dest))
                self.assertEqual(path.read_bytes(),data)
        (snap/'storage'/'лес.docx').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            check.verify(snap)
