from pathlib import Path
import json, subprocess, hashlib, sys, tempfile
import check_only as c
src=Path(__file__).parent
dest=Path('diagnostic')
dest.mkdir()
B='64fab7cf9e2dc82820ea431c0cef412081ba140a'
def git(*args):
    return subprocess.check_output(['git',*args])
old={}
for n in git('ls-tree','-r','--name-only',B,'backend/app','backend/legacy','backend/requirements.txt','frontend/public/vendor','frontend/public/abris_tool.html','frontend/public/guide/index.html').decode().splitlines():
    if n.endswith('.json'):continue
    b=git('show',B+':'+n)
    variants=[b]
    if n.endswith(('.py','.html','.js','.txt')):
        variants=[b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')]
        if n.endswith(('config.py','key_test.py','secrets_store.py')):variants.append(b)
    old[n.replace('frontend/public','frontend/dist')]=[hashlib.sha256(x).hexdigest() for x in variants]
old['frontend/dist/index.html']=['c8a4f3cf695c971e28042c9758b70b828b279aee7b3fc7fb5c3bb151c98fe2b7']
assert len(old)==148
ref=dest/'baseline.json'
ref.write_bytes(json.dumps(old,indent=1).encode())
script=(src/'check_only.py').read_text(encoding='utf8').replace('REFERENCE_HASH',c.sha(ref))
(dest/'check.py').write_bytes(script.encode())
(dest/'CHECK.bat').write_bytes(b'@echo off\r\nsetlocal DisableDelayedExpansion\r\nchcp 65001 >nul\r\npy -3.12 -I -S -B -X utf8 "%~dp0check.py"\r\nset "rc=%errorlevel%"\r\npause\r\nexit /b %rc%\r\n')
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)/'Lesovod'
    for d in ['backend/app/routers','backend/app/bots','backend/legacy','frontend/dist/assets']:
        (root/d).mkdir(parents=True)
    empty=hashlib.sha256(b'').hexdigest()
    base={k:v for k,v in old.items() if k.endswith('/__init__.py')}
    assert len(base)==2
    for n in base:(root/n).touch()
    assert c.inspect(root,base,empty)==([],[])
    for n in c.OPTIONAL:(root/n).touch()
    assert len(c.inspect(root,base,empty)[0])==2
    (root/'backend/legacy/__init__.py').write_bytes(b'x')
    (root/'backend/app/extra.py').touch()
    (root/'backend/app/__init__.py').write_bytes(b'x')
    (root/'backend/app/unknown').mkdir()
    (root/'backend/app/unknown/__init__.py').touch()
    assert len(c.inspect(root,base,empty)[1])==4
    trial=Path(temp)/'trial'
    import shutil
    shutil.copytree(dest,trial)
    (trial/'check.py').write_bytes(script.replace("ROOT=Path(r'C:\\Lesovod')","ROOT=Path("+repr(str(root))+")").encode())
    cmd=['cmd','/d','/c','CHECK.bat'] if sys.platform=='win32' else [sys.executable,'-B','check.py']
    run=subprocess.run(cmd,cwd=trial,input=b'\r\n',stdout=subprocess.PIPE)
    report=(trial/'CHECK_REPORT.txt').read_text(encoding='utf-8-sig')
    assert run.returncode==1 and 'EXTRA backend/legacy/__init__.py 1' in report and 'EXTRA backend/app/unknown/__init__.py 0' in report and 'STOP' in report
print('OK')
