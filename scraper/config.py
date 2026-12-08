"""Reference data: regions, brands, amount tiers."""
from __future__ import annotations

REGIONS = {
    "华东": ["上海", "江苏", "浙江", "安徽", "福建", "江西", "山东"],
    "华南": ["广东", "广西", "海南"],
    "华北": ["北京", "天津", "河北", "山西", "内蒙古"],
    "华中": ["河南", "湖北", "湖南"],
    "西南": ["重庆", "四川", "贵州", "云南", "西藏"],
    "西北": ["陕西", "甘肃", "青海", "宁夏", "新疆"],
    "东北": ["辽宁", "吉林", "黑龙江"],
}
PROVINCE_TO_REGION = {p: r for r, ps in REGIONS.items() for p in ps}


def short_province(name: str | None) -> str | None:
    if not name:
        return None
    for p in PROVINCE_TO_REGION:
        if name.startswith(p):
            return p
    if "兵团" in name:
        return "新疆"
    return None


# Amount tiers in yuan: low < 1,000,000 <= mid <= 3,000,000 < high
TIERS = [("低 (<100万)", 0, 1_000_000), ("中 (100–300万)", 1_000_000, 3_000_000 + 0.01),
         ("高 (>300万)", 3_000_000 + 0.01, float("inf"))]
TIER_UNKNOWN = "未公开"


def amount_tier(amount: float | None) -> str:
    if amount is None:
        return TIER_UNKNOWN
    for name, lo, hi in TIERS:
        if lo <= amount < hi:
            return name
    return TIER_UNKNOWN


# Canonical brand -> regex patterns (brand names, company names, model families).
# Order matters for model families shared via acquisitions; first match wins per token.
BRANDS = {
    "BD碧迪": [r"\bBD\b", r"碧迪", r"Becton", r"FACS", r"Accuri", r"BD\s?FACS", r"LSRFortessa",
             r"Fortessa", r"Symphony", r"Canto", r"Lyric", r"Celesta", r"Melody", r"Aria",
             r"FACSDiscover", r"Calibur", r"必帝", r"BD公司"],
    "贝克曼库尔特": [r"贝克曼", r"Beckman", r"库尔特", r"Coulter", r"CytoFLEX", r"Cyto\s?FLEX",
                r"Navios", r"DxFLEX", r"Dx\s?FLEX", r"MoFlo", r"Gallios", r"CytExpert", r"FC\s?500",
                r"AQUIOS", r"Cytomics"],
    "赛默飞": [r"赛默飞", r"Thermo", r"Attune", r"Bigfoot", r"热电", r"Invitrogen"],
    "Cytek": [r"Cytek", r"赛泰克", r"Northern\s?Lights", r"Aurora", r"Amnis", r"ImageStream",
              r"FlowSight", r"Guava", r"Muse", r"Luminex", r"路明克斯"],
    "迈瑞": [r"迈瑞", r"Mindray", r"BriCyte", r"Bri\s?Cyte"],
    "厦泰": [r"厦泰", r"Xitogen", r"Xiatai"],
    "安捷伦(艾森)": [r"安捷伦", r"Agilent", r"艾森", r"ACEA", r"NovoCyte", r"Novo\s?Cyte",
                 r"Quanteon", r"Penteon", r"NovoSampler"],
    "美天旎": [r"美天旎", r"Miltenyi", r"MACSQuant", r"MACS\s?Quant", r"Tyto"],
    "索尼": [r"索尼", r"\bSony\b", r"SONY", r"SH800", r"ID7000", r"SA3800", r"MA900", r"SP6800",
           r"SH-800", r"ID-7000"],
    # Other brands frequently seen in Chinese tenders (kept separate from the focus list).
    "希森美康": [r"希森美康", r"Sysmex", r"Partec", r"CyFlow"],
    "伯乐": [r"伯乐", r"Bio-?Rad", r"ZE5", r"S3e"],
    "棱镜泰克": [r"棱镜泰克", r"LegendCyto"],
    "博奥赛斯": [r"博奥赛斯", r"BIOSCI"],
    "迈新": [r"迈新", r"Maixin"],
    "福流生物(NanoFCM)": [r"NanoFCM", r"福流"],
    "Apogee": [r"Apogee"],
    "艾克森": [r"艾克森", r"Exalt"],
    "爱康": [r"爱康生物"],
    "谱康(质谱流式)": [r"谱康", r"MSFLO"],
    "唯公": [r"唯公", r"Weigao?ng"],
    "优利特": [r"优利特", r"URIT"],
    "指真生物": [r"指真"],
    "层浪生物": [r"层浪"],
    "瑞斯凯尔": [r"瑞斯凯尔", r"RISECARE"],
    "沃芬": [r"沃芬", r"Werfen"],
}
# Manufacturers that show up in bundled lots but don't make flow cytometers.
NON_FLOW_BRANDS = {"尼康", "徕卡", "天隆", "广东凯普", "凯普", "东胜龙", "中生", "帝迈", "安图",
                   "动迈世纪", "珀金埃尔默", "Revvity", "奥林巴斯", "蔡司", "罗氏", "希森美康血球",
                   "Eppendorf", "海尔", "宏石", "戴尔", "奔图", "联想", "Tecan", "阿姆西", "奥森多",
                   "科联科", "平盈", "必达科生物", "常州必达科", "凯普瑞", "东之睿等"}
FOCUS_BRANDS = ["BD碧迪", "贝克曼库尔特", "赛默飞", "Cytek", "迈瑞", "厦泰", "安捷伦(艾森)",
                "美天旎", "索尼"]
