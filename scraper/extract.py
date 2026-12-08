"""Field extraction from announcement body text (surface info only).

Announcement bodies are flattened to one table cell / paragraph per line by
BeautifulSoup.  Most follow the national government-procurement template
(一、项目编号 … 三、中标（成交）信息 … 四、主要标的信息 … 九、联系方式), but layouts vary
by province, so every extractor is best-effort and returns None when unsure.
"""
from __future__ import annotations

import re

from .config import BRANDS, NON_FLOW_BRANDS

CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8,
          "九": 9, "十": 10}

COMPANY_RE = re.compile(
    r"[\u4e00-\u9fa5A-Za-z0-9（）()·\-&]{2,50}?(?:股份有限公司|有限责任公司|有限公司|公司|经营部|商行|器材厂)")
NOT_SUPPLIER = re.compile(r"交易中心|医院|大学|学院|管理局|财政局|采购|代理|招标|地址|联系|评审|序号|名称|生产厂")
UNIT = r"[（(]?\s*(万元|万|元)\s*[）)]?"
MONEY_RE = re.compile(r"(?<![0-9.])([0-9][0-9,，]*(?:\.[0-9]+)?)\s*" + UNIT)
YUAN_RE = re.compile(r"[¥￥]\s*([0-9][0-9,，]*(?:\.[0-9]+)?)")
TOTAL_RE = re.compile(r"(?:总价|合计|总金额|中标价|成交价|(?:中标|成交)\s*[（(]?(?:成交)?[）)]?\s*金额)[:：]?\s*([0-9][0-9,，]*(?:\.[0-9]+)?)\s*" + "(?:" + UNIT + ")?")
BARE_NUM_RE = re.compile(r"^([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?)$")

RESULT_START = re.compile(r"(?:中标|成交)\s*[（(]?(?:成交)?[）)]?\s*(?:信息|结果|供应商|候选人)|采购结果|评审结果|评标结果|中标人|成交人|结果信息")
RESULT_END = re.compile(r"主要标的信息|评审专家|评标委员会|代理服务收费|代理服务费|公告期限|其他补充事宜|对本次公告内容提出询问")
SUBJECT_START = re.compile(r"主要标的信息")
SUBJECT_END = re.compile(r"评审专家|评标委员会|代理服务收费|代理服务费|公告期限|其他补充事宜")
PKG_LINE = re.compile(r"^(?:(\d{1,2})|(?:采购包|合同包|标项|标段|分标|包)\s*([0-9]{1,2}|[一二三四五六七八九十]{1,2})[^\n]{0,40}|包组编号[:：]\s*0*(\d{1,3}))$")
PLACEHOLDER = re.compile(r"^(?:/|-|无|详见|见附件|按招标文件|按采购文件)|详见|见附件")


FRAGMENTS = {"¥", "￥", "（", "(", "）", ")", ".", "，", ",", "元", "万元", "元）", "元)", "：", ":"}


def _join_fragments(lines):
    """Re-join numbers/units that some sites split across many tiny spans."""
    out = []
    for l in lines:
        if out and (l in FRAGMENTS or l[0] in "）)" or re.match(r"^\.\d", l)
                    or out[-1][-1] in "¥￥."
                    or (out[-1][-1] in "（(" and not PKG_LINE.match(l))):
            out[-1] += l
        else:
            out.append(l)
    return out


def normalize(text: str) -> str:
    """Drop the page header and join 'label：' lines with their value on the next line."""
    if not text:
        return ""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for i, l in enumerate(lines[:10]):
        if l.startswith("原文链接"):
            lines = lines[i + 1:]
            break
    lines = _join_fragments(lines)
    out = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.endswith(("：", ":")) and i + 1 < len(lines) and not lines[i + 1].endswith(("：", ":")):
            out.append(l + lines[i + 1])
            i += 2
            continue
        out.append(l)
        i += 1
    return "\n".join(out)


