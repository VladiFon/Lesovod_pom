import json,sqlite3,tempfile
from pathlib import Path
from backup_verify import main
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'x.db';storage=p/'storage';storage.mkdir()
 with sqlite3.connect(db) as c:c.execute('create table x(v)');c.execute('insert into x values(1)')
 (storage/'doc.txt').write_text('test',encoding='utf8')
 import sys;sys.argv=['x','--db',str(db),'--storage',str(storage),'--destination',str(p/'out'),'--manifest','manifest.json']
 main();assert (p/'out/VERIFIED').exists();assert json.loads((p/'out/manifest.json').read_text())['files'][0]['sha256']
 print('backup verifier OK')
