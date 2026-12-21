"""Перепаковка проверенного обновления настроек для предыдущего выпуска заявлений."""
from pathlib import Path
import hashlib, shutil, re, subprocess, tempfile

def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def require(ok):
    if not ok:
        raise ValueError("Ошибка проверки комплекта заявлений")

old=Path('old/site')
new=Path('new/site')
out=Path('simple')
out.mkdir()
module='backend/app/requests_xlsx.py'
index='frontend/dist/index.html'
def inventory(folder):
    return {f.relative_to(folder).as_posix():sha(f) for f in folder.rglob('*') if f.is_file()}

for n,folder in [('old',old),('new',new)]:
    for line in (folder.parent/'SHA256.txt').read_text(encoding='utf8').splitlines():
        h,name=line.split('  ',1)
        if name.startswith('site/'):
            require(sha(folder.parent/name)==h)
require((new/module).read_bytes()==Path(module).read_bytes() or
        (new/module).read_bytes()==subprocess.check_output(['git','show','HEAD:'+module]))
with tempfile.TemporaryDirectory() as tmp:
    site=Path(tmp)/'Lesovod'
    shutil.copytree(old,site)
    before=inventory(site)
    html=(new/index).read_text(encoding='utf8')
    assets=re.findall(r'/assets/(index-[A-Za-z0-9_-]+\.(?:js|css))',html)
    require(sorted(Path(n).suffix for n in assets)==['.css','.js'])
    for name in [module,index]+['frontend/dist/assets/'+n for n in assets]:
        source=(new/name) if (new/name).is_file() else (old/name)
        dst=out/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,dst)
    shutil.copytree(out,site,dirs_exist_ok=True)
    after=inventory(site)
    require(all(after[n]==h for n,h in inventory(new).items()))
    require(all(after[n]==h for n,h in before.items() if n not in [module,index]))
    compile((site/module).read_bytes(),module,'exec')
    print('::notice::Проверено копирование поверх предыдущего выпуска. Все файлы совпадают с полной сборкой.')
shutil.copyfile('deploy/web85/simple.txt',out/'README_OBNOVLENIE.txt')
(out/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(inventory(out).items())),encoding='utf8')