def _first(patterns, text, flags=0):
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            v = m.group(1).strip(" ：:;；,，。\t")
            if v and not PLACEHOLDER.search(v):
                return v
    return None


def parse_money(num: str, unit: str | None) -> float | None:
    try:
        v = float(num.replace(",", "").replace("，", ""))
    except ValueError:
        return None
    if unit and unit.startswith("万"):
        v *= 10_000
    return v


def _cn_int(s: str) -> int | None:
    if s.isdigit():
        return int(s)
    if len(s) == 1:
        return CN_NUM.get(s)
    if s.startswith("十"):
        return 10 + CN_NUM.get(s[1:], 0)
    return None


def _section(text, start_re, end_re, max_len=5000):
    m = start_re.search(text)
    if not m:
        return ""
    rest = text[m.start():m.start() + max_len]
    e = end_re.search(rest, 6)
    return rest[:e.start()] if e else rest


def _chunks(section: str) -> list[tuple[int | None, str]]:
    """Split a section into (package/row number, text) chunks."""
    chunks, key, buf = [], None, []
    for line in section.split("\n"):
        m = PKG_LINE.match(line)
        if m:
            if buf:
                chunks.append((key, "\n".join(buf)))
            key = _cn_int(m.group(1) or m.group(2) or m.group(3))
            buf = [line]
        else:
            buf.append(line)
    if buf:
        chunks.append((key, "\n".join(buf)))
    return chunks


def is_failed(text: str) -> bool:
    return bool(re.search(r"废标理由[:：][^\n]{2,}|无（废标）|本项目废标|项目废标|予以废标|流标|终止(?:本次)?采购", text))


def extract_project_code(text):
    v = _first([r"(?:采购项目编号|项目编号|招标编号|采购编号|项目代码|招标项目编号)[:：]\s*([A-Za-z0-9\-_\[\]〔〕【】（）()#/.]+)"], text)
    if v:
        v = v.rstrip("（(【[〔").strip()
        if v.count("（") < v.count("）") or v.count("(") < v.count(")"):
            v = v.rstrip("）)")
        v = v.rstrip("【[")
    return v if v and len(v) >= 4 else None


ADDRESS_RE = re.compile(r"\d+号|路\d|街\d|大道|省.+市.+区")


def extract_buyer(text, title=""):
    v = _first([
        r"采购人信息\n?(?:名\s*称|采购人名称)[:：]\s*([^\n]+)",
        r"采购人(?:名称)?[:：]\s*([^\n]+)",
        r"采购单位(?:名称)?[:：]\s*([^\n]+)",
        r"招标人(?:名称)?[:：]\s*([^\n]+)",
    ], text)
    m = re.match(r"^(?:.{0,30}?关于)?(.{2,40}?(?:医院|中心|大学|学院|研究所|研究院|学校|实验室|保健院))", title or "")
    from_title = m.group(1) if m else None
    if v:
        v = re.split(r"\s|地址|联系|（盖章）", v)[0]
        if 2 <= len(v) <= 60 and not ADDRESS_RE.search(v) and not (v.endswith("公司") and from_title):
            return v
    return from_title


def extract_agency(text):
    v = _first([r"采购代理机构信息\n?名\s*称[:：]\s*([^\n]+)", r"(?:采购|招标)代理机构(?:名称)?[:：]\s*([^\n]+)"], text)
    return v.split()[0] if v else None


def extract_budget(text):
    m = re.search(r"(?:预算金额|采购预算|项目预算|最高限价|控制价)([^\n0-9]{0,20}?)([0-9][0-9,，]*(?:\.[0-9]+)?)\s*(万元|万|元)?", text)
    if not m:
        return None
    unit = m.group(3) or ("万元" if "万" in m.group(1) else "元")
    v = parse_money(m.group(2), unit)
    return v if v and 10_000 <= v <= 500_000_000 else None


