"""One read-only snapshot per systemd socket connection. No caller parameters."""
import json
import sqlite3
import sys
import tomllib
from datetime import datetime, timedelta
from pathlib import Path

from . import clock, store, usage
from .forecast import estimate
from .models import yuan


def snapshot(db, room, window, floor=None):
    today = clock.today()
    db.execute("BEGIN")
    last = store.last_reading(db, room)
    if not last:
        return "电费暂无采集记录。" if floor is None else {"text": "电费暂无采集记录。", "low": False}
    readings = store.readings_since(db, room, today - timedelta(days=15))
    days = {v.day: v for v in usage.daily_usage(readings) if v.readings}
    dates = [today - timedelta(days=i) for i in range(1, 9)]
    captured = datetime.fromisoformat(last.captured_at)
    if captured.tzinfo is None:
        captured = captured.replace(tzinfo=clock.TZ)
    lines = [f"最近采集时间（北京时间）{captured.astimezone(clock.TZ):%Y-%m-%d %H:%M:%S}",
             f"采集时余额 {yuan(last.balance_cents)} 元，按每度 1 元折算。"]
    if today in days and dates[0] in days:
        lines.append(f"今日截至采集时约用 {yuan(days[today].used_cents)} 度（从昨日最后一次读数起算）。")
    else:
        lines.append("今日用电缺少读数。")
    if all(d in days for d in dates):
        total = sum(days[d].used_cents for d in dates[:7])
        lines.append(f"截至昨日的七天平均每天约用 {total / 700:.2f} 度。")
    else:
        lines.append("近七天读数不完整，暂无七天平均值。")
    points = store.daily_points(db, room, window, today)
    forecast = estimate(points, last.balance_cents)
    if clock.parse_day(last.captured_at) != today:
        lines.append("今天还没有新记录，请注明余额为历史读数，暂不预测。")
    elif last.balance_cents <= 0:
        lines.append("余额已用完。")
    elif forecast.days_left is None:
        lines.append(f"暂不能预测剩余天数。{forecast.reason}")
    else:
        lines.append(f"按电费告警的中位日耗估算，采集时还可用约 {forecast.days_left:.1f} 天。")
    text = "\n".join(lines)
    if floor is None:
        return text
    local = captured.astimezone(clock.TZ)
    return {
        "text": text.replace("请注明余额为历史读数", "以上为历史读数"),
        "low": local.date() == today and local <= clock.now() and last.balance_cents < floor,
        "floor": yuan(floor),
        "balance": yuan(last.balance_cents),
        "time": local.strftime("%H:%M"),
    }


if __name__ == "__main__":
    config = tomllib.loads(Path("config/config.toml").read_text())
    path = Path(config["storage"]["db_path"]).resolve()
    if path != Path("/opt/rest_electric/data/electric.db"):
        raise ValueError("Unexpected primary database path")
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1) as conn:
        conn.row_factory = sqlite3.Row
        floor = config["alert"]["balance_floor_cents"] if sys.argv[1:] == ["--notice"] else None
        print(json.dumps(snapshot(conn, config["room"]["room_key"],
                                  config["alert"].get("window_days", 7), floor), ensure_ascii=False))
