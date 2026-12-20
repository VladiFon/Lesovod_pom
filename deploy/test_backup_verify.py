import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import backup_verify as b


class Backup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / 'site x'
        self.storage = self.root/'storage'
        self.storage.mkdir(parents=True)
        self.doc = self.storage/'акт.docx'
        self.doc.write_bytes(b'document')
        (self.storage/'photo.jpg').write_bytes(b'image')
        self.db = self.root/'test.db'
        self.copy = self.root/'snapshot'
        self.out = self.root/'trial'
        self.sql('CREATE TABLE documents(id INTEGER PRIMARY KEY,file_path TEXT,status TEXT)')
        self.sql('INSERT INTO documents VALUES(1,?,?)', (str(self.doc),'готов'))
        self.deploy = self.root/'deploy'
        self.deploy.mkdir()
        self.env = self.deploy/'.env'
        self.env.write_text(f'LESOVOD_APP_DIR={self.root}\nLESOVOD_DB_PATH={self.db}\n'
                            f'LESOVOD_STORAGE_DIR={self.storage}\n', encoding='utf8')
        (self.root/'secrets.json').write_text('{}')
        self.private = self.root/'backups-secrets'
        self.private.mkdir()

    def sql(self, query, args=(), db=None):
        with closing(sqlite3.connect(db or self.db)) as c:
            result = c.execute(query,args).fetchall()
            c.commit()
            return result

    def cli(self, expected, *args):
        log = io.StringIO()
        with patch.object(sys,'argv',['backup_verify.py',*map(str,args)]), redirect_stdout(log), redirect_stderr(log):
            rc = b.main()
        msg = log.getvalue()
        self.assertEqual(rc, int(expected=='ERROR'), msg)
        self.assertIn(expected,msg)
        self.assertNotIn('VERIFIED',msg)
        if expected != 'RESTORE_OK':
            self.assertNotIn('RESTORE_OK',msg)
        if rc:
            self.assertNotIn('_OK',msg)

    def snapshot(self, expected='COPY_OK'):
        self.cli(expected,'--db',self.db,'--storage',self.storage,'--destination',self.copy,'--manifest','manifest.json')

    def test_move(self):
        self.snapshot()
        self.snapshot('ERROR')
        self.cli('CHECK_OK','--verify',self.copy)
        self.cli('RESTORE_OK','--restore',self.copy,'--destination',self.out)
        self.cli('ERROR','--restore',self.copy,'--destination',self.out)
        query = 'SELECT file_path FROM documents'
        self.assertEqual(self.sql(query),[(str(self.doc),)])
        self.assertEqual(self.sql(query,db=self.out/'lesovod.db'),[(str(self.out/'storage'/self.doc.name),)])
        self.assertEqual((self.out/'storage/photo.jpg').read_bytes(),b'image')

    def test_photos(self):
        tables = ('raw_reports','completed_works','geo_notes','breakdown_reports')
        for table in tables:
            self.sql(f'CREATE TABLE {table}(id INTEGER PRIMARY KEY,photo_path TEXT)')
            self.sql(f'INSERT INTO {table} VALUES(1,?)',(str(self.storage/'photo.jpg'),))
            self.sql(f'INSERT INTO {table} VALUES(2,NULL)')
        self.snapshot()
        self.cli('RESTORE_OK','--restore',self.copy,'--destination',self.out)
        for table in tables:
            query = f'SELECT photo_path FROM {table} WHERE id=1'
            self.assertEqual(self.sql(query,db=self.out/'lesovod.db'),[(str(self.out/'storage/photo.jpg'),)])
            self.assertEqual(self.sql(query),[(str(self.storage/'photo.jpg'),)])

    def test_uncovered_photo(self):
        self.sql('CREATE TABLE raw_reports(id INTEGER PRIMARY KEY,photo_path TEXT)')
        self.sql('INSERT INTO raw_reports VALUES(1,?)',(str(self.env),))
        self.snapshot('ERROR')
        self.sql('UPDATE raw_reports SET photo_path=?',(str(self.storage/'missing.jpg'),))
        self.snapshot('ERROR')
        self.assertFalse(self.copy.exists())

    def test_damage(self):
        self.snapshot()
        for item in ('lesovod.db','storage/photo.jpg','manifest.json'):
            p = self.copy/item
            data = p.read_bytes()
            p.write_bytes(b'bad')
            self.cli('ERROR','--restore',self.copy,'--destination',self.out)
            self.assertFalse(self.out.exists())
            p.unlink()
            self.cli('ERROR','--verify',self.copy)
            p.write_bytes(data)
        (self.copy/'storage/extra').touch()
        self.cli('ERROR','--verify',self.copy)

    def test_invalid_documents(self):
        for path in ('relative', self.env, self.storage/'missing'):
            self.sql('UPDATE documents SET file_path=?',(str(path),))
            self.snapshot('ERROR')
            self.assertFalse(self.copy.exists())

    def test_foreign_key(self):
        self.sql('CREATE TABLE child(parent INTEGER REFERENCES documents(id))')
        self.sql('INSERT INTO child VALUES(9)')
        self.snapshot('ERROR')

    def test_settings(self):
        args = ('--env-file',self.env,'--backup-root',self.root/'backups','--config-root',self.private)
        self.cli('COPY_OK',*args)
        folder, = (self.root/'backups').iterdir()
        private = self.private/folder.name
        self.cli('ERROR','--verify',folder)
        self.cli('RESTORE_OK','--restore',folder,'--config',private,'--destination',self.out)
        self.assertFalse((self.out/'.env').exists())
        (private/'secrets.json').unlink()
        self.cli('ERROR','--verify',folder,'--config',private)

    @unittest.skipUnless(os.name=='nt','Требуется Windows')
    def test_bat(self):
        for name in ('backup_lesovod.bat','backup_verify.py'):
            shutil.copy(Path(__file__).with_name(name),self.deploy)
        for expected in (0,1):
            result = subprocess.run(['cmd.exe','/d','/c','backup_lesovod.bat'],cwd=self.deploy,
                                    env=dict(os.environ,LESOVOD_BACKUP_PYTHON=sys.executable),capture_output=True)
            self.assertEqual(result.returncode,expected,result.stderr)
            self.assertEqual(b'COPY_OK' in result.stdout,not expected)
            self.assertEqual(len(list((self.root/'backups').iterdir())),1)
            self.db.unlink(missing_ok=True)
