import subprocess, json, hashlib, re, shutil, tempfile, sys
from pathlib import Path
from diagnose import scan
base='5f92d65440a9c8803a2d32f8029b3cd28284d2d2'
def git(*args):
    return subprocess.check_output(['git',*args])
dest=Path('diagnostic')
dest.mkdir()
src=Path(__file__).parent
shutil.copy(src/'diagnose.py',dest)
ref={}
for n in git('ls-tree','-r','--name-only',base,'backend/app','backend/legacy','backend/requirements.txt','frontend/public/vendor','frontend/public/guide/index.html','frontend/public/abris_tool.html').decode().splitlines():
    if n.endswith(('.py','.txt','.js','.html')) and not re.search('config|secret|token|password|key_test|credentials',n,re.I):
        ref[n.replace('frontend/public','frontend/dist')]=hashlib.sha256(git('show',base+':'+n)).hexdigest()
ref['backend/app/perechet_doc.py']=''
ref.update({k:v for k,v in re.findall(r"'(frontend/dist/[^']+)':'([0-9a-f]{64})'",(src/'build.py').read_text(encoding='utf8'))})
assert len(ref)>110 and 'frontend/dist/index.html' in ref
(dest/'reference.json').write_text(json.dumps(ref,indent=1))
(dest/'DIAG.bat').write_bytes(b'@echo off\r\nsetlocal DisableDelayedExpansion\r\nchcp 65001 >nul\r\npy -3.12 -I -S -B -X utf8 "%~dp0diagnose.py"\r\nif errorlevel 1 echo STOP\r\npause\r\n')
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'Lesovod'
    folder=root/'backend/app'
    folder.mkdir(parents=True)
    f=folder/'abris_sosedi.py'
    orig=git('show',base+':backend/app/abris_sosedi.py')
    for value,expected in [(None,'MISSING'),(orig,'OK'),(orig.replace(b'\n',b'\r\n'),'CRLF'),(b'test','DIFF')]:
        if value is not None:f.write_bytes(value)
        rows=scan(root,ref)
        assert any(line.startswith(expected+' backend/app/abris_sosedi.py') for line in rows)
    for name in ('private.db','secret.py','test.jpg','test.docx','.env'):
        (folder/name).write_bytes(b'private')
    f.unlink()
    f.hardlink_to(folder/'private.db')
    rows=scan(root,ref)
    assert 'SKIP backend/app/abris_sosedi.py' in rows
    assert not any('private' in line or 'test.jpg' in line or 'test.docx' in line or 'secret.py' in line or '.env' in line for line in rows)
    trial=Path(tmp)/'trial'
    shutil.copytree(dest,trial)
    script=trial/'diagnose.py'
    script.write_text(script.read_text(encoding='utf8').replace(r'C:\Lesovod',str(root)),encoding='utf8')
    if sys.platform=='win32':
        subprocess.run(['cmd','/d','/c','DIAG.bat'],cwd=trial,input=b'\n',check=True)
    else:
        subprocess.run([sys.executable,'-I','-S','-B',script],check=True)
    assert (trial/'VERSION_REPORT.txt').read_text().endswith('END\n')
print('OK',len(ref))
