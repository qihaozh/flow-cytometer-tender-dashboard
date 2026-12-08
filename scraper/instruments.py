"""Instrument dimensions derived from each notice's OWN text only.

- series:      normalized model series, e.g. "Beckman CytoFLEX"
- device_types: 光谱流式 / 传统流式 / 质谱流式 (empty = 未识别)
- usage:       临床 CLC / 科研 RUO (always an inference; usage_basis says why)

Series normalization: sub-models are merged into their family (CytoFLEX S/LX/V ->
CytoFLEX; FACSAria III/Fusion -> FACSAria; FACSymphony A1/A3 -> FACSymphony;
LSRFortessa X-20 -> LSRFortessa), but a family is split where the product line
differs in function, technology or registration: sorters (CytoFLEX SRT, Aurora CS),
spectral variants (CytoFLEX mosaic, FACSymphony A5 SE, NovoCyte Opteon) and
clinical variants (DxFLEX vs CytoFLEX, Northern Lights-CLC vs Northern Lights,
NovoCyte Dx/D-series vs NovoCyte).
"""
from __future__ import annotations

import re

SPECTRAL, CONVENTIONAL, MASS = "光谱流式", "传统流式", "质谱流式"
CLC, RUO = "临床 CLC", "科研 RUO"

# (series name, regex, device type, usage by registration or None if unknown).
# Order matters: more specific variants must come before their family.
SERIES = [
    ("BD FACSymphony A5 SE", r"Symphony\s*A5\s*SE", SPECTRAL, RUO),
    ("BD FACSDiscover", r"FACS\s*Discover", SPECTRAL, RUO),
    ("BD FACSymphony", r"FACS\s*s?ymphony|BD\s*Symphony", CONVENTIONAL, RUO),
    ("BD FACSLyric", r"FACS\s*Lyric|BD\s*Lyric|^Lyric\b", CONVENTIONAL, CLC),
    ("BD FACSCanto II", r"FACS\s*Canto|Canto\s*(II|Ⅱ)", CONVENTIONAL, CLC),
    ("BD FACSCalibur", r"FACS\s*Calibur", CONVENTIONAL, CLC),
    ("BD FACSVerse", r"FACS\s*Verse", CONVENTIONAL, RUO),
    ("BD FACSCelesta", r"FACS\s*Celesta", CONVENTIONAL, RUO),
    ("BD LSRFortessa", r"LSR\s*Fortess|BD\s*Fortessa", CONVENTIONAL, RUO),
    ("BD FACSAria", r"FACS\s*Aria", CONVENTIONAL, RUO),
    ("BD FACSMelody", r"FACS\s*Melody", CONVENTIONAL, RUO),
    ("BD Accuri C6", r"Accuri", CONVENTIONAL, RUO),
    ("Beckman CytoFLEX SRT", r"Cyto\s*FL\s*EX\s*SRT", CONVENTIONAL, RUO),
    ("Beckman CytoFLEX mosaic", r"Cyto\s*FL\s*EX\s*mosaic", SPECTRAL, RUO),
    ("Beckman CytoFLEX", r"Cyto\s*FL\s*EX(?!\s*(SRT|mosaic))", CONVENTIONAL, RUO),
    ("Beckman DxFLEX", r"Dx\s*FLEX", CONVENTIONAL, CLC),
    ("Beckman Navios", r"Navios", CONVENTIONAL, CLC),
    ("Beckman Gallios", r"Gallios", CONVENTIONAL, RUO),
    ("Beckman AQUIOS", r"AQUIOS", CONVENTIONAL, CLC),
    ("Beckman MoFlo", r"MoFlo", CONVENTIONAL, RUO),
    ("Thermo Attune CytPix", r"Attune\s*CytPix", CONVENTIONAL, RUO),
    ("Thermo Attune NxT", r"Attune", CONVENTIONAL, RUO),
    ("Thermo Bigfoot", r"Bigfoot", SPECTRAL, RUO),
    ("Cytek Aurora CS", r"Aurora\s*CS", SPECTRAL, RUO),
    ("Cytek/厦泰 Northern Lights-CLC", r"NL-?\s*CLC|Northern\s*Lights?\s*-?\s*CLC", SPECTRAL, CLC),
    ("Cytek Northern Lights", r"Northern\s*Lights?", SPECTRAL, RUO),
    ("Cytek Aurora", r"Auro(r)?a(?!\s*CS)", SPECTRAL, RUO),
    ("Cytek Amnis ImageStream", r"Image\s*Stream|FlowSight", CONVENTIONAL, RUO),
    ("Cytek Guava", r"Guava|easyCyte", CONVENTIONAL, RUO),
    ("Agilent NovoCyte Opteon", r"Opteon", SPECTRAL, RUO),
    ("Agilent NovoCyte Dx", r"Novo\s*Cy\s*te\s*(\w+\s*)?(Dx|D\d{4})|Quanteon\s*Dx|Advanteon\s*Dx", CONVENTIONAL, CLC),
    ("Agilent NovoCyte", r"Novo\s*Cy\s*te|Quanteon|Advanteon|Penteon", CONVENTIONAL, RUO),
    ("Mindray BriCyte", r"Bri\s*Cyte", CONVENTIONAL, CLC),
    ("Sony ID7000", r"ID\s*-?\s*7000", SPECTRAL, RUO),
    ("Sony SA3800", r"SA\s*-?\s*3800", SPECTRAL, RUO),
    ("Sony SP6800", r"SP\s*-?\s*6800", SPECTRAL, RUO),
    ("Sony SH800", r"SH\s*-?\s*800", CONVENTIONAL, RUO),
    ("Sony MA900", r"MA\s*-?\s*900", CONVENTIONAL, RUO),
    ("Miltenyi MACSQuant", r"MACS\s*Quant", CONVENTIONAL, RUO),
    ("唯公 EasyCell", r"Easy\s*Cell", CONVENTIONAL, None),
    ("优利特 BF", r"\bBF-7\d0", CONVENTIONAL, None),
    ("棱镜泰克 LegendCyto", r"Legend\s*Cyto", CONVENTIONAL, None),
    ("棱镜泰克 LumiFlo", r"Lumi\s*Flo", CONVENTIONAL, None),
    ("棱镜泰克 CytoMira", r"Cyto\s*Mira", CONVENTIONAL, None),
    ("MateCyte", r"Mate\s*Cyte", CONVENTIONAL, None),  # brand varies by notice (碧迪医疗 / 层浪)
    ("层浪 LongCyte/FongCyte", r"Long\s*Cyte|Fong\s*Cyte", CONVENTIONAL, None),
    ("瑞斯凯尔 RaiseCyte", r"Raise\s*Cyte", CONVENTIONAL, None),
    ("指真 CytoFocus", r"Cyto\s*Focus", CONVENTIONAL, None),
    ("谱康 SFLO/MSFLO", r"\bM?SFL[O0]\b|\bM?SFL[O0]\s*CL", MASS, RUO),
    ("NanoFCM Flare", r"NanoFCM", CONVENTIONAL, RUO),
    ("Sysmex CyFlow", r"CyFlow", CONVENTIONAL, None),
]
_COMPILED = [(n, re.compile(p, re.I | re.M), t, u) for n, p, t, u in SERIES]

