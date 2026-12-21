"""Обновление остановленной копии. Никакой сети и управления службами."""
import subprocess, hashlib, json, os, shutil, sqlite3, stat, sys
from pathlib import Path
P = Path(__file__).resolve().parent

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(f):
    with f.open('rb') as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
        return h.hexdigest()

def regular(f):
    s = f.lstat()
    need(not f.is_symlink() and not getattr(s,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, f'Ссылка или точка подключения {f}')

def tree(root):
    result = {}
    def fail(e):
        raise e
    for base, dirs, names in os.walk(root, onerror=fail):
        for name in dirs + names:
            f = Path(base)/name
            regular(f)
            result[f.relative_to(root).as_posix()] = None if f.is_dir() else digest(f)
    need(result,'Пустой каталог')
    return result

def preflight(root, old):
    for name, h in old.items():
        f = root/name
        need(f.is_file() and digest(f)==h, 'Отличается от vse85 или отсутствует '+name)
    for folder in ['backend/app','backend/legacy','frontend/dist/assets']:
        for f in (root/folder).rglob('*'):
            if f.is_file() and f.suffix.lower() in ('.py','.js','.css','.pyd'):
                need(f.relative_to(root).as_posix() in old, 'Дополнительный файл '+f.name)
    for f in (P/'site').rglob('*'):
        if f.is_file():
            name = f.relative_to(P/'site').as_posix()
            need(name in old or not (root/name).exists(), 'Локальный файл '+name)

def paths(root):
    cfg = {}
    for line in (root/'deploy/.env').read_text(encoding='utf-8-sig').splitlines():
        k,sep,v = line.partition('=')
        if sep and k.startswith('LESOVOD_') and k.endswith(('_PATH','_DIR')):
            need(k not in cfg,'Повтор параметра '+k)
            f = Path(v)
            need(f.is_absolute() and f.resolve().is_relative_to(root) and f.exists(), 'Проверьте локальный путь '+k)
            cfg[k] = f.resolve()
    for k in ('APP_DIR','RESOURCE_DIR','STORAGE_DIR'):
        need(cfg['LESOVOD_'+k].is_dir(),k)
    db = cfg['LESOVOD_DB_PATH']
    need(db.is_file() and db.stat().st_size,'Нет базы')
    for ext in ('-wal','-shm','-journal'):
        need(not Path(str(db)+ext).exists(),'База не закрыта. Не удаляйте журналы!')
    return db.relative_to(root)

def backup(root, dest, db):
    original = tree(root)
    shutil.copytree(root,dest)
    need(tree(dest)==original==tree(root),'Копия неполная или сервер пишет данные')
    with sqlite3.connect((dest/db).as_uri()+'?immutable=1&mode=ro',uri=True) as c:
        need(c.execute('pragma integrity_check').fetchall()==[('ok',)],'Повреждена база')
        c.execute('select id from delyanka limit 1')
    c.close()
    return original

def apply(root):
    shutil.copytree(P/'site', root, dirs_exist_ok=True)
    for n,h in tree(P/'site').items():
        need((root/n).is_dir() if h is None else digest(root/n)==h,n)

def revert(root, dest, original):
    need(tree(dest)==original,'Копия изменилась')
    saved = root.with_name(root.name+'.failed85')
    need(not saved.exists(),'Уже есть каталог failed85')
    root.rename(saved)
    shutil.copytree(dest,root)
    need(tree(root)==original,'Не удалось проверить возврат')

def main():
    for line in (P/'SHA256.txt').read_text(encoding='utf8').splitlines():
        h,n = line.split('  ',1)
        need(digest(P/n)==h,'Повреждено '+n)
    expected = {line.split('  ',1)[1] for line in (P/'SHA256.txt').read_text(encoding='utf8').splitlines()}
    need({n for n,h in tree(P).items() if h}==expected|{'SHA256.txt'},'Лишние файлы пакета')
    mode = sys.argv[1]
    root = Path(sys.argv[2]).resolve()
    need(root.parent!=root and not P.is_relative_to(root) and not root.is_relative_to(P) and not str(root).startswith('\\\\'),'Нужен отдельный локальный каталог')
    regular(root)
    dest = root.with_name(root.name+'.before85')
    record = dest.with_suffix('.before85.json')
    if mode=='return':
        original=json.loads(record.read_text(encoding='utf8'))
        need(input('Только стенд, службы остановлены, новых данных нет. Введите RETURN85: ')=='RETURN85','Отмена')
        revert(root,dest,original)
        print('Прежний каталог восстановлен. Проверьте права, пути и запуск.')
        return
    tree(root)
    preflight(root,json.loads((P/'baseline.json').read_text()))
    db = paths(root)
    print('Файлы vse85 и пути проверены. Службы и внешние документы проверьте вручную.')
    if mode=='install':
        need(not dest.exists() and not record.exists(),'Уже есть резервная копия')
        need(input('Только изолированный стенд, все службы остановлены. Введите TEST85: ')=='TEST85','Отмена')
        original = backup(root,dest,db)
        with record.open('x',encoding='utf8') as f:
            json.dump(original,f)
        need(json.loads(record.read_text(encoding='utf8'))==original,'Ошибка журнала')
        preflight(root,json.loads((P/'baseline.json').read_text()))
        python=root/'backend/venv/Scripts/python.exe'
        need(python.is_file(),'Нет venv')
        subprocess.run([python,'-I','-B','-c','import sys,struct;sys.exit(sys.version_info[:2]!=(3,12) or struct.calcsize("P")!=8)'],check=True)
        cmd=[python,'-I','-B','-m','pip','--isolated','--disable-pip-version-check']
        subprocess.run(cmd+['install','--no-index','--no-cache-dir','--only-binary=:all:','--find-links',str(P/'wheels'),'reportlab>=4','pypdf>=4'],check=True)
        subprocess.run(cmd+['check'],check=True)
        subprocess.run([python,'-I','-B','-c','import reportlab,pypdf,PIL'],check=True)
        apply(root)
        print('Файлы заменены. До запуска проверьте зависимости по инструкции.')
if __name__=='__main__':
    try:
        main()
    except Exception as e:
        print('СТОП. Не запускайте службы до выяснения причины.', e)
        sys.exit(1)
