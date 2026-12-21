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
    assets=[]
    for f in (root/'frontend/dist/assets').rglob('*'):
        if f.is_file() and f.suffix.lower() in ('.js','.css'):
            assets.append(f.relative_to(root).as_posix()+' '+digest(f))
    expected='58e4d4a1d9321f48456d28f12eafa21b285f34697f943e90079014b3ec33cc6f'
    previous_indexes=['8cff3ccb82be97a15705fbb54fba5da1bafedac9cd01ab9d484e2fb6282267a0',
                      '4cdbead78d4e3f42db327a6d4e43a7a850d89cf8d398e178e8f4c62a7bdf4c6b']
    if digest(root/'frontend/dist/index.html') in previous_indexes:
        expected='bf70bf1372de393be7474f33d0360775089843656c8fada804da1afe09da5bf2'
        old['frontend/dist/index.html']=previous_indexes
        for f in (P/'site/backend').rglob('*.py'):
            if f.name not in ('main.py','requests_xlsx.py'):
                old[f.relative_to(P/'site').as_posix()]=[digest(f)]
    need(hashlib.sha256('\n'.join(sorted(assets)).encode()).hexdigest()==expected,'Набор JS/CSS изменился после диагностики')
    for name, h in old.items():
        f = root/name
        need(f.is_file() and digest(f) in h, 'Отличается от 64fab7c или отсутствует '+name)
    for folder in ['backend/app','backend/legacy','frontend/dist/assets']:
        for f in (root/folder).rglob('*'):
            if f.is_file() and f.suffix.lower() in ('.py','.js','.css','.pyd'):
                if folder=='frontend/dist/assets' and f.suffix.lower() in ('.js','.css'):
                    continue
                name=f.relative_to(root).as_posix()
                if name=='backend/app/bots/__init__.py':
                    regular(f)
                    st=f.stat()
                    need(st.st_nlink==1 and st.st_size==0 and digest(f)=='e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855','Недопустимый файл '+name)
                    continue
                need(name in old, 'Дополнительный файл '+name)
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

def rehearse(root, dest, db, python):
    import tempfile
    with tempfile.TemporaryDirectory(dir=root.parent,prefix='Fix2-test-') as folder:
        work=Path(folder)
        trial=work/'trial.db'
        shutil.copyfile(dest/db,trial)
        need(digest(trial)==digest(dest/db),'Ошибка создания тестовой базы')
        for n in json.loads((P/'baseline.json').read_text()):
            if n.startswith('backend/') and n.endswith('.py'):
                out=work/n
                out.parent.mkdir(parents=True,exist_ok=True)
                patch=P/'site'/n
                shutil.copyfile(patch if patch.exists() else dest/n,out)
        marker=Path('backend/app/bots/__init__.py')
        if (dest/marker).exists():
            shutil.copyfile(dest/marker,work/marker)
        env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','LANG')}
        env.update(LESOVOD_DB_PATH=str(trial),LESOVOD_APP_DIR=folder,LESOVOD_STORAGE_DIR=folder,LESOVOD_RESOURCE_DIR=folder)
        result=subprocess.run([python,'-I','-S','-B','-X','utf8',P/'sqlite_trial.py'],cwd=work,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=300)
        need(result.returncode==0,'Не прошла пробная миграция SQLite. Программа не заменена.')
    print('Пробная миграция SQLite прошла дважды на отдельной копии.')

def apply(root):
    for f in sorted((P/'site').rglob('*'),key=lambda x:x.name=='index.html'):
        if f.is_file():
            target=root/f.relative_to(P/'site')
            with target.with_name(target.name+'.pending85').open('xb') as temp:
                temp.write(f.read_bytes())
            need(digest(Path(temp.name))==digest(f),'Ошибка записи')
            os.replace(temp.name,target)
    for n,h in tree(P/'site').items():
        need((root/n).is_dir() if h is None else digest(root/n)==h,n)

def revert(root, dest, original):
    need(tree(dest)==original,'Копия изменилась')
    saved = root.with_name(root.name+'.failedRequests')
    need(not saved.exists(),'Уже есть каталог failedRequests')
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
    need(root.name.lower()=='lesovod','Выберите корень Lesovod, не резервную копию')
    regular(root)
    dest = root.with_name(root.name+'.beforeRequests')
    record = dest.with_suffix('.beforeRequests.json')
    if mode=='return':
        regular(dest)
        regular(record)
        original=json.loads(record.read_text(encoding='utf8'))
        need(input('Службы остановлены, новых данных нет. Введите RETURN85: ')=='RETURN85','Отмена')
        revert(root,dest,original)
        print('Прежний каталог восстановлен. Проверьте права, пути и запуск.')
        return
    for base,dirs,names in os.walk(root,onerror=lambda e:sys.exit('STOP')):
        for name in dirs+names:
            regular(Path(base)/name)
    preflight(root,json.loads((P/'baseline.json').read_text()))
    need(sys.version_info[:2]==(3,12) and sys.maxsize>2**32,'Нужен Python 3.12 x64')
    subprocess.run([sys.executable,'-I','-S','-B',P/'sqlite_trial.py','imports'],check=True)
    print('Автономные библиотеки проверены.')
    if mode=='check':
        print('Код и интерфейс совпадают. Конфигурация и база не проверялись.')
        return
    db = paths(root)
    print('Файлы сайта и пути проверены. Службы и внешние документы проверьте вручную.')
    if mode=='install':
        need(not os.path.lexists(dest) and not os.path.lexists(record),'Уже есть резервная копия')
        need(input('Стенд проверен, есть отдельная копия, все службы остановлены. Введите INSTALL85: ')=='INSTALL85','Отмена')
        original = backup(root,dest,db)
        with record.open('x',encoding='utf8') as f:
            json.dump(original,f)
        need(json.loads(record.read_text(encoding='utf8'))==original,'Ошибка журнала')
        preflight(root,json.loads((P/'baseline.json').read_text()))
        python=root/'backend/venv/Scripts/python.exe'
        need(python.is_file(),'Нет venv')
        subprocess.run([python,'-I','-B','-c','import sys,struct;sys.exit(sys.version_info[:2]!=(3,12) or struct.calcsize("P")!=8)'],check=True)

        rehearse(root,dest,db,sys.executable)
        need(tree(root)==original==tree(dest),'Изменения во время испытания')
        apply(root)
        print('Файлы заменены. Проверьте запуск по инструкции.')
if __name__=='__main__':
    try:
        main()
    except Exception as e:
        print('СТОП. Не запускайте службы до выяснения причины.', e)
        sys.exit(1)
