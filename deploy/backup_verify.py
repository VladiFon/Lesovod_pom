"""Снимок SQLite и storage. Пробное восстановление всегда отдельно."""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

MANIFEST = "manifest.json"

def configure_output():
    # Перенаправленный журнал Windows может использовать западную кодировку.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")


class BackupError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise BackupError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory(root):
    require(root.is_dir() and not root.is_symlink() and not root.is_junction(), "Нет обычного каталога хранения")
    result = {}
    def abort(exc):
        raise exc
    for folder, dirs, files in os.walk(root, onerror=abort):
        for name in dirs + files:
            p = Path(folder) / name
            require(not p.is_symlink() and not p.is_junction(), "Обнаружена ссылка в данных")
            if name in files:
                require(p.is_file(), "Необычный тип файла")
                result[p.relative_to(root).as_posix()] = digest(p)
    return result


def check_db(path, original, files, relocate=None):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size, "Нет базы")
    mode = "rw" if relocate else "ro&immutable=1"
    with closing(sqlite3.connect(path.as_uri()+"?mode="+mode, uri=True)) as c:
        require(c.execute("PRAGMA integrity_check").fetchall() == [('ok',)], "Нарушена целостность")
        require(not c.execute("PRAGMA foreign_key_check").fetchone(), "Нарушены связи")
        require(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents'").fetchone(),
                "Нет таблицы документов")
        rows = c.execute("SELECT id,file_path FROM documents WHERE status IN ('готов','архив')").fetchall()
        for key, filename in rows:
            path_doc = Path(filename)
            require(path_doc.is_absolute() and path_doc.is_relative_to(original),
                    "Путь документа вне storage")
            rel = path_doc.relative_to(original)
            require('..' not in rel.parts and rel.as_posix() in files, "Отсутствует документ")
            if relocate:
                c.execute("UPDATE documents SET file_path=? WHERE id=?", (str(relocate / rel), key))
        # Фотографии в отчётах и заметках также хранят абсолютные пути.
        # В старых версиях схемы некоторых таблиц и колонок ещё нет.
        for table in ('raw_reports', 'completed_works', 'geo_notes', 'breakdown_reports'):
            cols = {r[1] for r in c.execute(f'PRAGMA table_info({table})')}
            if 'photo_path' not in cols:
                continue
            photos = c.execute(f"SELECT id, photo_path FROM {table} WHERE photo_path IS NOT NULL AND photo_path <> ''").fetchall()
            for key, filename in photos:
                photo = Path(filename)
                require(photo.is_absolute() and photo.is_relative_to(original),
                        "Фото вне storage. Требуется отдельное резервирование")
                rel = photo.relative_to(original)
                require('..' not in rel.parts and rel.as_posix() in files, "Отсутствует фото")
                if relocate:
                    c.execute(f'UPDATE {table} SET photo_path=? WHERE id=?', (str(relocate / rel), key))
        c.commit()
        return len(rows)


def validate(folder, config=None):
    require((folder/MANIFEST).is_file(), "Нет манифеста")
    meta = json.loads((folder/MANIFEST).read_text(encoding="utf8"))
    require(meta["format"] == 1, "Неизвестная версия")
    require({p.name for p in folder.iterdir()} == {MANIFEST, "lesovod.db", "storage"},
            "Состав копии изменился")
    require(digest(folder/'lesovod.db') == meta["database"], "Контрольная сумма базы не совпала")
    require(inventory(folder/'storage') == meta["files"], "Состав или содержимое файлов изменилось")
    require(Path(meta['source']).is_absolute(), "Не указан исходный путь")
    check_db(folder/'lesovod.db', Path(meta["source"]), meta["files"])
    if meta['config']:
        require(config and inventory(config) == meta['config'], "Проверьте защищённую копию настроек")
    return meta


def separate(dest, source):
    require(not dest.is_relative_to(source) and not source.is_relative_to(dest),
            "Пути источника и назначения пересекаются")