def _companies(chunk, exclude):
    out = []
    for line in chunk.split("\n"):
        if re.search(r"不通过|偏离|废标|无效|未中标|未通过|不满足", line):
            continue
        line = re.sub(r"^.*?(?:供应商|中标人|成交人|单位)(?:名称)?[:：]", "", line)
        for cm in COMPANY_RE.finditer(line):
            name = cm.group(0).strip("（(：: ")
            if name not in out and name not in exclude and not NOT_SUPPLIER.search(name) and len(name) >= 5:
                out.append(name)
    return out


def _chunk_amount(chunk, unit_hdr):
    vals = [parse_money(m.group(1), m.group(2) or unit_hdr) for m in TOTAL_RE.finditer(chunk)]
    if not vals:
        vals = [parse_money(m.group(1), "元") for m in YUAN_RE.finditer(chunk)]
    if not vals:
        vals = [parse_money(m.group(1), m.group(2)) for m in MONEY_RE.finditer(chunk)]
    if not vals and unit_hdr:
        for line in chunk.split("\n"):
            bm = BARE_NUM_RE.match(line)
            if bm and ("." in line or "," in line or len(line) >= 4):
                vals = [parse_money(bm.group(1), unit_hdr)]
                break
    vals = [v for v in vals if v and 5_000 <= v <= 200_000_000]
    return max(vals) if vals else None


def _flow_packages(text) -> set[int]:
    sub = _section(text, SUBJECT_START, SUBJECT_END, 6000)
    return {k for k, c in _chunks(sub) if k is not None and "流式" in c}


def extract_award(text, buyer=None, agency=None):
    """Return dict(winners, award_amount, amount_note) for a result announcement."""
    exclude = {buyer, agency}
    sec = _section(text, RESULT_START, RESULT_END)
    hdr = re.search(r"(?:金额|价格|报价|总价)\s*[（(](万元|元)[）)]", sec)
    unit_hdr = hdr.group(1) if hdr else None

    labeled = []
    for m in re.finditer(r"(?:中标|成交|第一中标候选|第一成交候选)(?:供应商|人|单位|候选人)(?:名称)?[:：]\s*([^\n]+)", text):
        labeled += [c for c in _companies(m.group(1), exclude) if c not in labeled]

    chunks = [(k, c) for k, c in _chunks(sec)]
    per = [(k, c, _chunk_amount(c, unit_hdr)) for k, c in chunks]
    with_amt = [(k, c, a) for k, c, a in per if a]
    note = None
    if len(with_amt) > 1:
        flow = _flow_packages(text)
        chosen = [x for x in with_amt if x[0] in flow] if flow else []
        if chosen and len(chosen) < len(with_amt):
            with_amt, note = chosen, "flow-package"
        else:
            note = "sum-of-packages"
    amounts = list(dict.fromkeys(a for _, _, a in with_amt))
    amount = sum(amounts) if amounts else None
    if amount is None:
        # labelled amount anywhere ("中标金额：xx万元")
        m = re.search(r"(?:中标|成交)\s*[（(]?(?:成交)?[）)]?\s*(?:金额|价格|价|总价)([^\n0-9]{0,20}?)([0-9][0-9,，]*(?:\.[0-9]+)?)\s*" + "(?:" + UNIT + ")?", text)
        if m:
            label = m.group(1)
            unit = m.group(3) or ("万元" if re.search(r"[（(]万元|万元[）)]?\s*[:：]?\s*$", label) else "元")
            v = parse_money(m.group(2), unit)
            if v and 5_000 <= v <= 200_000_000:
                amount, note = v, None
    if len(amounts) == 1 and note == "sum-of-packages":
        note = None

    winners = []
    src_chunks = [c for _, c, _ in with_amt] if note == "flow-package" else [c for _, c in chunks]
    for c in src_chunks:
        winners += [w for w in _companies(c, exclude) if w not in winners]
    if note == "flow-package":
        winners = winners or labeled
    else:
        winners = labeled or winners
    return {"winners": winners[:5], "award_amount": amount, "amount_note": note}