# Brands that only make one kind of instrument (used when no model is named).
SINGLE_TECH_BRANDS = {"迈瑞": CONVENTIONAL, "唯公": CONVENTIONAL, "优利特": CONVENTIONAL,
                      "瑞斯凯尔": CONVENTIONAL, "博奥赛斯": CONVENTIONAL, "厦泰": CONVENTIONAL,
                      "美天旎": CONVENTIONAL, "层浪生物": CONVENTIONAL, "指真生物": CONVENTIONAL,
                      "谱康(质谱流式)": MASS}

TEXT_SPECTRAL = re.compile(r"光谱(型)?流式|全光谱|光谱细胞|光谱分选|光谱分析")
TEXT_MASS = re.compile(r"质谱流式")
TITLE_RUO = re.compile(r"科研|实验室|研究平台|学科|重点实验|教学|创新平台|研究院|科学院")
TITLE_CLC = re.compile(r"检验科|临床检验|诊断")
BUYER_CLC = re.compile(r"医院|疾病预防控制|疾控|保健院|血液中心|血站|卫生|检验|健康")
SPEC_NOISE = re.compile(r"升级|兼容|类似|相当|参考|不低于|优于|支持|可选|配套试剂|软件")
BUYER_RUO = re.compile(r"大学|学院|研究所|研究院|科学院|实验室|研究中心|科学中心|学校")


def flow_scope(title: str, text: str, models: list[str]) -> str:
    """The part of a notice that describes the flow cytometer: title, extracted models,
    and every line mentioning flow cytometry."""
    # Short lines only (subject-table cells, item names); long spec paragraphs often
    # name other models ("可升级到光谱流式", "兼容…") and are skipped.
    lines = [l for l in (text or "").split("\n")
             if "流式" in l and len(l) <= 60 and not SPEC_NOISE.search(l)]
    return "\n".join([title or "", *models, *lines])


def detect_series(scope: str) -> list[tuple[str, str, str | None]]:
    found, spans = [], []
    for name, rx, typ, use in _COMPILED:
        for m in rx.finditer(scope):
            if any(s <= m.start() < e for s, e in spans):
                continue  # already claimed by a more specific variant
            spans.append(m.span())
            if name not in [f[0] for f in found]:
                found.append((name, typ, use))
    return found


def classify(title: str, text: str, models: list[str], brands: list[str], buyer: str | None) -> dict:
    scope = flow_scope(title, text, models)
    series = detect_series(scope)
    types = list(dict.fromkeys(t for _, t, _ in series))
    named = "\n".join([title or "", *models])
    if TEXT_SPECTRAL.search(named) and SPECTRAL not in types:
        types.append(SPECTRAL)
    if TEXT_MASS.search(named) and MASS not in types:
        types.append(MASS)
    if not types:
        types = list(dict.fromkeys(SINGLE_TECH_BRANDS[b] for b in brands if b in SINGLE_TECH_BRANDS))

    usage, basis = None, None
    uses = {u for _, _, u in series if u}
    if len(uses) == 1:
        usage, basis = uses.pop(), "型号注册属性"
    elif TITLE_RUO.search(title or ""):
        usage, basis = RUO, "标题关键词"
    elif TITLE_CLC.search(title or ""):
        usage, basis = CLC, "标题关键词"
    elif (buyer and BUYER_CLC.search(buyer)) or re.search(r"医院|疾病预防控制|疾控中心|保健院", title or ""):
        usage, basis = CLC, "采购单位类型"
    elif buyer and BUYER_RUO.search(buyer):
        usage, basis = RUO, "采购单位类型"
    return {"series": [s for s, _, _ in series], "device_types": types,
            "usage": usage, "usage_basis": basis}
