# -*- coding: utf-8 -*-
"""╨з╤В╨╡╨╜╨╕╨╡ Word-╤Д╨░╨╣╨╗╨╛╨▓ ┬л╨║╨░╨║ ╨╡╤Б╤В╤М┬╗: .docx ╨╕ ╤Б╤В╨░╤А╤Л╨╣ .doc (Word 97тАУ2003) ╨▒╨╡╨╖
Word ╨╕ LibreOffice ╨╜╨░ ╤Б╨╡╤А╨▓╨╡╤А╨╡.

╨Э╤Г╨╢╨╜╨╛ ╨┤╨╗╤П ╨╖╨░╨│╤А╤Г╨╖╨║╨╕ ╨┐╤А╨╛╨╡╨║╤В╨╛╨▓ ╨╗╨╡╤Б╨╜╤Л╤Е ╨║╤Г╨╗╤М╤В╤Г╤А ╨╕╨╖ ╨Р╨а╨Ь ╨Ы╨Т (app/lk_proekt.py):
╨Р╨а╨Ь ╤Б╨╛╤Е╤А╨░╨╜╤П╨╡╤В ╨┐╤А╨╛╨╡╨║╤В╤Л ╨▓ .doc. ╨а╨░╨╖╨▒╨╛╤А╤Г ╤Д╨╛╤А╨╝╤Л ╨▓╨░╨╢╨╡╨╜ ╤В╨╛╨╗╤М╨║╨╛ ╨┐╨╛╤А╤П╨┤╨╛╨║ ╤В╨╡╨║╤Б╤В╨░ тАФ
╨░╨▒╨╖╨░╤Ж╤Л ╨╕ ╤П╤З╨╡╨╣╨║╨╕ ╤В╨░╨▒╨╗╨╕╤Ж ╨┐╨╛╨┤╤А╤П╨┤, тАФ ╨┐╨╛╤Н╤В╨╛╨╝╤Г ╨╛╨▒╨░ ╤Д╨╛╤А╨╝╨░╤В╨░ ╤Б╨▓╨╛╨┤╤П╤В╤Б╤П ╨║ ╨╛╨┤╨╜╨╛╨╝╤Г
╤Б╨┐╨╕╤Б╨║╤Г ┬л╨║╤Г╤Б╨║╨╛╨▓┬╗ (chunks): ╨║╨░╨╢╨┤╤Л╨╣ ╨░╨▒╨╖╨░╤Ж ╨▓╨╜╨╡ ╤В╨░╨▒╨╗╨╕╤Ж╤Л ╨╕ ╨║╨░╨╢╨┤╨░╤П ╤П╤З╨╡╨╣╨║╨░ ╤В╨░╨▒╨╗╨╕╤Ж╤Л тАФ
╨╛╤В╨┤╨╡╨╗╤М╨╜╨░╤П ╤Б╤В╤А╨╛╨║╨░, ╨▓ ╨┐╨╛╤А╤П╨┤╨║╨╡ ╨┤╨╛╨║╤Г╨╝╨╡╨╜╤В╨░. ╨Я╨╗╤О╤Б ╨║╨░╤А╤В╨╕╨╜╨║╨╕ (╨┐╨╗╨░╨╜ ╤Г╤З╨░╤Б╤В╨║╨░).

.doc ╤З╨╕╤В╨░╨╡╤В╤Б╤П ╨╜╨░╨┐╤А╤П╨╝╤Г╤О: ╨║╨╛╨╜╤В╨╡╨╣╨╜╨╡╤А OLE (Compound File) тЖТ ╨┐╨╛╤В╨╛╨║ WordDocument тЖТ
╤В╨░╨▒╨╗╨╕╤Ж╨░ ╨║╤Г╤Б╨║╨╛╨▓ ╤В╨╡╨║╤Б╤В╨░ (piece table, CLX) тЖТ ╤В╨╡╨║╤Б╤В. ╨п╤З╨╡╨╣╨║╨░ ╤В╨░╨▒╨╗╨╕╤Ж╤Л ╨▓ .doc
╨╖╨░╨║╨░╨╜╤З╨╕╨▓╨░╨╡╤В╤Б╤П ╤Б╨╕╨╝╨▓╨╛╨╗╨╛╨╝ \\x07, ╨░╨▒╨╖╨░╤Ж тАФ \\r. ╨Ъ╨░╤А╤В╨╕╨╜╨║╨╕ ╨▓╤Л╨╜╨╕╨╝╨░╤О╤В╤Б╤П ╨╕╨╖ ╨┐╨╛╤В╨╛╨║╨░ Data
╨┐╨╛ ╤Б╨╕╨│╨╜╨░╤В╤Г╤А╨░╨╝ PNG/JPEG.
"""
import io
import re
import struct
import zipfile
from typing import Dict, List, Optional, Tuple


