"""Заявления на отсрочку. Выдача файла не продлевает сроки билетов."""
import hashlib
import io
import json
from copy import copy
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from fastapi import Depends, HTTPException, Response
from openpyxl import load_workbook
from pydantic import BaseModel, Field

from app import etap, kniga_lvlr, vidy
from app.auth import require_permission
from app.database import get_conn
from app.routers.otsrochka import router, _d, _ru, legacy_db, raskhod_v2

ACCESS = Depends(require_permission("inspection.edit"))
GROUPS = {"бюджет": "БТ", "хозрасчет": "ХТ"}
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()


def norm(value):
    return " ".join(str(value or "").casefold().replace("ё", "е").split())


def number(value):
    try:
        v = Decimal(str(value).strip().replace(",", "."))
        if v.is_finite() and 0 <= v < 10**10:
            return v
    except InvalidOperation:
        pass
    return None


def volumes(item, balance):
    # В старом балансе отсутствующие лимиты заполняются нулями.
    # Сначала проверяем первичные данные МДО.
    raw = raskhod_v2._item_poroda_volumes(item)
    species = [v for k, v in raw.items() if k != "Итого по лесосеке" and v]
    limits, rest = [], []
    for codes, fields in [(("KR","SR","ML"), ("krupnaya","srednyaya","melkaya")),
                          (("DROVA",), ("drovyanaya",)), (("HVOROST",), ())]:
        entries = [v[k] for v in balance.values() for k in codes if k in v]
        missing = fields and (not species or any(number(v.get(k)) is None for v in species for k in fields))
        direct = [number(v.get("delovaya_itogo")) for v in species]
        subtotal = sum(direct) if codes[0]=="KR" and direct and None not in direct else None
        if (missing and subtotal is None) or not entries or any(number(e.get("limit")) is None for e in entries):
            limits.append(None)
            rest.append(None)
            continue
        limit = sum(number(e["limit"]) for e in entries)
        if subtotal is not None:
            limit = subtotal
        used = sum(max(Decimal(str(e.get("fakt") or 0)), Decimal(str(e.get("fakt_egais") or 0))) for e in entries)
        for target, value in [(limits, limit), (rest, max(0, limit-used))]:
            target.append(float(Decimal(value).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)))
    return limits, rest


class Settings(BaseModel):
    org: str = Field(max_length=200)
    forest: str = Field(max_length=150)
    director: str = Field(max_length=100)
    forester: str = Field(max_length=100)


def profile(conn):
    office = legacy_db.get_app_login(conn) or {}
    forest = kniga_lvlr.nazvanie_lesnichestva(office.get("lesnichestvo"))
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='request_profile'").fetchone():
        row = conn.execute("SELECT org, forest, director, forester FROM request_profile WHERE id=1").fetchone()
        if row:
            return dict(zip(("org","forest","director","forester"),row))
    # Первичное заполнение. Сохранённые реквизиты независимы от книги.
    defaults = {}
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='kniga_lvlr_nastroyki'").fetchone():
        for k,v in conn.execute("SELECT klyuch,znachenie FROM kniga_lvlr_nastroyki WHERE klyuch IN ('nazvanie_leshoza','nazvanie_lesnichestva')"):
            try:
                val = json.loads(v)
                if isinstance(val,str):
                    defaults[k] = val.strip()
            except (TypeError,ValueError):
                pass
    return dict(org=defaults.get("nazvanie_leshoza",""),
                forest=forest or defaults.get("nazvanie_lesnichestva",""),
                forester=office.get("fio") or "", director="")


def choices(conn):
    own=norm(kniga_lvlr.nazvanie_lesnichestva((legacy_db.get_app_login(conn) or {}).get("lesnichestvo")))
    pairs=set()
    for org,forest in conn.execute("SELECT DISTINCT lesxoz,lesnichestvo FROM delyanka_item WHERE trim(lesxoz)<>'' AND trim(lesnichestvo)<>''"):
        forest=kniga_lvlr.nazvanie_lesnichestva(forest)
        if forest and (not own or norm(forest)==own):
            pairs.add((org.strip(),forest))
    return sorted(pairs)