def _subject_rows(text):
    """Parse '主要标的信息' tables flattened one cell per line into dicts keyed by header."""
    lines = text.split("\n")
    rows = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("品牌") and len(lines[i]) <= 8:
            s = i
            while s > 0 and len(lines[s - 1]) <= 12 and not re.search(r"[：:]|合同包|采购包|\d", lines[s - 1]):
                s -= 1
            header = lines[s:i + 1]
            if s > 0 and lines[s - 1].endswith("序号"):
                header = ["序号"] + header
            e = i
            while e + 1 < len(lines) and len(lines[e + 1]) <= 12 and re.match(r"^(规格|型号|数量|单价|总价|金额|服务|货物|标的|备注|单位|产地|制造商|生产厂)", lines[e + 1]):
                e += 1
                header.append(lines[e])
            n = len(header)
            j = e + 1
            while j + n <= len(lines) and n >= 2:
                cells = lines[j:j + n]
                if any(re.match(r"^(合同包|采购包|[一二三四五六七八九十]、|评审专家|品目编号|货物类|服务类|工程类)", c) for c in cells):
                    break
                rows.append(dict(zip(header, cells)))
                j += n
            i = j
        else:
            i += 1
    return rows


def _brand_hits(snippet):
    hits = []
    for brand, pats in BRANDS.items():
        for p in pats:
            if re.search(p, snippet, 0 if p.startswith(r"\b") else re.I):
                hits.append(brand)
                break
    return hits


def _flow_part(cell: str) -> str:
    """'流式细胞仪：棱镜泰克； 灭菌器：致微' -> '棱镜泰克'."""
    m = re.search(r"流式[^：:；;]{0,10}[：:]\s*([^；;，,\n]+)", cell)
    return m.group(1).strip() if m else cell.strip()


def extract_brand_model(text):
    """Return (brands, models) for flow-cytometer items."""
    brands, models = [], []
    rows = _subject_rows(text)
    flow_rows = [r for r in rows if any("流式" in v for v in r.values())] or (rows if len(rows) == 1 else [])
    for r in flow_rows:
        b = _flow_part(next((v for k, v in r.items() if k.startswith(("品牌", "制造商", "生产厂"))), ""))
        m = _flow_part(next((v for k, v in r.items() if k.startswith(("规格", "型号"))), ""))
        hits = _brand_hits(b) or _brand_hits(m)
        if hits:
            brands.extend(hits)
        elif b and not PLACEHOLDER.search(b) and len(b) <= 15 and not re.fullmatch(r"[\d.,]+", b):
            brands.append(b)
        if m and not PLACEHOLDER.search(m) and len(m) <= 60:
            models.append(m)
    if not brands:
        for mm in re.finditer(r"(?:品牌(?:型号)?|生产厂家|制造商|厂家)[^\n：:]{0,6}[:：]\s*([^\n]{1,80})", text):
            brands.extend(_brand_hits(_flow_part(mm.group(1))))
        if not models:
            for mm in re.finditer(r"(?:规格型号|型号)[:：]\s*([^\n]{1,60})", text):
                v = _flow_part(mm.group(1))
                if not PLACEHOLDER.search(v):
                    models.append(v)
    if not brands:
        flow_lines = "\n".join(l for l in text.split("\n") if "流式" in l)
        brands.extend(_brand_hits(flow_lines))
    brands = [b for b in brands if b in BRANDS or (
              b not in NON_FLOW_BRANDS and not any(b.startswith(n) for n in NON_FLOW_BRANDS)
              and not re.search(r"仪|系统|设备|有限公司|满足|要求|中心|数量|^台$|\d|[\\/()（）、]", b)
              and not re.fullmatch(r"[A-Za-z ]{1,8}", b))]
    models = [m for m in models if not re.fullmatch(r"[\d.]+\s*(台|套|个|批)?", m) and m not in BRANDS]
    return list(dict.fromkeys(brands)), list(dict.fromkeys(models))[:5]
