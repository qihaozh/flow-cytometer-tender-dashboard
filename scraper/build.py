"""Turn the raw store into dashboard data: data/announcements.{json,csv} + data/meta.json."""
from __future__ import annotations

import csv
import json
import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

from .config import FOCUS_BRANDS, PROVINCE_TO_REGION, amount_tier, short_province
from .extract import (extract_agency, extract_award,
                      extract_brand_model, extract_budget, extract_buyer,
                      extract_project_code, is_failed, normalize)
from .filters import CORRECTION, classify_title
from .ggzy import is_throttled_text
from .instruments import classify
from .store import ROOT

log = logging.getLogger(__name__)
DATA = ROOT / "data"

TYPE_TENDER, TYPE_AWARD, TYPE_CONTRACT, TYPE_FAIL, TYPE_CORR = "招标公告", "中标/成交", "合同", "终止/废标", "更正"


def notice_type(rec) -> str:
    t, code = rec.get("title", ""), rec.get("info_type_code") or ""
    if re.search(r"终止|废标|流标|失败|取消", t):
        return TYPE_FAIL
    if code == "0204" or CORRECTION.search(t):
        return TYPE_CORR
    if code == "0203" or "合同" in t:
        return TYPE_CONTRACT
    if code in ("0202", "9002") or re.search(r"中标|成交|结果|中选|候选人", t):
        return TYPE_AWARD
    return TYPE_TENDER


def parse_record(rec: dict) -> dict:
    raw_text = rec.get("text") or ""
    text = "" if is_throttled_text(raw_text) else normalize(raw_text)
    title = rec.get("title", "")
    prov = short_province(rec.get("province"))
    ntype = notice_type(rec)
    buyer = extract_buyer(text, title)
    agency = extract_agency(text)
    out = {
        "id": rec["id"],
        "title": title,
        "notice_type": ntype,
        "publish_date": rec.get("publish_date"),
        "province": prov or rec.get("province"),
        "region": PROVINCE_TO_REGION.get(prov, "其他/未知"),
        "buyer": buyer,
        "agency": agency,
        "project_code": extract_project_code(text),
        "winners": [],
        "award_amount": None,
        "amount_note": None,
        "budget": extract_budget(text) if text else None,
        "brands": [],
        "models": [],
        "url": rec["url"],
        "source_link": rec.get("source_link"),
        "source": rec.get("source"),
        "has_text": bool(text),
    }
    if text and ntype in (TYPE_AWARD, TYPE_CONTRACT):
        out.update(extract_award(text, buyer, agency))
        if ntype == TYPE_AWARD and out["award_amount"] is None and is_failed(text):
            out["notice_type"] = TYPE_FAIL
            out["winners"], out["award_amount"], out["amount_note"] = [], None, None
    if text:
        out["brands"], out["models"] = extract_brand_model(text)
    # Uses only this notice's own title/text/buyer (computed before any project linking).
    out.update(classify(title, text, out["models"], out["brands"], buyer))
    return out


def _link_projects(recs):
    """Fill missing budget/buyer from sibling notices of the same project.

    Brands/models are deliberately NOT propagated: they must come from each
    notice's own text (a tender notice must not show the brand of the later award)."""
    by_code = defaultdict(list)
    for r in recs:
        if r["project_code"]:
            by_code[r["project_code"]].append(r)
    for group in by_code.values():
        for r in group:
            for sib in group:
                if sib is r:
                    continue
                if r["budget"] is None and sib["budget"] is not None:
                    r["budget"] = sib["budget"]
                if not r["buyer"] and sib["buyer"]:
                    r["buyer"] = sib["buyer"]


def _mark_duplicates(recs):
    """Same award published on several platforms -> keep first, flag others."""
    seen = {}
    for r in sorted(recs, key=lambda x: (x["publish_date"] or "", x["id"])):
        if r["notice_type"] != TYPE_AWARD:
            continue
        key = (r["project_code"] or re.sub(r"\W", "", r["title"]),
               tuple(r["winners"][:1]), r["award_amount"])
        if key in seen:
            r["duplicate_of"] = seen[key]
        else:
            seen[key] = r["id"]


def build(store):
    recs, excluded = [], Counter()
    for raw in store.records.values():
        ok, reason = classify_title(raw.get("title", ""))
        if not ok:
            excluded[reason] += 1
            continue
        recs.append(parse_record(raw))
    _link_projects(recs)
    _mark_duplicates(recs)
    for r in recs:
        r["amount_tier"] = (amount_tier(r["award_amount"])
                            if r["notice_type"] in (TYPE_AWARD, TYPE_CONTRACT) else None)
        r["focus_brands"] = [b for b in r["brands"] if b in FOCUS_BRANDS]
    recs.sort(key=lambda r: (r["publish_date"] or "", r["id"]), reverse=True)

    DATA.mkdir(exist_ok=True)
    (DATA / "announcements.json").write_text(
        json.dumps(recs, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    cols = ["publish_date", "notice_type", "title", "province", "region", "buyer", "winners",
            "award_amount", "amount_tier", "budget", "brands", "models", "series",
            "device_types", "usage", "usage_basis",
            "project_code", "agency", "url", "source_link", "duplicate_of"]
    with open(DATA / "announcements.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in recs:
            w.writerow(["；".join(v) if isinstance(v, list) else ("" if v is None else v)
                        for v in (r.get(c) for c in cols)])

    awards = [r for r in recs if r["notice_type"] == TYPE_AWARD and not r.get("duplicate_of")]

    def cov(field):
        n = sum(1 for r in awards if r[field] not in (None, [], ""))
        return {"n": n, "pct": round(100 * n / len(awards), 1) if awards else 0}

    dates = sorted(r["publish_date"] for r in recs if r["publish_date"])
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "date_range": [dates[0], dates[-1]] if dates else None,
        "raw_records": len(store.records),
        "relevant_records": len(recs),
        "excluded_by_reason": dict(excluded),
        "by_type": dict(Counter(r["notice_type"] for r in recs)),
        "awards_unique": len(awards),
        "award_coverage": {
            "winner": cov("winners"), "award_amount": cov("award_amount"),
            "brand": cov("brands"), "series": cov("series"), "device_type": cov("device_types"),
            "usage": cov("usage"),
            "buyer": cov("buyer"), "budget": cov("budget"),
        },
        "sources": {"ggzy": "全国公共资源交易平台 www.ggzy.gov.cn"},
    }
    (DATA / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8",
                                    newline="\n")
    log.info("built %d relevant records (%d unique awards); coverage %s", len(recs), len(awards),
             json.dumps(meta["award_coverage"], ensure_ascii=False))
    return meta