@router.get('/requests/settings')
def settings(conn=Depends(get_conn),user=ACCESS):
    current=profile(conn)
    admin=user['role']=='admin'
    pairs=choices(conn) if admin else []
    if not current['org'] and len(pairs)==1:
        current['org'],current['forest']=pairs[0]
    return dict(values=current, choices=pairs, admin=admin)


@router.put('/requests/settings')
def save_settings(body:Settings,conn=Depends(get_conn),user=ACCESS):
    values={k:v.strip() for k,v in body.model_dump().items()}
    if any(not v or any(ord(ch)<32 for ch in v) for v in values.values()):
        raise HTTPException(422,"Заполните все четыре поля без переносов строк.")
    current=profile(conn)
    pair=(values['org'],values['forest'])
    if user['role']!='admin' and pair!=(current['org'],current['forest']):
        raise HTTPException(403,"Лесхоз и лесничество задаёт администратор.")
    if pair not in choices(conn):
        raise HTTPException(422,"Выберите лесхоз и лесничество из списка делянок.")
    conn.execute("""CREATE TABLE IF NOT EXISTS request_profile(
        id INTEGER PRIMARY KEY CHECK(id=1),org TEXT NOT NULL,forest TEXT NOT NULL,
        director TEXT NOT NULL,forester TEXT NOT NULL)""")
    conn.execute("""INSERT INTO request_profile VALUES(1,:org,:forest,:director,:forester)
        ON CONFLICT(id) DO UPDATE SET org=:org,forest=:forest,director=:director,forester=:forester""",values)
    conn.commit()
    return values


def catalog(conn):
    current=profile(conn)
    office=legacy_db.get_app_login(conn) or {}
    forest=kniga_lvlr.nazvanie_lesnichestva(current['forest'])
    org=current['org']
    if not forest or not org:
        raise HTTPException(409, "Откройте «Настройки заявления» и выберите лесхоз и лесничество.")
    own = norm(kniga_lvlr.nazvanie_lesnichestva(office.get("lesnichestvo")))
    if own and norm(forest) != own:
        raise HTTPException(409, "Проверьте лесничество в настройках заявления и профиле лесничего.")
    cur = conn.execute("""SELECT id,status,nazvanie,hoz_sekciya,nomer_lesorubochnogo_bileta AS ticket,
        data_lesorubochnogo_bileta AS issued,srok_okonchaniya_zagotovki AS harvest,
        srok_okonchaniya_vyvozki AS transport FROM delyanka WHERE status='активна' AND coalesce(kniga_lvlr_mesto,'')!='chuzhaya' ORDER BY id""")
    plots = [dict(zip([c[0] for c in cur.description], row)) for row in cur]
    items = raskhod_v2.get_delyanka_items_batch(conn, [p["id"] for p in plots])
    def allowed(row):
        return norm(row["lesxoz"]) == norm(org) and norm(kniga_lvlr.nazvanie_lesnichestva(row["lesnichestvo"])) == norm(forest)
    selected = [p for p in plots if items.get(p["id"]) and all(map(allowed, items[p["id"]]))]
    stages = etap.etapy(conn, selected)
    history = {}
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='delyanka_otsrochka'").fetchone():
        history = dict(conn.execute("SELECT delyanka_id,count(*) FROM delyanka_otsrochka GROUP BY delyanka_id"))
    excluded=len(plots)-len(selected)
    selected = [p for p in selected if stages[p["id"]]["kod"] != "osvid"]
    entries = [i for p in selected for i in items[p["id"]]]
    balances = raskhod_v2.compute_balance_batch(conn, entries)
    snapshot, _ = raskhod_v2.load_egais_snapshot(conn)
    legacy = {k:v for k,v in (snapshot or {}).items() if "item_id" not in v}
    for p in selected:
        did = p["id"]
        p.update(group=GROUPS.get(norm(p["hoz_sekciya"])), previous=history.get(did,0), lines=[])
        p["issued"] = _ru(p["issued"])
        for k in ("harvest","transport"):
            p[k] = _ru(p[k])
        p["warnings"] = [title for key,title in (("ticket","номер билета"),("issued","дата билета"),
                          ("harvest","срок заготовки"),("transport","срок вывозки")) if not p.get(key)]
        if stages[did]["kod"] == "dorublena":
            p["warnings"].append("площадь пройдена, проверьте необходимость вывозки")
        for item in sorted(items[did],key=lambda x:x["id"]):
            limits, rest = volumes(item, balances.get(item["id"],{}))
            if raskhod_v2.find_egais_entry_for_item(legacy,item):
                rest[:2] = [None,None]
                p["warnings"].append("ЕГАИС без привязки к лесосеке")
            area = number(item["ploshad"])
            line = dict(item=item["id"], q=item["kvartal"], v=item["vydel"], cut=item["lesoseka_nomer"],
                        area=float(area) if area is not None else None,
                        kind=item["vid_rubki_kod"] or vidy.vid_rubki_info(None,item["mdo_raw_json"])["vid_rubki_kod"],
                        limits=limits, rest=rest)
            p["lines"].append(line)
            absent = [label for key,label in [('q','квартал'),('v','выдел'),('cut','лесосека'),('area','площадь'),('kind','вид рубки')] if not line[key]]
            absent += [label for label,v in zip(['деловая','дрова','хворост'],limits) if v is None]
            if absent:
                p["warnings"].append(f"Строка {len(p['lines'])} — нет данных: "+", ".join(absent))
    return dict(org=org,forest=forest,forester=current["forester"],director=current["director"],plots=selected,
                excluded=excluded)


