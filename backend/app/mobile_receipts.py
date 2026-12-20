"""Квитанция в той же транзакции, что и запись мобильного действия."""
import hashlib
import inspect
import re
from pathlib import PureWindowsPath
import json
import sqlite3
from functools import wraps
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.encoders import jsonable_encoder


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS mobile_receipts_v1(
        actor TEXT NOT NULL, operation TEXT NOT NULL, digest TEXT NOT NULL,
        result TEXT NOT NULL, PRIMARY KEY(actor,operation))""")


class Transaction:
    """Не даём старым функциям отдельно зафиксировать часть работы."""
    def __init__(self, conn):
        self.conn = conn

    def __getattr__(self, name):
        return getattr(self.conn, name)

    def commit(self):
        pass

    def rollback(self):
        raise RuntimeError("Вложенная операция отменена")

    def executescript(self, sql):
        # sqlite3.executescript сам вызывает COMMIT даже до первого DDL.
        statement = ""
        for char in sql:
            statement += char
            if char == ";" and sqlite3.complete_statement(statement):
                self.conn.execute(statement)
                statement = ""
        if statement.strip():
            self.conn.execute(statement)


def encode(value):
    return json.dumps(jsonable_encoder(value), sort_keys=True, allow_nan=False,
                      separators=(',', ':'), ensure_ascii=False)


def photo_at_destination(old):
    """Путь из сохранённой квитанции. Старый каталог никогда не открывается."""
    from app.paths import UPLOADS_DIR
    name = PureWindowsPath(old).name
    if not re.fullmatch(r"[0-9a-f]{32}[.](jpg|jpeg|png|webp|heic)", name):
        raise HTTPException(409, "Неизвестное имя фотографии")
    base = UPLOADS_DIR / "mobile_photos"
    path = base / name
    if path.is_symlink() or not path.is_file() or not path.stat().st_size:
        raise HTTPException(409, "Фото недоступно после переноса. Проверьте копию")
    return str(path)


def bind_photos(conn, actor, kw):
    """Для повтора сохраняем исходное представление пути при вычислении хеша."""
    canonical = dict(kw)
    for key in ("body", "payload"):
        model = kw.get(key)
        if not hasattr(model, "model_copy"):
            continue
        current, original = {}, {}
        for field in ("photo_path", "foto_stolb_delyanki", "foto_stolb_proby"):
            path = getattr(model, field, None)
            if not path:
                continue
            name = PureWindowsPath(path).name
            if not re.fullmatch(r"[0-9a-f]{32}[.][a-z]+", name):
                continue
            rows = conn.execute(
                "SELECT result FROM mobile_receipts_v1 WHERE actor=? AND instr(result,?)>0", (actor, name))
            for row in rows:
                value = json.loads(row[0])
                if not isinstance(value, dict) or set(value) != {"photo_path"}:
                    continue
                old = value["photo_path"]
                if not old or PureWindowsPath(old).name != name:
                    continue
                new = photo_at_destination(old)
                if path not in (old, new):
                    raise HTTPException(409, "Неверный путь фотографии")
                current[field], original[field] = new, old
                break
        if current:
            kw[key] = model.model_copy(update=current)
            canonical[key] = model.model_copy(update=original)
    return canonical


def once(fn):
    signature = inspect.signature(fn, eval_str=True)

    @wraps(fn)
    def wrapped(*args, **kw):
        request = kw.pop("mobile_request", None)
        operation = request.headers.get("Idempotency-Key") if request else None
        if operation is None:
            return fn(*args, **kw)
        try:
            operation = str(UUID(operation))
        except ValueError:
            raise HTTPException(400, "Нужен UUID операции")
        user = kw["user"]
        actor = user.get("app_identity") or user.get("id")
        if actor is None:
            raise HTTPException(403, "Не определён автор операции")
        actor = f"{user['role']}:{actor}"
        payload = kw.get("payload")
        if user.get("role") == "worker" and getattr(payload, "telegram_id", user.get("app_identity")) != user.get("app_identity"):
            raise HTTPException(403, "Другой автор действия")
        canonical = bind_photos(kw["conn"], actor, kw)
        data = {k:v for k,v in canonical.items() if k not in ("conn","user","file")}
        if "file" in kw:
            stream = kw["file"].file
            data["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
            stream.seek(0)
        digest = hashlib.sha256(encode([request.method,request.url.path,data]).encode()).hexdigest()
        conn = kw["conn"]
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute("SELECT digest,result FROM mobile_receipts_v1 WHERE actor=? AND operation=?",
                                 (actor,operation)).fetchone()
            if prior:
                if prior[0] != digest:
                    raise HTTPException(409, "Идентификатор уже занят другим действием")
                cached = json.loads(prior[1])
                if request.url.path.endswith("/bot/photo"):
                    cached["photo_path"] = photo_at_destination(cached["photo_path"])
                return cached
            result = fn(*args, **{**kw,"conn":Transaction(conn)})
            if not conn.in_transaction:
                raise RuntimeError("Нарушена граница транзакции")
            encoded = encode(result)
            conn.execute("INSERT INTO mobile_receipts_v1 VALUES(?,?,?,?)",
                         (actor,operation,digest,encoded))
            return json.loads(encoded)

    wrapped.__signature__ = signature.replace(parameters=[
        *signature.parameters.values(),
        inspect.Parameter("mobile_request", inspect.Parameter.KEYWORD_ONLY, annotation=Request)
    ])
    return wrapped
