"""Вход для автономного комплекта Windows. Самопроверка без рабочих путей."""
import sys
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
import tkinter as tk
from unittest.mock import patch

import local_check as check
import backup_verify as backup


def test():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        storage = root/'лес'
        storage.mkdir()
        db = root/'demo.db'
        photo = storage/'фото.jpg'
        photo.write_bytes(b'test')
        doc = storage/'test.docx'
        doc.write_bytes(b'demo')
        with closing(sqlite3.connect(db)) as c:
            c.execute('CREATE TABLE documents(id INTEGER PRIMARY KEY,file_path TEXT,status TEXT)')
            c.execute('CREATE TABLE raw_reports(id INTEGER PRIMARY KEY,photo_path TEXT)')
            c.execute("INSERT INTO documents VALUES(1,?,'готов')",(str(doc),))
            c.execute("INSERT INTO raw_reports VALUES(1,?)",(str(photo),))
            c.commit()
        before = backup.digest(db)
        import tkinter.filedialog as fd
        import tkinter.messagebox as msg
        with patch.object(msg,'askyesnocancel',return_value=False), patch.object(fd,'askopenfilename',return_value=str(db)), patch.object(fd,'askdirectory',return_value=str(storage)), patch.object(msg,'showinfo') as ok, patch.object(msg,'showwarning') as warn, patch.object(msg,'showerror') as err:
            check.main()
            ok.assert_called_once()
            warn.assert_not_called()
            err.assert_not_called()
        assert before == backup.digest(db)
        out = root/'trial'
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            backup.create(db,storage,out)
        assert check.verify(out)==2
        photo.unlink()
        assert check.inspect(db,storage)['отсутствуют']==1
        (out/'storage'/'фото.jpg').write_bytes(b'bad')
        try:
            check.verify(out)
        except ValueError:
            return
        raise RuntimeError('Повреждение не обнаружено')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        test()
    else:
        check.main()
