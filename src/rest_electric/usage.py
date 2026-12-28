"""把读数序列还原成「每天用了多少、充了多少」。

为什么不直接用「今天最后一条 − 昨天最后一条」：

    充值会让余额上升。如果某天充值金额小于当天消耗，日终余额仍然是下降的，
    这个差值就变成「消耗 − 充值」，把用电量算少了，而且看不出来。

逐区间检查余额上升，并用附近、时长相近的区间估算充值期间的消耗。

    充值金额 ≈ 上升幅度 + 该区间内的消耗

充值按整数元估算，区间用电按「估算充值 − 余额净增」计算。

已知边界：
  * 充值额不超过该区间的消耗时，余额没有上升，无法从读数识别；
  * 每天的口径是「上一次日终读数 → 本次日终读数」：普通跨夜区间（只跨一个午夜，
    例如 22:07 → 次日 08:07）整段算到后一天，这样和报表的「日终差额」一致；
    只有多日断档才按小时摊到中间的每一天；
  * 充值归到后一条读数所在的日期；
  * 同一天多次充值会被合并成一个金额。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from math import ceil, floor
from statistics import median

from .models import Reading


@dataclass(frozen=True)
class DayUsage:
    day: date
    balance_cents: int | None  # 当天最后一条读数；当天没有读数则为 None
    used_cents: int            # 当天真实消耗（已把充值加回去）
    recharged_cents: int       # 当天检测到的充值（估算后取整到元）
    readings: int              # 当天读数条数


def _parse(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:  # 兜底：老数据可能没带时区
        from .clock import TZ

        moment = moment.replace(tzinfo=TZ)
    return moment


@dataclass(frozen=True)
class _Interval:
    start: datetime
    end: datetime
    drop: int

    @property
    def hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600

    @property
    def crosses_midnight(self) -> bool:
        return self.start.date() != self.end.date()


def _estimated_recharge(interval: _Interval, samples: list[_Interval], fallback_rate: float) -> int:
    hours = interval.hours
    comparable = [
        sample for sample in samples
        if hours / 2 <= sample.hours <= hours * 2
        and interval.crosses_midnight == sample.crosses_midnight
    ]
    comparable.sort(key=lambda sample: abs(sample.end - interval.end))
    rate = fallback_rate
    if comparable:
        rate = median(sample.drop / sample.hours for sample in comparable[:4])
    increase = -interval.drop
    estimate = increase + rate * hours
    if estimate < 50:
        return 0  # 忽略不足半元的小幅波动
    # 五入到整数元，并保证充值至少能解释余额净增。
    return max(floor(estimate / 100 + 0.5), ceil(increase / 100)) * 100


def _split_used(buckets: dict[date, dict], start: datetime, end: datetime, used: int) -> None:
    """把一段区间的消耗记到对应日期。

    普通跨夜（只跨一个午夜，如 22:07 → 次日 08:07）整段归到后一天，
    这样每天的口径就是「上一次日终读数 → 本次日终读数」，和报表的日终差额一致；
    只有多日断档才按小时摊到中间的每一天。
    """
    total = (end - start).total_seconds() / 3600
    if total <= 0 or used <= 0:
        return

    if (end.date() - start.date()).days == 1 and total <= 24:
        bucket = buckets.setdefault(
            end.date(), {"last": None, "used": 0.0, "recharged": 0, "n": 0}
        )
        bucket["used"] += used
        return

    cursor = start
    while cursor < end:
        midnight = datetime.combine(
            cursor.date() + timedelta(days=1), time.min, tzinfo=cursor.tzinfo
        )
        chunk_end = min(end, midnight)
        fraction = (chunk_end - cursor).total_seconds() / 3600 / total
        bucket = buckets.setdefault(cursor.date(), {"last": None, "used": 0.0, "recharged": 0, "n": 0})
        bucket["used"] += used * fraction
        cursor = chunk_end


def daily_usage(readings: list[Reading]) -> list[DayUsage]:
    """按天汇总。返回按日期升序，包含区间跨过的空白日。"""
    if not readings:
        return []

    parsed = sorted(
        ((_parse(item.captured_at), item) for item in readings), key=lambda entry: entry[0]
    )
    intervals = [
        _Interval(start, end, first.balance_cents - second.balance_cents)
        for (start, first), (end, second) in zip(parsed, parsed[1:])
        if end > start
    ]
    samples = [interval for interval in intervals if interval.drop >= 0 and interval.hours <= 24]
    fallback_rate = median(sample.drop / sample.hours for sample in samples) if samples else 0.0

    buckets: dict[date, dict] = {}
    for moment, item in parsed:
        bucket = buckets.setdefault(moment.date(), {"last": None, "used": 0.0, "recharged": 0, "n": 0})
        bucket["last"] = item.balance_cents
        bucket["n"] += 1

    for interval in intervals:
        recharged = 0
        if interval.drop < 0:
            recharged = _estimated_recharge(interval, samples, fallback_rate)
        _split_used(buckets, interval.start, interval.end, interval.drop + recharged)
        buckets[interval.end.date()]["recharged"] += recharged

    result = [
        DayUsage(
            day=day,
            balance_cents=bucket["last"],
            used_cents=int(round(bucket["used"])),
            recharged_cents=int(bucket["recharged"]),
            readings=int(bucket["n"]),
        )
        for day, bucket in sorted(buckets.items())
    ]
    return result
