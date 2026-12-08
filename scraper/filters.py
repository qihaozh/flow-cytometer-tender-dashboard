"""Relevance filters: keep only whole flow-cytometer instrument procurements.

Excludes pure reagent / consumable / maintenance / service projects, and
'流式细胞术' testing services, based on title (and body when available).
"""
from __future__ import annotations

import re

FLOW = re.compile(r"流式")
# The title must look like an instrument purchase.
INSTRUMENT = re.compile(
    r"流式[^，。；,;]{0,10}?(仪|系统|设备|平台|分选|分析器|工作站)"
    r"|流式.*(仪器|设备)|(仪器|设备).*流式|细胞仪")
SERVICE = re.compile(r"维保|维修|保养|维护|运维|保修|延保|租赁|升级|改造|搬迁|检测服务|外送|技术服务|服务采购|服务项目|委托|报废|转让|拍卖|处置|检测方法")
CONSUMABLE = re.compile(r"试剂|耗材|抗体|鞘液|质控|微球|染料|标记物|消耗品")
# e.g. "流式细胞仪试剂及耗材" / "流式细胞仪配套试剂" -> consumables for an instrument
INSTRUMENT_CONSUMABLE = re.compile(r"(仪|系统|设备)(配套|专用|用|检测)?(试剂|耗材|抗体|鞘液|质控)|仪法|试剂盒")
CORRECTION = re.compile(r"更正|澄清|变更|延期|答疑|补遗")


def classify_title(title: str) -> tuple[bool, str]:
    """Return (relevant, reason)."""
    t = title or ""
    if not FLOW.search(t):
        return False, "no-flow-keyword"
    if SERVICE.search(t):
        return False, "service/maintenance"
    has_inst = bool(INSTRUMENT.search(t))
    if CONSUMABLE.search(t) and (not has_inst or INSTRUMENT_CONSUMABLE.search(t)):
        return False, "reagent/consumable"
    if not has_inst:
        return False, "not-instrument"
    return True, "ok"


def needs_detail(rec: dict) -> bool:
    if rec.get("info_type_code") == "0204" or CORRECTION.search(rec.get("title", "")):
        return False
    return classify_title(rec.get("title", ""))[0]


def body_mentions_instrument(text: str) -> bool:
    return bool(re.search(r"流式[^，。；\n]{0,10}?(仪|分选|分析系统|系统)", text or ""))
