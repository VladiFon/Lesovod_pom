"""Отдельная проверка FIX2. Нет режима установки."""
from pathlib import Path
import stat, hashlib, json, sys, os
HERE=Path(__file__).resolve().parent
ROOT=Path(r'C:\Lesovod')
ASSETS='58e4d4a1d9321f48456d28f12eafa21b285f34697f943e90079014b3ec33cc6f'
OPTIONAL={'backend/app/bots/__init__.py','backend/legacy/__init__.py'}

def sha(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def safe(f):
    s=f.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError()
    return s

def inspect(root, baseline, assets=ASSETS):
    problems=[]
    notes=[]
    bundle=[]
    def meta(f):
        p=root
        for part in f.relative_to(root).parts:
            p=p/part
            s=safe(p)
        if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1:
            raise ValueError()
        return s
    for n,known in sorted(baseline.items()):
        f=root/n
        try:
            meta(f)
            if sha(f) not in known:
                problems.append('DIFF '+n)
        except FileNotFoundError:
            problems.append('MISSING '+n)
        except (OSError,ValueError):
            problems.append('BLOCK '+n)
    def walk(folder):
        try:
            with os.scandir(folder) as entries:
                children=sorted(Path(e.path) for e in entries)
        except OSError:
            problems.append('BLOCK '+folder.relative_to(root).as_posix())
            return
        for f in children:
            n=f.relative_to(root).as_posix()
            try:
                s=safe(f)
                if stat.S_ISDIR(s.st_mode):
                    walk(f)
                    continue
                if f.suffix.lower() not in ('.py','.pyd','.js','.css') or n in baseline:
                    continue
                s=meta(f)
                if n.startswith('frontend/dist/assets/') and f.suffix.lower() in ('.js','.css'):
                    bundle.append(n+' '+sha(f))
                    continue
                if n in OPTIONAL and s.st_size==0 and sha(f)==hashlib.sha256(b'').hexdigest():
                    notes.append('EMPTY_MARKER '+n+' 0')
                else:
                    problems.append('EXTRA '+n+' '+str(s.st_size))
            except (OSError,ValueError):
                problems.append('BLOCK '+n)
    for n in ('backend/app','backend/legacy','frontend/dist/assets'):
        try:
            p=root
            for part in n.split('/'):
                p=p/part
                safe(p)
            walk(p)
        except (OSError,ValueError):
            problems.append('BLOCK '+n)
    if hashlib.sha256('\n'.join(sorted(bundle)).encode()).hexdigest()!=assets:
        problems.append('DIFF frontend/dist/assets')
    return notes,problems

def main():
    if not stat.S_ISDIR(safe(ROOT).st_mode) or HERE.is_relative_to(ROOT) or HERE.drive.startswith('\\\\'):
        raise ValueError()
    ref=HERE/'baseline.json'
    if sha(ref)!='REFERENCE_HASH':
        raise ValueError()
    notes,errors=inspect(ROOT,json.loads(ref.read_bytes()))
    rows=['FIX2 CHECK ONLY',*notes,*errors,'STOP' if errors else 'REVIEW' if notes else 'OK','END']
    for i in range(100):
        dest=HERE/('CHECK_REPORT'+(str(i) if i else '')+'.txt')
        try:
            with dest.open('x',encoding='utf-8-sig') as out:
                out.write('\n'.join(rows)+'\n')
            break
        except FileExistsError:
            continue
    else:
        raise ValueError()
    print('\n'.join(rows))
    print('Готово. Отчёт рядом с CHECK.bat —',dest.name)
    print('Только диагностика. Установку не запускать.')
    return 1 if errors else 2 if notes else 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,ValueError):
        print('STOP. Проверьте наличие C:\\Lesovod и распакуйте ZIP в отдельную локальную папку.')
        sys.exit(3)