class Request(BaseModel):
    ids: list[int] = Field(min_length=1,max_length=2000)
    issued: date
    until: date
    other: date | None = None
    director: str = Field(min_length=1,max_length=100)
    forester: str = Field(min_length=1,max_length=100)
    fingerprint: str


def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()


def write(ws, address, value):
    ws[address] = value
    if isinstance(value,str):
        ws[address].data_type = "s"


def render(data, plots, body):
    book = load_workbook(Path(__file__).parent/"shablony"/"otsrochki.xlsx")
    for ws in book:
        budget = ws.title == "БТ"
        end = body.until if budget else body.other or body.until
        rows = [(p,l) for p in plots if p["group"] == ws.title for l in p["lines"]]
        old_total = 11 if budget else 12
        total = 10+max(1,len(rows))
        shift = total-old_total
        merges = [copy(m) for m in ws.merged_cells.ranges if m.min_row>=old_total]
        for m in merges:
            ws.unmerge_cells(str(m))
        footer = [[(copy(c._style),c.value) for c in row] for row in ws.iter_rows(min_row=old_total,max_row=old_total+7,max_col=15)]
        height = ws.row_dimensions[old_total+7].height
        ws.delete_rows(11,ws.max_row)
        ws.row_dimensions[old_total+7].height=None
        ws.row_dimensions[total+7].height=height
        for j,row in enumerate(footer,total):
            for k,(style,v) in enumerate(row,1):
                ws.cell(j,k,v)._style=style
        for m in merges:
            m.shift(row_shift=shift)
            ws.merge_cells(str(m))
        for j,(p,line) in enumerate(rows,10):
            vals=[p["ticket"],_d(p["issued"]),line["q"],line["v"],line["area"],line["kind"],
                  *line["limits"],None,*line["rest"],None,end]
            for k,v in enumerate(vals,1):
                cell=ws.cell(j,k)
                cell._style=copy(ws.cell(10,k)._style)
                write(ws,cell.coordinate,v)
            for col,group in [('J',line['limits']),('N',line['rest'])]:
                if None not in group:
                    ws[f'{col}{j}']=round(sum(group),2)
            for col in 'BO':
                ws[f'{col}{j}'].number_format='dd.mm.yyyy'
            from openpyxl.comments import Comment
            if line["cut"]:
                ws[f'D{j}'].comment=Comment(f"Лесосека №{line['cut']}",'Лесовод')
        for col in 'GHIJKLMN':
            rng=f'{col}10:{col}{total-1}'
            if rows and all(ws[f'{col}{j}'].value is not None for j in range(10,total)):
                ws[f'{col}{total}']=f'=SUM({rng})'
        title="бюджет" if budget else "хозрасчёт"
        years=sorted({str(_d(p['issued']).year) for p,_ in rows if _d(p['issued'])})
        period=(' в '+', '.join(years)+(' году' if len(years)==1 else ' годах')) if years and all(p['issued'] for p,_ in rows) else ''
        org=data['org']
        text=(f'В соответствии со статьёй 71 Лесного кодекса Республики Беларусь прошу Вас предоставить отсрочку на заготовку и вывозку по следующим лесорубочным билетам, выписанным на {org}{period}, на срок до {end.day} {MONTHS[end.month-1]} {end.year} года, {title}.')
        for key,value in {'J1':'Директору '+org,'J2':body.director,'J3':'Лесничество — '+data['forest'],
                          'J4':body.forester,'A6':text if rows else f'Нет выбранных делянок — {title}.',
                          f'A{total+3}':body.issued,f'G{total+3}':f"Лесничий __________________ /{body.forester}/",
                          f'A{total+7}':f'Руководитель организации {org} ______________ /{body.director}/'}.items():
            write(ws,key,value)
        ws[f'A{total+3}'].number_format='dd.mm.yyyy'
        ws.row_dimensions[8].height=44
        ws.row_dimensions[9].height=28
        ws.row_dimensions[7].height=62
        ws.print_title_rows='8:9'
        ws.print_area=f'A1:O{total+7}'
    output=io.BytesIO()
    book.save(output)
    return output.getvalue()


