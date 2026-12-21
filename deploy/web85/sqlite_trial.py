"""Пробное применение схемы. Работает только с временным файлом."""
import sqlite3, sys
from pathlib import Path
vendor=Path(__file__).resolve().parent/'libs'
sys.path.insert(0,str(vendor))
import docx, lxml.etree, typing_extensions, reportlab, pypdf, PIL.Image, openpyxl, xlrd
for module in (docx,lxml.etree,typing_extensions,reportlab,pypdf,PIL.Image,openpyxl,xlrd):
    if not Path(module.__file__).resolve().is_relative_to(vendor):
        raise RuntimeError('Библиотека вне пакета')
if sys.argv[1:]==['imports']:
    sys.exit(0)
work=Path.cwd()
db=work/'trial.db'
def guard(event,args):
    if event.startswith('socket.') or (event=='sqlite3.connect' and str(args[0]) not in (str(db),':memory:')):
        raise PermissionError()
sys.addaudithook(guard)
sys.path.insert(0,str(work/'backend'))
from app import database
if Path(database.DB_PATH)!=db or not db.is_file():
    raise RuntimeError()

def state():
    c=sqlite3.connect(str(db))
    try:
        if c.execute('pragma integrity_check').fetchall()!=[('ok',)]:
            raise RuntimeError()
        schema=dict(c.execute("select name,sql from sqlite_master where type='table'"))
        data={}
        for t in ('delyanka','delyanka_hvorost','kniga_lvlr'):
            if t in schema:
                data[t]=c.execute('select count(*) from '+t).fetchone()
        if 'kniga_lvlr' in schema:
            data['book']=c.execute('select nomer,grafy_json from kniga_lvlr order by nomer,rowid').fetchall()
        return schema,data
    finally:
        c.close()

before=state()
database.init_db()
after=state()
database.init_db()
if state()!=after or any(after[1].get(k)!=v for k,v in before[1].items()):
    raise RuntimeError()
for table,column in [('delyanka','hoz_sekciya'),('kniga_lvlr','taxation_version_id')]:
    if column not in after[0][table]:
        raise RuntimeError()
