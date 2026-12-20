"""Локальная проверка остановленной базы и снимка. Никаких записей и сетевых запросов."""
import ctypes
import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path, PureWindowsPath

import backup_verify as backup


def local(path):
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError()
    if os.name == 'nt':
        if len(path.drive) != 2 or ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:
            raise ValueError()
        if any(':' in x for x in path.parts[1:]):
            raise ValueError()
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
            raise ValueError()
    return path


def tree(folder):
    local(folder)
    def fail(exc):
        raise exc
    for parent, dirs, files in os.walk(folder, onerror=fail):
        for name in dirs + files:
            local(Path(parent)/name)


def quiet(db):
    local(db)
    if not db.is_file() or not db.stat().st_size:
        raise ValueError()
    for suffix in ('-wal', '-shm', '-journal'):
        try:
            Path(str(db)+suffix).lstat()
        except FileNotFoundError:
            continue
        raise ValueError()
    return db.stat().st_mtime_ns, db.stat().st_size


def inspect(db, storage):
    before = quiet(db)
    local(storage)
    if not storage.is_dir():
        raise ValueError()
    counts = dict(документы=0, фото=0, относительные=0, внешние=0, отсутствуют=0, недоступны=0)
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1', uri=True)) as conn:
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('PRAGMA query_only=ON')
        if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError()
        for table in ('documents','raw_reports','completed_works','geo_notes','breakdown_reports'):
            if table == 'documents':
                sql = "SELECT file_path FROM documents WHERE status IN ('готов','архив')"
                key = 'документы'
            else:
                if not any(r[1]=='photo_path' for r in conn.execute(f'PRAGMA table_info({table})')):
                    continue
                sql = f"SELECT photo_path FROM {table} WHERE photo_path IS NOT NULL AND photo_path<>''"
                key = 'фото'
            for (name,) in conn.execute(sql):
                counts[key] += 1
                path = Path(name or '')
                if not name:
                    counts['отсутствуют'] += 1
                elif '..' in path.parts or PureWindowsPath(name).drive.startswith('\\\\'):
                    counts['внешние'] += 1
                elif not path.is_absolute():
                    counts['относительные'] += 1
                elif not path.is_relative_to(storage):
                    counts['внешние'] += 1
                else:
                    try:
                        if not local(path).is_file() or not path.stat().st_size:
                            raise ValueError()
                        backup.digest(path)
                    except FileNotFoundError:
                        counts['отсутствуют'] += 1
                    except (OSError, ValueError):
                        counts['недоступны'] += 1
    if before != quiet(db):
        raise ValueError()
    return counts


def verify(folder, config=None):
    tree(folder)
    if config:
        tree(config)
    meta = backup.validate(folder, config)
    if any((folder/'storage'/name).stat().st_size == 0 for name in meta['files']):
        raise ValueError()
    return len(meta['files'])


def main():
    import tkinter as tk
    from tkinter import filedialog as fd, messagebox as msg
    root = tk.Tk()
    root.withdraw()
    title = 'Лесовод — локальная проверка'
    mode = msg.askyesnocancel(title, 'Да — проверить резервную копию.\nНет — проверить базу и файлы после остановки записи.\nИспользуйте только местный диск без синхронизации.')
    if mode is None:
        return
    try:
        if mode:
            folder = fd.askdirectory(title='Папка снимка с manifest.json')
            if not folder:
                return
            cfg = None
            if msg.askyesno(title, 'Есть отдельная папка настроек этого снимка в backups-secrets?'):
                cfg = fd.askdirectory(title='Защищённая папка с тем же именем')
                if not cfg:
                    return
            n = verify(Path(folder), Path(cfg) if cfg else None)
            msg.showinfo(title, f'Проверено файлов хранения — {n}. Можно планировать отдельную пробу. Восстановление не выполнялось.')
        else:
            db = fd.askopenfilename(title='Выберите остановленную базу SQLite')
            if not db:
                return
            storage = fd.askdirectory(title='Выберите папку storage этой базы')
            if not storage:
                return
            result = inspect(Path(db),Path(storage))
            issues = sum(result[k] for k in ('относительные','внешние','отсутствуют','недоступны'))
            show = msg.showwarning if issues else msg.showinfo
            show(title, '\n'.join(f'{k} — {v}' for k,v in result.items()) +
                 ('\nНужна проверка специалистом.' if issues else '\nПроверьте ожидаемое количество. Копия отдельно не проверялась.'))
    except Exception:
        msg.showerror(title, 'Проверка не завершена. Проверьте выбор папок, права и остановку записи. Не удаляйте служебные файлы. Передайте результат местному специалисту.')


if __name__ == '__main__':
    main()
