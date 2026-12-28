"""Independent, read-only SQLite exporter. No network without --push or --check."""
import argparse
import hashlib
import json
import re
import sqlite3
import tomllib
from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .clock import TZ, today
from .store import readings_since
from .usage import daily_usage


def snapshot(path, room=None):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rooms = [r[0] for r in db.execute("select distinct room_key from readings")]
        if room is None and len(rooms) == 1:
            room = rooms[0]
        if room not in rooms:
            raise ValueError("没有匹配记录或存在多个房间，请指定 --room")
        readings = readings_since(db, room, date.min)

    samples = defaultdict(list)
    for index, r in enumerate(readings):
        t = datetime.fromisoformat(r.captured_at)
        t = t.astimezone(TZ) if t.tzinfo else t.replace(tzinfo=TZ)
        readings[index] = r = replace(r, captured_at=t.isoformat())
        samples[t.date()].append([r.captured_at, r.balance_cents])

    days = daily_usage(readings)
    result = []
    for i, d in enumerate(days):
        points = sorted(samples[d.day])
        flags = []
        if not i or d.day >= today():
            flags.append("partial")
        if not points or points[0][0][11:13] > "09" or points[-1][0][11:13] < "21":
            flags.append("gap")
        if i and not d.used_cents and not flags and not d.recharged_cents:
            flags.append("flat")
        if result and "flat" in result[-1]["flags"]:
            flags.append("after_flat")
        row = dict(day=d.day.isoformat(), used=d.used_cents, recharge=d.recharged_cents,
                   balance=d.balance_cents, samples=points, flags=flags)
        row["revision"] = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        result.append(row)
    return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def connect(config):
    url = config["url"].rstrip("/")
    key = config["publishable_key"]
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url) or not key.startswith("sb_publishable_"):
        raise ValueError("请使用 Supabase 项目 URL 和 publishable key")
    headers = {"apikey": key, "Content-Type": "application/json"}
    client = build_opener(NoRedirect())

    def request(route, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = Request(url + route, data=data, headers=headers)
        try:
            with client.open(req, timeout=25) as response:
                return json.loads(response.read() or b"null")
        except HTTPError as exc:
            raise ValueError(f"Supabase HTTP {exc.code}，检查账号、权限和迁移") from None

    auth = request("/auth/v1/token?grant_type=password",
                   {"email": config["email"], "password": config["password"]})
    headers["Authorization"] = "Bearer " + auth["access_token"]
    if request("/rest/v1/rpc/electric_role", {}) != "writer":
        raise ValueError("账号未授权为 writer")
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    return request


def push(rows, request):
    remote = {}
    while True:
        page = request("/rest/v1/electric_days?select=day,revision&order=day&limit=500"
                       f"&offset={len(remote)}")
        if not page:
            break
        remote.update((r["day"], r["revision"]) for r in page)
    changed = [r for r in rows if remote.get(r["day"]) != r["revision"]]
    for i in range(0, len(changed), 100):
        request("/rest/v1/electric_days?on_conflict=day", changed[i:i+100])
    return len(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/electric.db"))
    parser.add_argument("--room")
    parser.add_argument("--config", type=Path, default=Path("data/cloud.toml"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--push", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        rows = snapshot(args.db, args.room)
        print(f"{len(rows)} 天，{sum(len(r['samples']) for r in rows)} 条，"
              f"估算用电 {sum(r['used'] for r in rows)/100:.2f} 度，"
              f"入账 {sum(r['recharge'] for r in rows)/100:.2f} 元")
        if args.check or args.push:
            request = connect(tomllib.loads(args.config.read_text(encoding="utf8")))
            print(f"已同步 {push(rows, request)} 天" if args.push else "云端写入账号验证通过，未上传")
    except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
        parser.exit(1, f"同步失败：{exc}\n")


if __name__ == "__main__":
    main()