def create(db, storage, dest, settings=None, private=None):
    require(db.is_file() and db.stat().st_size and storage.is_dir(), "Нет базы или storage")
    require(not dest.exists(), "Каталог назначения уже существует")
    separate(dest, storage)
    separate(db, storage)
    if settings:
        separate(private, storage)
        separate(private, dest)
        require(private.parent.is_dir() and not private.exists(), "Нужна отдельная защищённая папка")
        private.mkdir(mode=0o700)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Блокировка не даёт другим SQLite-писателям изменить записи в ходе снимка.
    # Для внешних файлов требуется окно без записи и повторная сверка дерева.
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        stage = Path(temp)/"snapshot"
        stage.mkdir()
        with closing(sqlite3.connect(db.as_uri()+"?mode=rw", uri=True, timeout=10)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            baseline = inventory(storage)
            with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)) as src, \
                    closing(sqlite3.connect(stage/'lesovod.db')) as out:
                src.backup(out)
                out.execute('PRAGMA journal_mode=DELETE')
            shutil.copytree(storage, stage/'storage', symlinks=True)
            conf = {}
            for name, path in (settings or {}).items():
                conf[name] = digest(path)
                shutil.copyfile(path, private/name)
                require(conf[name] == digest(path), "Настройки менялись во время копирования")
            meta = dict(format=1, source=str(storage), database=digest(stage/'lesovod.db'),
                        files=baseline, config=conf)
            (stage/MANIFEST).write_text(json.dumps(meta, ensure_ascii=False, indent=2),encoding="utf8")
            validate(stage, private)
            require(inventory(storage) == baseline, "Хранилище изменилось. Повторите в окно без записи")
            require(not dest.exists(), "Папка уже занята")
            stage.rename(dest)
    print(f"[backup] COPY_OK {dest.name} файлов {len(baseline)}. Восстановление не выполнялось.")


def restore(folder, dest, config=None):
    separate(folder, dest)
    if config:
        separate(config, dest)
    require(not dest.exists(), "Для восстановления нужен новый каталог")
    meta = validate(folder, config)
    separate(Path(meta["source"]), dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        stage = Path(temp)/'restored'
        shutil.copytree(folder, stage, symlinks=True)
        require(validate(stage, config) == meta, "Подмена снимка")
        (stage/MANIFEST).unlink()
        count = check_db(stage/'lesovod.db', Path(meta['source']), meta['files'], dest/'storage')
        require(not dest.exists(), "Каталог занят")
        stage.rename(dest)
    check_db(dest/'lesovod.db', dest/'storage', inventory(dest/'storage'))
    require(inventory(dest/'storage') == meta['files'], "Ошибка проверки после переноса")
    print(f"[backup] RESTORE_OK документов {count}. Настройки не активированы.")


def scheduled(env, root, protected):
    values = {}
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        k, sep, value = line.partition('=')
        if sep:
            values[k.strip()] = value.strip().strip('"')
    db, storage, app = [Path(values['LESOVOD_'+k]) for k in ('DB_PATH','STORAGE_DIR','APP_DIR')]
    require(all(p.is_absolute() for p in (db, storage, app)) and app.is_dir(), "Проверьте пути в .env")
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    settings = {".env":env}
    if (app/'secrets.json').exists():
        settings["secrets.json"] = app/'secrets.json'
    create(db.resolve(), storage.resolve(), root/stamp, settings, protected/stamp)


def main():
    configure_output()
    parser = argparse.ArgumentParser()
    for name in ('db','storage','destination','env-file','backup-root','config-root','verify','restore','config'):
        parser.add_argument('--'+name, type=lambda s: Path(s).resolve())
    parser.add_argument('--manifest', choices=[MANIFEST], default=MANIFEST)
    a = parser.parse_args()
    try:
        require(sum(bool(x) for x in (a.verify,a.restore,a.env_file,a.db))==1, "Выберите один режим")
        if a.verify:
            validate(a.verify,a.config)
            print("[backup] CHECK_OK. Восстановление не выполнялось.")
        elif a.restore and a.destination:
            restore(a.restore,a.destination,a.config)
        elif a.env_file and a.backup_root and a.config_root:
            scheduled(a.env_file,a.backup_root,a.config_root)
        elif a.db and a.storage and a.destination:
            create(a.db,a.storage,a.destination)
        else:
            raise ValueError("Не хватает параметров")
    except Exception as exc:
        print("[backup] ERROR", str(exc) if isinstance(exc, BackupError) else type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
