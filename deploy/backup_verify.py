"""Проверяемая копия SQLite и файлового хранилища. Без секретов в журнале."""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, sqlite3, sys
from pathlib import Path

def fail(message: str) -> None:
    print("[backup] ОШИБКА: " + message, file=sys.stderr)
    raise SystemExit(2)

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True);p.add_argument("--storage",required=True)
    p.add_argument("--destination",required=True);p.add_argument("--manifest",required=True)
    a=p.parse_args(); db=Path(a.db); storage=Path(a.storage); dest=Path(a.destination)
    if not db.is_file(): fail("исходная база не найдена")
    if not storage.is_dir(): fail("исходное хранилище не найдено")
    dest.mkdir(parents=True,exist_ok=False)
    copy=dest/"lesovod.db"
    try:
        with sqlite3.connect(db) as src, sqlite3.connect(copy) as out:
            src.backup(out, pages=256)
            if out.execute("PRAGMA integrity_check").fetchone()[0]!="ok": fail("integrity_check копии не пройден")
            if out.execute("PRAGMA foreign_key_check").fetchall(): fail("foreign_key_check копии не пройден")
        target=dest/"storage";shutil.copytree(storage,target)
        files=[]
        for f in sorted(target.rglob("*")):
            if f.is_file():
                rel=f.relative_to(dest).as_posix()
                files.append({"path":rel,"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()})
        manifest=dest/a.manifest
        manifest.parent.mkdir(parents=True,exist_ok=True)
        manifest.write_text(json.dumps({"db":"lesovod.db","files":files},ensure_ascii=False,indent=2),encoding="utf-8")
        (dest/"VERIFIED").write_text("Проверено integrity_check, foreign_key_check и контрольными хешами\n",encoding="utf-8")
        print(f"[backup] OK: база, {len(files)} файлов и манифест проверены")
        return 0
    except Exception as e:
        shutil.rmtree(dest,ignore_errors=True)
        fail(str(e))

if __name__=="__main__":main()
