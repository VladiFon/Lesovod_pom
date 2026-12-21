"""Локальная сверка статических ресурсов, без доступа к данным сайта."""
from pathlib import Path
import hashlib
import re
import stat

ROOT = Path(r'C:\Lesovod')
HERE = Path(__file__).resolve().parent
MODULES = ('app/database.py','app/kniga_lvlr.py','app/routers/delyanki.py',
           'app/routers/kniga_lvlr.py','legacy/delyanka.py','app/main.py')


def check(path):
    s = path.lstat()
    if path.is_symlink() or getattr(s,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError()
    return s


def read(path):
    s = check(path)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > 32*1024**2:
        raise ValueError()
    return path.read_bytes()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def scan(root):
    check(root)
    dist = root/'frontend'
    check(dist)
    dist = dist/'dist'
    check(dist)
    html = read(dist/'index.html')
    lines = ['WEB 1', 'INDEX '+sha(html)+' '+sha(html.replace(b'\r\n', b'\n'))]
    active = set(re.findall(rb'/assets/(index-[A-Za-z0-9_-]{8}\.(?:js|css))', html))
    entries = []
    def walk(folder):
        check(folder)
        for p in sorted(folder.iterdir()):
            s = check(p)
            if stat.S_ISDIR(s.st_mode):
                walk(p)
            elif p.suffix.lower() in ('.js','.css'):
                name = p.relative_to(root).as_posix()
                if not re.fullmatch(r'index-[A-Za-z0-9_-]{8}\.(js|css)',p.name):
                    lines.append('UNKNOWN_NAME '+sha(name.encode()))
                    continue
                data = read(p)
                entries.append(name+' '+sha(data))
                lines.append(('ACTIVE ' if p.name.encode() in active else 'ASSET ')+name+' '+str(len(data))+' '+sha(data))
    walk(dist/'assets')
    lines.append('SET '+str(len(entries))+' '+sha('\n'.join(sorted(entries)).encode()))
    for name in MODULES:
        f = root/'backend'/name
        try:
            for folder in (root/'backend',root/'backend/app',f.parent):
                check(folder)
            data = read(f)
            lines.append('CODE '+name+' '+sha(data)+' '+sha(data.replace(b'\r\n',b'\n')))
        except (OSError,ValueError):
            lines.append('BLOCK '+name)
    return lines+['END']


if __name__=='__main__':
    try:
        if HERE.is_relative_to(ROOT.resolve()) or HERE.drive.startswith('\\\\'):
            raise ValueError()
        lines = scan(ROOT)
        for i in range(100):
            out = HERE/('WEB_REPORT'+(str(i) if i else '')+'.txt')
            try:
                with out.open('x',encoding='ascii') as stream:
                    stream.write('\n'.join(lines)+'\n')
                break
            except FileExistsError:
                continue
        else:
            raise ValueError()
        print('Готово. Отправьте только',out.name)
    except (OSError, ValueError):
        print('STOP. Проверьте расположение папок и права доступа.')
        raise SystemExit(1)
