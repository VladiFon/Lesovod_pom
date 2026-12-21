from pathlib import Path
import shutil, subprocess, sys, tempfile, json, sqlite3, os
import patch as u
from patch import digest,need
import traceback
def diagnostic(kind, exc, tb):
    print('::error::'+str(exc).replace('\n',' ')[:400]+' '+str(traceback.extract_tb(tb)[-1]))
sys.excepthook=diagnostic
V=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
B='64fab7cf9e2dc82820ea431c0cef412081ba140a'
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
put(src/'patch.py','update.py')
put(src/'sqlite_trial.py','sqlite_trial.py')
put(src/'FIX2.txt','README_OBNOVLENIE.txt')
shutil.copytree('offline_libs',P/'libs')
old={}
for n in git('ls-tree','-r','--name-only',B,'backend/app','backend/legacy','backend/requirements.txt','frontend/public/vendor','frontend/public/abris_tool.html','frontend/public/guide/index.html').decode().splitlines():
    if n.endswith('.json'):continue
    b=git('show',B+':'+n)
    variants=[b]
    if n.endswith(('.py','.html','.js','.txt')):
        variants=[b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')]
        if n.endswith(('config.py','key_test.py','secrets_store.py')):variants.append(b)
    old[n.replace('frontend/public','frontend/dist')]=[u.hashlib.sha256(x).hexdigest() for x in variants]
old['frontend/dist/index.html']=['c8a4f3cf695c971e28042c9758b70b828b279aee7b3fc7fb5c3bb151c98fe2b7']
(P/'baseline.json').write_text(json.dumps(old,indent=1))
names=git('diff','--name-only',B,V,'--','backend/app','backend/legacy').decode().splitlines()
need(set(names)=={'backend/app/database.py','backend/app/kniga_lvlr.py','backend/app/routers/kniga_lvlr.py',
    'backend/app/routers/delyanki.py','backend/legacy/delyanka.py','backend/app/main.py',
    'backend/app/requests_xlsx.py','backend/app/shablony/otsrochki.xlsx'},'backend')
for n in names:
    dst=P/'site'/n
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(git('show',V+':'+n))
dist=Path(os.getenv('DIST_DIR','frontend/dist'))
css,=list(dist.glob('assets/*.css'))
js,=list(dist.glob('assets/*.js'))
for f in (js,css,dist/'index.html'):
    need(f.name in (dist/'index.html').read_text(encoding='utf8') or f.name=='index.html','JS')
    put(f,'site/frontend/dist/'+f.relative_to(dist).as_posix())
(P/'VERSION.txt').write_text(B+' -> '+V+'\n'+'\n'.join(n for n,h in u.tree(P/'site').items() if h))
for mode in ['check','install','return']:
    (P/(mode.upper()+'.bat')).write_bytes((r'''@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "ROOT="
set /p "ROOT=Server folder (full path): "
set "ROOT=%ROOT:"=%"
if not defined ROOT goto end
py -3.12 -I -S -B -X utf8 "%~dp0update.py" MODE "%ROOT%\."
set "rc=%errorlevel%"
if not "%rc%"=="0" echo STOP
:end
pause
exit /b %rc%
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
    for f in (P/'site').rglob('*'):
        if f.is_dir(): (root/f.relative_to(P/'site')).mkdir(exist_ok=True,parents=True)
    u.apply(root)
    need((root/'photo').read_bytes()==b'test','photo')
    (dest/'photo').write_bytes(b'bad')
    try:u.revert(root,dest,original)
    except RuntimeError:pass
    else:raise AssertionError()
    (dest/'photo').write_bytes(b'test')
    u.revert(root,dest,original)
    print('OK',len(old))
# Проверка BAT в отдельной копии с искусственным набором ресурсов.
if sys.platform=='win32':
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        root=tmp/'Lesovod'
        trial=tmp/'trial'
        shutil.copytree(P,trial)
        for n,hashes in old.items():
            f=root/n
            f.parent.mkdir(parents=True,exist_ok=True)
            if n=='frontend/dist/index.html':
                f.write_bytes(b'test')
                continue
            b=git('show',B+':'+n.replace('frontend/dist','frontend/public'))
            if u.hashlib.sha256(b).hexdigest() not in hashes:
                b=b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            f.write_bytes(b)
        (root/'frontend/dist/assets').mkdir()
        (root/'deploy').mkdir()
        (root/'deploy/.env').write_text(''.join('LESOVOD_'+k+'='+str(root)+'\n' for k in ['APP_DIR','RESOURCE_DIR','STORAGE_DIR'])+'LESOVOD_DB_PATH='+str(root/'test.db'))
        c=sqlite3.connect(root/'test.db')
        c.execute('create table delyanka(id integer primary key, nazvanie text)')
        c.close()
        subprocess.run([sys.executable,'-m','venv','--without-pip',root/'backend/venv'],check=True)
        old['frontend/dist/index.html']=[digest(root/'frontend/dist/index.html')]
        (trial/'baseline.json').write_text(json.dumps(old))
        script=trial/'update.py'
        script.write_text(script.read_text(encoding='utf8').replace('58e4d4a1d9321f48456d28f12eafa21b285f34697f943e90079014b3ec33cc6f',u.hashlib.sha256(b'').hexdigest()),encoding='utf8')
        (trial/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(u.tree(trial).items()) if h and n!='SHA256.txt'),encoding='utf8')
        previous=Path('prior/site')
        previous_index=previous/'frontend/dist/index.html'
        need(digest(previous_index)=='4cdbead78d4e3f42db327a6d4e43a7a850d89cf8d398e178e8f4c62a7bdf4c6b','previous index')
        for f in (previous/'backend').rglob('*.py'):
            need(digest(f)==digest(P/'site'/f.relative_to(previous)),'previous backend')
        shutil.copytree(previous,root,dirs_exist_ok=True)
        js_old=root/'frontend/dist/assets/index-BoY2Bygo.js'
        check_sum=u.hashlib.sha256(('frontend/dist/assets/index-BoY2Bygo.js '+digest(js_old)).encode()).hexdigest()
        script.write_text(script.read_text(encoding='utf8').replace('bf70bf1372de393be7474f33d0360775089843656c8fada804da1afe09da5bf2',check_sum),encoding='utf8')
        (trial/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in sorted(u.tree(trial).items()) if h and n!='SHA256.txt'),encoding='utf8')
        marker=root/'backend/app/bots/__init__.py'
        marker.write_bytes(b'x')
        import importlib.util
        spec=importlib.util.spec_from_file_location('trial_module',script)
        check=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        def rejected():
            try:check.preflight(root,old)
            except RuntimeError:return
            raise AssertionError('unexpected acceptance')
        rejected()
        marker.write_bytes(b'')
        extra=root/'backend/legacy/__init__.py'
        extra.touch()
        rejected()
        extra.rename(tmp/'outside.py')
        check.preflight(root,old)
        previous=tmp/'Lesovod.beforeFix2'
        previous.mkdir()
        (previous/'sentinel').write_bytes(b'previous')
        external=tmp/'Lesovod_backup'
        external.mkdir()
        (external/'sentinel').write_bytes(b'external')
        data=root/'storage'
        data.mkdir()
        (data/'photo.jpg').write_bytes(os.urandom(2048))
        (data/'document.docx').write_bytes(os.urandom(4096))
        subprocess.run([root/'backend/venv/Scripts/python.exe','-I','-c',"import importlib.util; assert importlib.util.find_spec('reportlab') is None"],check=True)
        before=u.tree(root)
        for mode,confirm in [('CHECK',''),('INSTALL','INSTALL85'),('RETURN','RETURN85')]:
            import time
            child=subprocess.Popen(['cmd','/d','/c',mode+'.bat'],cwd=trial,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            child.stdin.write((str(root)+'\r\n').encode())
            child.stdin.flush()
            time.sleep(1)
            output,_=child.communicate((confirm+'\r\n\r\n').encode(),timeout=45)
            result=subprocess.CompletedProcess([],child.returncode,output)
            print('::notice::'+result.stdout.decode('utf8','replace').replace('\n',' ').replace('\r',' ')[:800])
            need(b'STOP' not in result.stdout and ('Код и интерфейс совпадают' if mode=='CHECK' else 'Пробная миграция SQLite прошла' if mode=='INSTALL' else 'Прежний каталог восстановлен').encode() in result.stdout,mode)
            if mode=='INSTALL':
                need(digest(root/'frontend/dist/index.html')==digest(dist/'index.html'),'install')
                saved=root.with_name('Lesovod.beforeRequests')
                need(u.tree(saved)==before,'backup')
                for f in data.iterdir():
                    need(digest(f)==before[f.relative_to(root).as_posix()],'attachments')
                installed=u.tree(root)
                retry=subprocess.run(['cmd','/d','/c','INSTALL.bat'],cwd=trial,input=(str(root)+'\r\n\r\n').encode(),stdout=subprocess.PIPE,timeout=60)
                need(retry.returncode!=0 and b'STOP' in retry.stdout and installed==u.tree(root) and before==u.tree(saved),'repeat')
                print('::notice::Повторная установка заблокирована. Копия и вложения совпадают.')
        need(before==u.tree(root),'return')
        need((previous/'sentinel').read_bytes()==b'previous' and (external/'sentinel').read_bytes()==b'external','old backups')
        print('::notice::Проверен возврат всех файлов и SQLite без reportlab в venv сервера.')
