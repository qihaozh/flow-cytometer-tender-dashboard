"""CLI: python -m scraper {list,details,build,update}."""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta, timezone

from . import ggzy
from .filters import needs_detail
from .http import PoliteSession, RateLimited
from .store import Store

log = logging.getLogger("scraper")

KEYWORDS = ["流式细胞", "流式分选", "流式分析仪"]


def month_windows(start: date, end: date):
    cur = start
    while cur <= end:
        nxt = (cur.replace(day=1) + timedelta(days=32)).replace(day=1)
        yield cur, min(end, nxt - timedelta(days=1))
        cur = nxt


def cmd_list(store: Store, sess: PoliteSession, since: date, until: date) -> int:
    new = 0
    for s, e in month_windows(since, until):
        for kw in KEYWORDS:
            n = 0
            for raw in ggzy.search(sess, kw, s, e):
                if store.upsert(ggzy.normalize_list_record(raw)):
                    new += 1
                n += 1
            log.info("list %s..%s %s: %d rows", s, e, kw, n)
        store.save()
    log.info("list done: %d new records", new)
    return new


def cmd_details(store: Store, sess: PoliteSession, limit: int | None = None,
                his_sess: PoliteSession | None = None, breaker: int = 3) -> int:
    """Fetch bodies. Throttled pages are left pending (retried next run); after
    `breaker` consecutive throttles on an endpoint, that endpoint is skipped for this run."""
    todo = [r for r in store.records.values()
            if (r.get("text") is None or ggzy.is_throttled_text(r.get("text")))
            and not r.get("detail_error") and needs_detail(r)]
    todo.sort(key=lambda r: r.get("publish_date") or "", reverse=True)
    if limit:
        todo = todo[:limit]
    log.info("details to fetch: %d", len(todo))
    done, streak, tripped = 0, {}, set()
    for i, rec in enumerate(todo, 1):
        kind = "his" if "/his/" in rec["url"] else "recent"
        if kind in tripped:
            continue
        rec = dict(rec)  # copy: Store.upsert detects changes by comparing to the stored dict
        try:
            d = ggzy.fetch_detail(his_sess if kind == "his" and his_sess else sess, rec["url"])
            rec.update(d)
            rec["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            streak[kind] = 0
            done += 1
        except RateLimited as e:
            streak[kind] = streak.get(kind, 0) + 1
            log.warning("throttled (%s) %s: %s", kind, rec["url"], e)
            if streak[kind] >= breaker:
                log.warning("%s endpoint keeps throttling; skipping it for this run", kind)
                tripped.add(kind)
        except Exception as e:  # keep going; record the failure for a later retry
            log.warning("detail failed %s: %s", rec["url"], e)
            rec["detail_error"] = str(e)[:200]
        store.upsert(rec)
        if i % 25 == 0:
            store.save()
            log.info("details %d/%d (ok %d)", i, len(todo), done)
    store.save()
    log.info("details fetched: %d; skipped endpoints: %s", done, sorted(tripped) or "none")
    return done


def main(argv=None):
    p = argparse.ArgumentParser(prog="scraper")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("list", help="crawl announcement listings")
    pl.add_argument("--since", type=date.fromisoformat, required=True)
    pl.add_argument("--until", type=date.fromisoformat, default=ggzy.china_today())
    pd = sub.add_parser("details", help="fetch announcement bodies for relevant records")
    pd.add_argument("--limit", type=int)
    pd.add_argument("--retry-errors", action="store_true")
    sub.add_parser("build", help="parse raw store into data/announcements.{json,csv}")
    pu = sub.add_parser("update", help="incremental: list last N days + details + build")
    pu.add_argument("--days", type=int, default=45)
    for sp in (pl, pd, pu):
        sp.add_argument("--min-delay", type=float, default=1.5)
        sp.add_argument("--max-delay", type=float, default=3.0)
    for sp in (pd, pu):
        sp.add_argument("--his-delay", type=float, default=6.0,
                        help="seconds between requests to the stricter /his/ (older than 1 year) pages")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        stream=sys.stdout)
    sys.stdout.reconfigure(encoding="utf-8")

    from .build import build  # local import: build has no network deps
    store = Store()
    if args.cmd == "build":
        build(store)
        return
    sess = PoliteSession(args.min_delay, args.max_delay)
    his_sess = (PoliteSession(args.his_delay, args.his_delay * 1.5, retries=1, rate_limit_wait=120)
                if args.cmd in ("details", "update") else None)
    if args.cmd == "list":
        cmd_list(store, sess, args.since, args.until)
    elif args.cmd == "details":
        if args.retry_errors:
            for r in store.records.values():
                r.pop("detail_error", None)
        cmd_details(store, sess, args.limit, his_sess)
    elif args.cmd == "update":
        today = ggzy.china_today()
        cmd_list(store, sess, today - timedelta(days=args.days), today)
        for r in store.records.values():  # retry previous transient failures
            r.pop("detail_error", None)
        cmd_details(store, sess, his_sess=his_sess)
        build(store)


if __name__ == "__main__":
    main()