@router.get('/requests/list')
def listing(conn=Depends(get_conn),user=ACCESS):
    data=catalog(conn)
    return {**data,"fingerprint":fingerprint(data)}


@router.post('/requests/export')
def export(body:Request,conn=Depends(get_conn),user=ACCESS):
    data=catalog(conn)
    if fingerprint(data)!=body.fingerprint:
        raise HTTPException(409,'Данные изменились. Откройте список повторно.')
    ids=set(body.ids)
    plots=[p for p in data['plots'] if p['id'] in ids]
    if len(plots)!=len(ids) or any(not p['group'] for p in plots):
        raise HTTPException(403,'Проверьте принадлежность делянок и хозсекцию.')
    if not body.director.strip() or not body.forester.strip() or min(body.until,body.other or body.until)<=body.issued:
        raise HTTPException(422,'Укажите подписантов и срок после даты заявления.')
    for p in plots:
        end=body.other if p['group']=='ХТ' and body.other else body.until
        if any(_d(p[k]) and end<=_d(p[k]) for k in ('harvest','transport')):
            raise HTTPException(422,f"Билет {p['ticket']} — срок должен быть позже действующих сроков.")
    binary=render(data,plots,body)
    details={**body.model_dump(mode='json'),'ids':sorted(ids),'user':user['login'],'plots':plots,'org':data['org'],'forest':data['forest']}
    details.pop('fingerprint')
    conn.execute("""CREATE TABLE IF NOT EXISTS otsrochka_requests(
        request_key TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, snapshot TEXT NOT NULL)""")
    conn.execute("INSERT OR IGNORE INTO otsrochka_requests(request_key,snapshot) VALUES (?,?)",
                 (fingerprint(details),json.dumps(details,ensure_ascii=False)))
    conn.commit()
    return Response(binary,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers={'Content-Disposition':'attachment; filename="otsrochki.xlsx"'})
