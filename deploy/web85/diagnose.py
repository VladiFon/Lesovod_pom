"""Автономное чтение только разрешённых файлов программы."""
import hashlib
import json
import re
import stat
from pathlib import Path

ROOT = Path(r'C:\Lesovod')
HERE = Path(__file__).absolute().parent

def info(file):
    s = file.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError()
    return s

def scan(root, baseline):
    lines = ['LESOVOD VERSION 1 / vse85 5f92d654', 'status path bytes SHA256 [LF-SHA256]']
    for d in ['backend','backend/app','backend/app/bots','backend/app/routers','backend/legacy',
              'backend/venv','backend/venv/Scripts','deploy','frontend','frontend/dist',
              'frontend/dist/assets','frontend/dist/guide','frontend/dist/vendor','frontend/dist/vendor/abris']:
        try:
            parent = root
            for part in Path(d).parts:
                parent = parent/part
                if not stat.S_ISDIR(info(parent).st_mode):
                    raise ValueError()
            lines.append('DIR '+d)
        except FileNotFoundError:
            lines.append('NO_DIR '+d)
        except (OSError, ValueError):
            lines.append('SKIP_DIR '+d)
    files = dict(baseline)
    folder = 'frontend/dist/assets'
    if 'DIR '+folder in lines:
        try:
            for f in (root/folder).iterdir():
                if re.fullmatch(r'index-[A-Za-z0-9_-]{8}\.(js|css)', f.name):
                    files.setdefault(folder+'/'+f.name,'')
        except OSError:
            lines.append('SKIP_LIST '+folder)
    for n,expected in sorted(files.items()):
        if not re.fullmatch(r'backend/(?:app/(?:(?:bots|routers)/)?|legacy/)\w+\.py|backend/requirements\.txt|frontend/dist/(?:(?:guide/)?index\.html|abris_tool\.html|vendor/abris/(?:clipper|html2canvas|jspdf\.umd)\.min\.js|assets/index-[A-Za-z0-9_-]{8}\.(?:js|css))',n,re.ASCII):
            continue
        if re.search('config|secret|token|password|key_test|credentials',n,re.I):
            continue
        try:
            if 'DIR '+Path(n).parent.as_posix() not in lines:
                raise ValueError()
            f = root/n
            s = info(f)
            if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>16*1024**2:
                raise ValueError()
            data = f.read_bytes()
            raw = hashlib.sha256(data).hexdigest()
            lf = hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()
            state = 'OK' if raw==expected else 'CRLF' if lf==expected else 'DIFF' if expected else 'OTHER'
            lines.append(f'{state} {n} {len(data)} {raw}'+(' '+lf if raw!=lf else ''))
        except FileNotFoundError:
            lines.append('MISSING '+n)
        except (ValueError,OSError):
            lines.append('SKIP '+n)
    return lines

if __name__=='__main__':
    try:
        if not stat.S_ISDIR(info(ROOT).st_mode) or HERE.drive.startswith('\\\\') or HERE.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError()
        rows = scan(ROOT,json.loads((HERE/'reference.json').read_bytes()))
        for i in range(100):
            target = HERE/('VERSION_REPORT'+(str(i) if i else '')+'.txt')
            try:
                with target.open('x',encoding='ascii') as out:
                    out.write('\n'.join(rows)+'\nEND\n')
                break
            except FileExistsError:
                continue
        else:
            raise ValueError()
        print('Готово. Отправьте только',target.name)
    except (OSError,ValueError):
        print('СТОП. Проверьте папку C:\\Lesovod и распакуйте диагностику отдельно на локальный диск.')
        raise SystemExit(1)
