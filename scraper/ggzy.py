"""全国公共资源交易平台 (www.ggzy.gov.cn) source.

- Recent year:   POST /information/pubTradingInfo/getTradList
- Older history: POST /his/information/pubTradingInfo/getTradList
Each query returns at most 50 pages x 20 rows (1000 rows), so callers should use
short (e.g. monthly) date windows.  Detail body lives at the ".../html/b/..."
variant of the ".../html/a/..." URL returned by the list API.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from bs4 import BeautifulSoup

from .http import PoliteSession, RateLimited

log = logging.getLogger(__name__)

BASE = "https://www.ggzy.gov.cn"
LIST_RECENT = BASE + "/information/pubTradingInfo/getTradList"
LIST_HISTORY = BASE + "/his/information/pubTradingInfo/getTradList"


class CaptchaRequired(Exception):
    pass


def _check_list(resp):
    try:
        j = resp.json()
    except ValueError as e:
        raise RateLimited(f"non-json list response: {resp.text[:100]!r}") from e
    code = j.get("code")
    if code == 800:
        raise RateLimited("ggzy code 800 (too frequent)")
    if code == 829:
        raise CaptchaRequired("ggzy requires captcha (code 829)")


def china_today() -> date:
    return datetime.now(timezone(timedelta(hours=8))).date()


def recent_cutoff(today: date | None = None) -> date:
    """First date served by the 'recent' endpoint; the history endpoint rejects
    end dates on/after it ("结束时间错误")."""
    today = today or china_today()
    return today - timedelta(days=365)


def search(sess: PoliteSession, keyword: str, start: date, end: date):
    """Yield raw list records for `keyword` published in [start, end]."""
    cutoff = recent_cutoff()
    windows = []
    if start < cutoff:
        windows.append((LIST_HISTORY, start, min(end, cutoff - timedelta(days=1))))
    if end >= cutoff:
        windows.append((LIST_RECENT, max(start, cutoff), end))
    for url, s, e in windows:
        page, pages = 1, 1
        while page <= pages:
            data = {"SOURCE_TYPE": "1", "DEAL_TIME": "06", "TIMEBEGIN": s.isoformat(),
                    "TIMEEND": e.isoformat(), "FINDTXT": keyword, "PAGENUMBER": str(page)}
            j = sess.post(url, data=data, check=_check_list,
                          headers={"Referer": BASE + "/deal/dealList.html"}).json()
            if j.get("code") != 200:
                raise RuntimeError(f"ggzy list error {j.get('code')}: {j.get('message')}")
            d = j["data"]
            pages = d.get("pages") or 0
            if d.get("total", 0) >= 1000:
                log.warning("window %s..%s hit 1000-row cap; narrow the window", s, e)
            for rec in d.get("records", []):
                rec["_history"] = url == LIST_HISTORY
                yield rec
            page += 1


def normalize_list_record(rec: dict) -> dict:
    url = rec["url"]
    if rec.get("_history") and not url.startswith("/his"):
        url = "/his" + url
    return {
        "id": "ggzy:" + rec["id"],
        "source": "ggzy",
        "url": BASE + url,
        "title": (rec.get("title") or "").strip(),
        "publish_date": rec.get("publishTime"),
        "info_type_code": rec.get("informationType"),
        "info_type": rec.get("informationTypeText"),
        "business_type": rec.get("businessTypeText"),
        "province": rec.get("provinceText"),
        "platform": rec.get("transactionSourcesPlatformText"),
    }


def _check_detail(resp):
    head = resp.content[:200].decode("utf-8", "ignore")
    if head.lstrip().startswith("{") and '"code"' in head:
        raise RateLimited(f"ggzy detail returned {head[:80]!r}")


def is_throttled_text(text: str | None) -> bool:
    return bool(text) and text.lstrip().startswith('{"code"')


def fetch_detail(sess: PoliteSession, page_url: str) -> dict:
    """Return {'text': body text, 'source_link': ...}."""
    body_url = page_url.replace("/html/a/", "/html/b/")
    r = sess.get(body_url, check=_check_detail)
    soup = BeautifulSoup(r.content.decode("utf-8", "ignore"), "lxml")
    source_link = None
    for a in soup.find_all("a"):
        if "原文链接" in a.get_text():
            source_link = a.get("href")
    for t in soup(["script", "style"]):
        t.decompose()
    text = soup.get_text("\n", strip=True)
    return {"text": text, "source_link": source_link}
