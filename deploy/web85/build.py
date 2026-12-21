from pathlib import Path
import shutil, subprocess, sys, tempfile, json, sqlite3, os
import update as u
from update import digest,need
V='b429f0631d29c173574f422662670ba88fa76d60'
B='5f92d65440a9c8803a2d32f8029b3cd28284d2d2'
P=Path(os.getenv('OUT_DIR','package')).resolve()
P.mkdir()
src=Path(__file__).parent
u.P=P
def git(*args):
    return subprocess.check_output(['git',*args])
def put(f,n):
    dst=P/n
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(f,dst)
for f in ['update.py','README_OBNOVLENIE.txt']:
    put(src/f,f)
old={}
for n in git('ls-tree','-r','--name-only',B,'backend','frontend/public').decode().splitlines():
    if n.startswith(('backend/app/','backend/legacy/','frontend/public/vendor/')) and not n.endswith('.json') or n in ('backend/requirements.txt','frontend/public/abris_tool.html','frontend/public/guide/index.html'):
        old[n.replace('frontend/public','frontend/dist')]=u.hashlib.sha256(git('show',B+':'+n)).hexdigest()
old.update({'frontend/dist/index.html':'8f2c77170977fbbe068d3fc77cafadbc19af553ff5697048af89f2968ec418ee',
'frontend/dist/assets/index-vTD1ODq0.css':'ff150e143205256cfc0ff77b69b595871d10b7740b07709c2e3c93cc6c0f20c2',
'frontend/dist/assets/index-YzbfOiuF.js':'7d63993de304816b683c578084863cb771298eccce7f951d3c3ddafc7fc004ee'})
(P/'baseline.json').write_text(json.dumps(old,indent=1))
for n in git('ls-tree','-r','--name-only',V,'backend/app','backend/legacy','backend/requirements.txt').decode().splitlines():
    if n.endswith(('.py','.pdf','.docx','.xlsx','requirements.txt')):
        dst=P/'site'/n
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(git('show',V+':'+n))
dist=Path(os.getenv('DIST_DIR','frontend/dist'))
for f in [dist/'index.html',dist/'guide/index.html',dist/'abris_tool.html',*dist.glob('assets/*.js'),*dist.glob('assets/*.css'),*dist.glob('vendor/abris/*.js')]:
    put(f,'site/frontend/dist/'+f.relative_to(dist).as_posix())
need(len(list((P/'site/frontend/dist/assets').glob('*')))==2,'assets')
(P/'VERSION.txt').write_bytes((B+' -> '+V+'\n').encode()+git('diff','--name-status',B,V,'--','backend','frontend'))
for wheel in Path(os.getenv('WHEEL_DIR','wheels')).glob('*.whl'):
    put(wheel,'wheels/'+wheel.name)
for dep in ('reportlab','pypdf','pillow','charset_normalizer'):
    need(list((P/'wheels').glob(dep+'-*.whl')),dep)
for mode in ['check','install','return']:
    (P/(mode.upper()+'.bat')).write_bytes((r'''@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "ROOT="
set /p "ROOT=Server folder (full path): "
set "ROOT=%ROOT:"=%"
if not defined ROOT goto end
py -3.12 -I -B -X utf8 "%~dp0update.py" MODE "%ROOT%\."
if errorlevel 1 echo STOP
:end
pause
''').replace('MODE',mode).replace('\n','\r\n').encode())
(P/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(u.tree(P).items()) if h),encoding='utf8')
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'test';root.mkdir()
    db=Path('test.db')
    c=sqlite3.connect(root/db)
    c.execute('create table delyanka(id integer)')
    c.close()
    dest=root.with_name('before')
    (root/'photo').write_bytes(b'test')
    original=u.backup(root,dest,db)
    u.apply(root)
    need((root/'photo').read_bytes()==b'test','photo')
    (dest/'photo').write_bytes(b'bad')
    try:u.revert(root,dest,original)
    except RuntimeError:pass
    else:raise AssertionError()
    (dest/'photo').write_bytes(b'test')
    u.revert(root,dest,original)
    print('OK',len(old))
