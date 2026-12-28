"""Restricted on-demand refresh for the main dorm, via a local socket."""
import fcntl
import json
import socket
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import clock, store
from .config import load_config
from .models import yuan


def age(reading):
    if not reading:
        return float("inf")
    stamp = datetime.fromisoformat(reading.captured_at)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=clock.TZ)
    return (clock.now() - stamp).total_seconds()


def refresh(force):
    config = load_config()
    path = config.db_path.resolve()
    if path != Path("/opt/rest_electric/data/electric.db") or config.api_mode != "epay":
        raise ValueError("unexpected collector")
    with path.with_name(".fish-refresh").open("a+") as lock, sqlite3.connect(
        path.as_uri() + "?mode=ro", uri=True, timeout=2
    ) as db:
        db.row_factory = sqlite3.Row
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "正在刷新，以下为已有记录，请稍后再查。"
        before = store.last_reading(db, config.room_key)
        seconds = age(before)
        if not force and 0 <= seconds <= 1800:
            return ""
        lock.seek(0)
        previous = float(lock.read() or 0)
        if 0 <= seconds < 60 or 0 <= time.time() - previous < 60:
            return "距上次采集或刷新尝试不足 60 秒，沿用已有记录，未重新查询。"
        lock.seek(0)
        lock.truncate()
        lock.write(str(time.time()))
        lock.flush()
        # Do not inherit the socket as the collector's stdout or stderr.
        subprocess.run(
            [sys.executable, "-B", "-m", "rest_electric", "once", "--no-notify"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=True, timeout=35,
        )
        after = store.last_reading(db, config.room_key)
        if not after or (before and after.captured_at <= before.captured_at):
            raise RuntimeError("no new reading")
        if not before:
            return "已刷新，暂无上次读数可比较。"
        delta = after.balance_cents - before.balance_cents
        change = ("净增加" if delta > 0 else "净减少") + yuan(abs(delta)) + " 元" if delta else "没有变化"
        return (f"已刷新。上次余额 {yuan(before.balance_cents)} 元，本次{change}。"
                "余额净变化不等于充值金额，不能据此确认具体交易。")


if __name__ == "__main__":
    with socket.socket(fileno=0) as client:
        client.settimeout(3)
        mode = client.recv(1)
        if mode not in (b"A", b"F"):
            sys.exit(1)
        try:
            note = refresh(mode == b"F")
        except Exception as exc:
            print("Refresh failed:", type(exc).__name__, file=sys.stderr)
            note = "学校电费刷新失败，以下为已有记录，请注意采集时间。"
        client.sendall(json.dumps(note, ensure_ascii=False).encode() + b"\n")