class WordError(Exception):
    """╨Ю╤И╨╕╨▒╨║╨░, ╨┐╨╛╨╜╤П╤В╨╜╨░╤П ╤З╨╡╨╗╨╛╨▓╨╡╨║╤Г."""


# --------------------------------------------------------------------------- #
#   Compound File (OLE2) тАФ ╨╝╨╕╨╜╨╕╨╝╨░╨╗╤М╨╜╤Л╨╣ ╤З╨╕╤В╨░╤В╨╡╨╗╤М ╨┐╨╛╤В╨╛╨║╨╛╨▓
# --------------------------------------------------------------------------- #
_OLE_SIG = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_FREE, _ENDCHAIN = 0xFFFFFFFF, 0xFFFFFFFE


def _ole_streams(data: bytes) -> Dict[str, bytes]:
    if data[:8] != _OLE_SIG:
        raise WordError("╨н╤В╨╛ ╨╜╨╡ ╤Д╨░╨╣╨╗ Word 97тАУ2003 (.doc)")
    ssz = 1 << struct.unpack_from("<H", data, 0x1E)[0]
    mssz = 1 << struct.unpack_from("<H", data, 0x20)[0]
    n_fat = struct.unpack_from("<I", data, 0x2C)[0]
    dir_start = struct.unpack_from("<I", data, 0x30)[0]
    cutoff = struct.unpack_from("<I", data, 0x38)[0]
    minifat_start, n_minifat = struct.unpack_from("<II", data, 0x3C)
    difat_start, n_difat = struct.unpack_from("<II", data, 0x44)

    def sector(i: int) -> bytes:
        off = (i + 1) * ssz
        return data[off:off + ssz]

    difat = list(struct.unpack_from("<109I", data, 0x4C))
    s = difat_start
    for _ in range(n_difat):
        if s in (_FREE, _ENDCHAIN):
            break
        blk = struct.unpack("<%dI" % (ssz // 4), sector(s))
        difat.extend(blk[:-1])
        s = blk[-1]
    fat: List[int] = []
    for fs in difat[:n_fat]:
        if fs in (_FREE, _ENDCHAIN):
            continue
        fat.extend(struct.unpack("<%dI" % (ssz // 4), sector(fs)))

    def chain(start: int, table: List[int], limit: int) -> List[int]:
        out, s, seen = [], start, set()
        while s not in (_FREE, _ENDCHAIN) and s < len(table) and s not in seen and len(out) < limit:
            seen.add(s)
            out.append(s)
            s = table[s]
        return out

    big_limit = len(data) // ssz + 2
    dir_bytes = b"".join(sector(x) for x in chain(dir_start, fat, big_limit))
    entries = []
    for off in range(0, len(dir_bytes) - 127, 128):
        e = dir_bytes[off:off + 128]
        nlen = struct.unpack_from("<H", e, 0x40)[0]
        name = e[:max(0, nlen - 2)].decode("utf-16-le", "replace")
        typ = e[0x42]
        start = struct.unpack_from("<I", e, 0x74)[0]
        size = struct.unpack_from("<I", e, 0x78)[0]
        entries.append((name, typ, start, size))
    if not entries:
        raise WordError("╨д╨░╨╣╨╗ .doc ╨┐╨╛╨▓╤А╨╡╨╢╨┤╤С╨╜: ╨╜╨╡╤В ╨║╨░╤В╨░╨╗╨╛╨│╨░")
    root = entries[0]
    ministream = b"".join(sector(x) for x in chain(root[2], fat, big_limit))
    minifat: List[int] = []
    for x in chain(minifat_start, fat, big_limit)[:max(n_minifat, 0) or big_limit]:
        minifat.extend(struct.unpack("<%dI" % (ssz // 4), sector(x)))

    out: Dict[str, bytes] = {}
    for name, typ, start, size in entries[1:]:
        if typ != 2:  # ╤В╨╛╨╗╤М╨║╨╛ ╨┐╨╛╤В╨╛╨║╨╕
            continue
        if size < cutoff:
            blob = b"".join(ministream[m * mssz:(m + 1) * mssz]
                            for m in chain(start, minifat, len(minifat) + 1))
        else:
            blob = b"".join(sector(x) for x in chain(start, fat, big_limit))
        out[name] = blob[:size]
    return out


# --------------------------------------------------------------------------- #
#   .doc тЖТ ╤В╨╡╨║╤Б╤В
# --------------------------------------------------------------------------- #
def _doc_text(streams: Dict[str, bytes]) -> str:
    wd = streams.get("WordDocument")
    if not wd or len(wd) < 0x1AA:
        raise WordError("╨Т ╤Д╨░╨╣╨╗╨╡ ╨╜╨╡╤В ╤В╨╡╨║╤Б╤В╨░ Word (╨┐╨╛╤В╨╛╨║ WordDocument)")
    if struct.unpack_from("<H", wd, 0)[0] != 0xA5EC:
        raise WordError("╨д╨░╨╣╨╗ ╨╜╨╡ ╨┐╨╛╤Е╨╛╨╢ ╨╜╨░ ╨┤╨╛╨║╤Г╨╝╨╡╨╜╤В Word")
    flags = struct.unpack_from("<H", wd, 0x0A)[0]
    if flags & 0x0100:
        raise WordError("╨д╨░╨╣╨╗ ╨╖╨░╤Й╨╕╤Й╤С╨╜ ╨┐╨░╤А╨╛╨╗╨╡╨╝ тАФ ╤Б╨╜╨╕╨╝╨╕╤В╨╡ ╨╖╨░╤Й╨╕╤В╤Г ╨╕ ╤Б╨╛╤Е╤А╨░╨╜╨╕╤В╨╡ ╨╖╨░╨╜╨╛╨▓╨╛")
    table = streams.get("1Table" if flags & 0x0200 else "0Table")
    if table is None:
        raise WordError("╨д╨░╨╣╨╗ .doc ╨┐╨╛╨▓╤А╨╡╨╢╨┤╤С╨╜: ╨╜╨╡╤В ╤В╨░╨▒╨╗╨╕╤Ж╤Л ╤В╨╡╨║╤Б╤В╨░")
    fc_clx, lcb_clx = struct.unpack_from("<II", wd, 0x1A2)
    clx = table[fc_clx:fc_clx + lcb_clx]
    i = 0
    while i < len(clx) and clx[i] == 0x01:  # Prc тАФ ╨┐╤А╨╛╨┐╤Г╤Б╨║╨░╨╡╨╝
        cb = struct.unpack_from("<H", clx, i + 1)[0]
        i += 3 + cb
    if i >= len(clx) or clx[i] != 0x02:
        raise WordError("╨д╨░╨╣╨╗ .doc: ╨╜╨╡ ╨╜╨░╨╣╨┤╨╡╨╜╨░ ╤В╨░╨▒╨╗╨╕╤Ж╨░ ╨║╤Г╤Б╨║╨╛╨▓ ╤В╨╡╨║╤Б╤В╨░")
    lcb = struct.unpack_from("<I", clx, i + 1)[0]
    plc = clx[i + 5:i + 5 + lcb]
    n = (lcb - 4) // 12
    cps = struct.unpack_from("<%dI" % (n + 1), plc, 0)
    parts = []
    for k in range(n):
        pcd = plc[4 * (n + 1) + 8 * k:4 * (n + 1) + 8 * (k + 1)]
        fc = struct.unpack_from("<I", pcd, 2)[0]
        ln = cps[k + 1] - cps[k]
        if fc & 0x40000000:
            off = (fc & 0x3FFFFFFF) // 2
            parts.append(wd[off:off + ln].decode("cp1252", "replace"))
        else:
            parts.append(wd[fc:fc + 2 * ln].decode("utf-16-le", "replace"))
    return "".join(parts)


def _ubrat_polya(t: str) -> str:
    """╨Я╨╛╨╗╤П Word: \\x13 ╨║╨╛╨┤ \\x14 ╤А╨╡╨╖╤Г╨╗╤М╤В╨░╤В \\x15 тЖТ ╤А╨╡╨╖╤Г╨╗╤М╤В╨░╤В."""
    out, stek = [], []  # stek: True тАФ ╤Б╨╡╨╣╤З╨░╤Б ╨╕╨┤╤С╤В ╨║╨╛╨┤ ╨┐╨╛╨╗╤П (╨╜╨╡ ╨┐╨╡╤З╨░╤В╨░╨╡╨╝)
    for ch in t:
        if ch == "\x13":
            stek.append(True)
        elif ch == "\x14":
            if stek:
                stek[-1] = False
        elif ch == "\x15":
            if stek:
                stek.pop()
        elif not any(stek):
            out.append(ch)
    return "".join(out)


def _kartinki_iz(blob: bytes) -> List[Tuple[str, bytes]]:
    out = []
    pos = 0
    while True:
        i = blob.find(b"\x89PNG\r\n\x1a\n", pos)
        if i < 0:
            break
        j = blob.find(b"IEND", i)
        if j < 0:
            break
        out.append(("png", blob[i:j + 8]))
        pos = j + 8
    pos = 0
    while True:
        i = blob.find(b"\xff\xd8\xff", pos)
        if i < 0:
            break
        j = blob.find(b"\xff\xd9", i + 3)
        if j < 0:
            break
        out.append(("jpg", blob[i:j + 2]))
        pos = j + 2
    return out


def _chunks_iz_teksta(t: str) -> List[str]:
    t = _ubrat_polya(t)
    t = t.replace("\x0b", " ").replace("\x0c", "\r").replace("\x01", "").replace("\x08", "")
    kuski = re.split(r"[\r\x07]", t)
    return [_chist(k) for k in kuski]


def _chist(s: str) -> str:
    s = s.replace("\xa0", " ").replace("\t", " ")
    s = "".join(ch for ch in s if ch >= " ")
    return re.sub(r"\s+", " ", s).strip()


def prochitat_doc(data: bytes) -> dict:
    streams = _ole_streams(data)
    text = _doc_text(streams)
    kartinki = []
    for name in ("Data", "WordDocument"):
        if streams.get(name):
            kartinki = _kartinki_iz(streams[name])
            if kartinki:
                break
    return {"chunks": _chunks_iz_teksta(text), "kartinki": kartinki}


# --------------------------------------------------------------------------- #
#   .docx тЖТ ╤В╨╡ ╨╢╨╡ ╨║╤Г╤Б╨║╨╕
# --------------------------------------------------------------------------- #
def prochitat_docx(data: bytes) -> dict:
    try:
        import docx  # python-docx
        from docx.oxml.ns import qn
        d = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise WordError(f"╨Э╨╡ ╤Г╨┤╨░╨╗╨╛╤Б╤М ╨╛╤В╨║╤А╤Л╤В╤М .docx: {exc}")
    chunks: List[str] = []

    def txt(el) -> str:
        parts = []
        for x in el.iter():
            if x.tag == qn("w:t"):
                parts.append(x.text or "")
            elif x.tag in (qn("w:br"), qn("w:tab")):
                parts.append(" ")
        return _chist("".join(parts))

    def walk(parent):
        for el in parent.iterchildren():
            if el.tag == qn("w:p"):
                chunks.append(txt(el))
            elif el.tag == qn("w:tbl"):
                for tr in el.iterchildren(qn("w:tr")):
                    for tc in tr.iterchildren(qn("w:tc")):
                        paras = [txt(p) for p in tc.iterchildren(qn("w:p"))]
                        chunks.append(_chist(" ".join(p for p in paras if p)))
                        for vlozh in tc.iterchildren(qn("w:tbl")):
                            walk_tbl(vlozh)
            elif el.tag == qn("w:sdt"):
                c = el.find(qn("w:sdtContent"))
                if c is not None:
                    walk(c)

    def walk_tbl(tbl):
        for tr in tbl.iterchildren(qn("w:tr")):
            for tc in tr.iterchildren(qn("w:tc")):
                chunks.append(txt(tc))

    walk(d.element.body)
    kartinki = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in sorted(z.namelist()):
            if n.startswith("word/media/"):
                ext = n.rsplit(".", 1)[-1].lower()
                if ext in ("png", "jpg", "jpeg", "gif", "bmp", "emf", "wmf"):
                    kartinki.append(("jpg" if ext == "jpeg" else ext, z.read(n)))
    return {"chunks": chunks, "kartinki": kartinki}


def prochitat(data: bytes, filename: str = "") -> dict:
    """{"chunks": [str, ...], "kartinki": [(ext, bytes), ...]} тАФ ╨┐╨╛ ╤Б╨╛╨┤╨╡╤А╨╢╨╕╨╝╨╛╨╝╤Г,
    ╨░ ╨╜╨╡ ╨┐╨╛ ╤А╨░╤Б╤И╨╕╤А╨╡╨╜╨╕╤О (╨Р╨а╨Ь ╨╕╨╜╨╛╨│╨┤╨░ ╨┐╨╕╤И╨╡╤В .doc, ╨░ ╨▓╨╜╤Г╤В╤А╨╕ .docx, ╨╕ ╨╜╨░╨╛╨▒╨╛╤А╨╛╤В)."""
    if data[:8] == _OLE_SIG:
        return prochitat_doc(data)
    if data[:2] == b"PK":
        return prochitat_docx(data)
    if data[:5] == b"{\\rtf":
        raise WordError(f"{filename or '╨д╨░╨╣╨╗'}: ╤Н╤В╨╛ RTF тАФ ╨╛╤В╨║╤А╨╛╨╣╤В╨╡ ╨▓ Word ╨╕ ╤Б╨╛╤Е╤А╨░╨╜╨╕╤В╨╡ ╨║╨░╨║ .doc ╨╕╨╗╨╕ .docx")
    raise WordError(f"{filename or '╨д╨░╨╣╨╗'}: ╨╜╨╡ Word-╨┤╨╛╨║╤Г╨╝╨╡╨╜╤В (.doc/.docx)")
