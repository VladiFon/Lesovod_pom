"""Одна транзакция на публикацию. Старые клиенты продолжают читать ту же таблицу."""
import hashlib
import json
import math
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field
from shapely.geometry import shape

from app import legacy_bridge  # noqa: F401
import map_import

LAYERS = ("лесосеки_qgis", "qgis_lesoseki")


class Restore(BaseModel):
    revision: str = Field(min_length=1)


class Publication(Restore):
    operation_id: UUID
    count: int = Field(gt=0)
    groups: dict[str, list[dict]] = Field(min_length=1)


def state(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS qgis_revision (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), revision TEXT, previous TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS qgis_receipts (
        operation_id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL)""")
    row = conn.execute("SELECT revision FROM qgis_revision WHERE singleton=1").fetchone()
    return {"protocol": 1, "revision": row[0] if row else "initial"}


def norm(text):
    text = str(text or "").lower().replace("ё", "е")
    for word in ("лесничество", "лесн.", "лесн"):
        text = text.replace(word, " ")
    return " ".join(text.split())


def validate(body, catalog):
    if sum(map(len, body.groups.values())) != body.count:
        raise HTTPException(400, "Число объектов не совпадает с исходным набором")
    targets = {}
    for num, items in body.groups.items():
        names = [name for name, code in catalog.items() if str(code) == num]
        if not items or len(names) != 1 or not names[0]:
            raise HTTPException(400, "Пустой набор или неоднозначное лесничество")
        targets[num] = names[0]
        seen = set()
        for feat in items:
            props = feat.get("properties")
            if feat.get("type") != "Feature" or not isinstance(props, dict):
                raise HTTPException(400, "Неверный объект GeoJSON")
            code = str(props.get("num_lch") or "").strip()
            name = norm(props.get("lesnich_text"))
            matches = [k for k in catalog if norm(k) and (name == norm(k) or name.startswith(norm(k)+" "))]
            if (code and code != num) or (name and matches != names) or not (name or code):
                raise HTTPException(400, "Проверьте принадлежность контуров лесничеству")
            uid = props.get("uid")
            if uid is not None:
                if str(uid) in seen:
                    raise HTTPException(400, "Повтор идентификатора контура")
                seen.add(str(uid))
            try:
                geom = feat["geometry"]
                if geom["type"] not in ("Polygon", "MultiPolygon"):
                    raise ValueError
                polygons = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
                for polygon in polygons:
                    for ring in polygon:
                        if len(ring) < 4 or ring[0] != ring[-1]:
                            raise ValueError
                        for x, y, *rest in ring:
                            if not (math.isfinite(x) and math.isfinite(y) and abs(x) <= 180 and abs(y) <= 90):
                                raise ValueError
                poly = shape(geom)
                if poly.is_empty or not poly.is_valid or poly.area <= 0:
                    raise ValueError
            except Exception as exc:
                raise HTTPException(400, "Нужны корректные полигоны WGS84") from exc
    return targets


def replace(conn, body, catalog):
    targets = validate(body, catalog)
    key = str(body.operation_id)
    digest = hashlib.sha256(json.dumps(body.model_dump(mode="json"), sort_keys=True,
                                       allow_nan=False).encode()).hexdigest()
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        current = state(conn)["revision"]
        prior = conn.execute("SELECT digest,receipt FROM qgis_receipts WHERE operation_id=?", (key,)).fetchone()
        if prior:
            if prior[0] != digest or current != json.loads(prior[1])["revision"]:
                raise HTTPException(409, "Номер операции занят или версия уже сменилась")
            return {**json.loads(prior[1]), "replayed": True}
        if body.revision != current:
            raise HTTPException(409, "Слои уже изменились. Обновите данные перед повтором")
        previous, published = {}, {}
        for num, name in targets.items():
            args = (*LAYERS, name)
            where = " WHERE layer_name IN (?,?) AND lesnichestvo=?"
            previous[name] = conn.execute("SELECT * FROM imported_map_layer" + where, args).fetchall()
            result = map_import.insert_batch(conn, LAYERS[0], name, body.groups[num])
            conn.execute("DELETE FROM imported_map_layer" + where + " AND batch_id<>?",
                         (*args, result["batch_id"]))
            published[num] = result["created"]
        receipt = dict(operation_id=key, revision=uuid4().hex, published=published, replayed=False)
        conn.execute("INSERT OR REPLACE INTO qgis_revision VALUES(1,?,?)",
                     (receipt["revision"], json.dumps(previous)))
        conn.execute("INSERT INTO qgis_receipts VALUES(?,?,?)", (key, digest, json.dumps(receipt)))
        return receipt


def restore(conn, revision):
    """Отменить только последнюю публикацию. Повтор старой команды не меняет слой."""
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if state(conn)["revision"] != revision:
            raise HTTPException(409, "Версия изменилась")
        row = conn.execute("SELECT previous FROM qgis_revision WHERE singleton=1").fetchone()
        if not row or not row[0]:
            raise HTTPException(409, "Нет снимка для возврата")
        for name, rows in json.loads(row[0]).items():
            conn.execute("DELETE FROM imported_map_layer WHERE layer_name IN (?,?) AND lesnichestvo=?",
                         (*LAYERS, name))
            if rows:
                marks = ",".join("?" for _ in rows[0])
                conn.executemany(f"INSERT INTO imported_map_layer VALUES({marks})", rows)
        conn.execute("UPDATE qgis_revision SET previous=NULL,revision=?", (uuid4().hex,))
        return state(conn)
