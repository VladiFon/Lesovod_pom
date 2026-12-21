import tempfile, subprocess, sys
from pathlib import Path
import assets_check as a

dest=Path('diagnostic')
dest.mkdir()
src=Path(a.__file__).read_text(encoding='utf8')
(dest/'assets_check.py').write_bytes(src.encode())
bat=b'@echo off\r\nchcp 65001 >nul\r\npy -3.12 -I -B -S -X utf8 "%~dp0assets_check.py"\r\npause\r\n'
(dest/'WEB_CHECK.bat').write_bytes(bat)
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    root=p/'Lesovod'
    dist=root/'frontend/dist'
    assets=dist/'assets'
    assets.mkdir(parents=True)
    (dist/'index.html').write_bytes(b'/assets/index-deadbeef.js')
    (assets/'index-deadbeef.js').write_bytes(b'test')
    (assets/'index-12345678.css').write_bytes(b'css')
    (assets/'user.js').write_bytes(b'unknown')
    (root/'private.db').write_bytes(b'private')
    (p/'assets_check.py').write_text(src.replace("ROOT = Path(r'C:\\Lesovod')","ROOT = Path("+repr(str(root))+")"),encoding='utf8')
    (p/'WEB_CHECK.bat').write_bytes(bat)
    subprocess.run(['cmd','/d','/c','WEB_CHECK.bat'] if sys.platform=='win32' else [sys.executable,'-B','assets_check.py'],cwd=p,input=b'\n',check=True)
    report=(p/'WEB_REPORT.txt').read_text()
    assert 'ACTIVE frontend/dist/assets/index-deadbeef.js' in report and 'SET 2 ' in report
    assert 'UNKNOWN_NAME' in report and 'user.js' not in report and 'private' not in report
if Path('prior').is_dir():
    for f in Path('prior/site/frontend/dist').rglob('*'):
        if f.is_file():
            print('::notice::'+f.name+' '+a.sha(f.read_bytes()))
