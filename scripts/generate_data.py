"""製造業（射出成形）の架空の生データ（CSV）を生成する。

    uv run python scripts/generate_data.py           # data/ に出力
    uv run python scripts/generate_data.py <出力先>

演習で使う性質を、次のように意図的に入れている。
- Part 1（dbt）で直す対象
  - production_lots: 完全一致の重複行（約 1%）、日付の書式が 2 種類（YYYY-MM-DD と YYYY/MM/DD）、
    line_id の小文字・末尾空白、shift のコード値（日勤・夜勤と D・N）
  - process_conditions: 金型温度の単位が摂氏と華氏の混在（temp_unit）、射出圧力と樹脂水分の欠損
  - inspection_results: 判定のコード値のゆれ（OK・ok・合格 / NG・ng・不合格）
- Part 2（Agentic ML）で学習させる関係（不良になる確率を上げる要因）
  - 金型温度と製品の目標温度との差が大きい（L03 は 2026-10 以降に温度が高めにずれる）
  - 樹脂の水分が多い（吸湿性の樹脂 PBT・ABS・PC だけ。PP・POM は吸湿しにくく、水分は不良に効かない）。
    水分は材料ロットごとの基準値にばらつきを足した値で、乾燥が足りない材料ロットがある
  - 前回の保全からの日数が長い
  - 夜勤
- INSPECTION_CUTOFF より後に生産したロットは未検査（Part 2 で不良リスクを予測する対象）
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import random
import sys
from pathlib import Path

SEED = 20270115
START = dt.date(2026, 6, 1)
END = dt.date(2026, 12, 31)
INSPECTION_CUTOFF = dt.date(2026, 12, 17)
LOTS_PER_SHIFT = 3
INSPECTION_ITEMS = ["DIM", "WGT", "APP"]
# 吸湿する樹脂。成形前の除湿乾燥が要り、乾燥不足が不良の原因になる
HYGROSCOPIC_RESINS = {"PBT", "ABS", "PC"}
# 乾燥が足りない材料ロットの割合
WET_MATERIAL_LOT_RATE = 0.12
# 予測の対象（12 月の未検査ロット）に、乾燥不足の材料ロットを必ず含める（Part 3 で材料ロット単位の対処を見せるため）
FORCED_WET_MATERIAL_LOTS = {"RM-PBT-202612-2", "RM-ABS-202612-1"}

LINES = [
    ("L01", "射出成形1号ライン", "射出成形", 2015),
    ("L02", "射出成形2号ライン", "射出成形", 2018),
    ("L03", "射出成形3号ライン", "射出成形", 2012),
    ("L04", "射出成形4号ライン", "射出成形", 2021),
]
# product_id, 製品名, 樹脂, ライン, 目標金型温度（℃）, 射出圧力の基準（MPa）, サイクルタイムの基準（秒）
PRODUCTS = [
    ("PR001", "樹脂カバーS", "PP", "L01", 45.0, 80.0, 28.0),
    ("PR002", "樹脂カバーL", "PP", "L01", 50.0, 90.0, 35.0),
    ("PR003", "コネクタハウジング", "PBT", "L02", 70.0, 110.0, 22.0),
    ("PR004", "ギアケース", "POM", "L03", 80.0, 120.0, 40.0),
    ("PR005", "スイッチノブ", "ABS", "L03", 60.0, 95.0, 18.0),
    ("PR006", "ランプレンズ", "PC", "L04", 85.0, 130.0, 45.0),
]
# 検査項目: 規格の中心値、規格の幅（±）、OK のときのばらつき（標準偏差）
SPECS = {"DIM": (25.00, 0.10, 0.03), "WGT": (12.0, 0.5, 0.15), "APP": (0.0, 2.0, 0.6)}
MAINTENANCE_DESCRIPTIONS = [
    "金型清掃とエジェクタピンの点検",
    "ヒーターバンドの点検と温度センサーの校正",
    "スクリュー・逆止弁の摩耗点検",
    "油圧ユニットの作動油交換",
    "金型温度調節機のフィルター清掃",
]


def parse_date(text: str) -> dt.date:
    """YYYY-MM-DD と YYYY/MM/DD の両方を読む。"""
    return dt.date.fromisoformat(text.strip().replace("/", "-"))


def _weekdays() -> list[dt.date]:
    days = (END - START).days + 1
    return [d for d in (START + dt.timedelta(days=i) for i in range(days)) if d.weekday() < 5]


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def build_maintenance(rng: random.Random) -> list[list]:
    """ライン別の保全履歴。間隔は 18〜50 日でばらつかせる。"""
    rows: list[list] = []
    n = 0
    for line_id, *_ in LINES:
        day = dt.date(2026, 5, 15) + dt.timedelta(days=rng.randint(0, 10))
        while day <= END:
            n += 1
            rows.append([f"MT-{n:04d}", line_id, day.isoformat(), "定期保全", rng.choice(MAINTENANCE_DESCRIPTIONS)])
            day += dt.timedelta(days=rng.randint(18, 50))
    return rows


def _days_since(day: dt.date, maint_days: list[dt.date]) -> int:
    return (day - max(d for d in maint_days if d <= day)).days


def _temp_offset(line_id: str, day: dt.date) -> float:
    # L03 は 2026-10 以降、金型温度調節機の劣化で温度が高めにずれる
    return 3.0 if line_id == "L03" and day >= dt.date(2026, 10, 1) else 0.0


def _defect_probability(temp_dev: float, moisture: float, resin: str, days_since: int, night: bool) -> float:
    z = (
        -5.25
        + 0.60 * abs(temp_dev)
        + (25.0 * max(0.0, moisture - 0.12) if resin in HYGROSCOPIC_RESINS else 0.0)
        + 0.06 * max(0, days_since - 20)
        + (0.35 if night else 0.0)
    )
    return 1 / (1 + math.exp(-z))


def _material_moisture(material_lot: str, bases: dict[str, float], rng: random.Random) -> float:
    """材料ロットごとの水分の基準値に、ロットごとのばらつきを足す。"""
    if material_lot not in bases:
        wet = rng.random() < WET_MATERIAL_LOT_RATE or material_lot in FORCED_WET_MATERIAL_LOTS
        bases[material_lot] = rng.uniform(0.22, 0.28) if wet else max(rng.gauss(0.10, 0.025), 0.04)
    return min(max(bases[material_lot] + rng.gauss(0, 0.02), 0.03), 0.35)


def _line_variant(line_id: str, rng: random.Random) -> str:
    r = rng.random()
    if r < 0.05:
        return line_id.lower()
    if r < 0.08:
        return line_id + " "
    return line_id


def _judgment(ok: bool, rng: random.Random) -> str:
    r = rng.random()
    variants = ("OK", "ok", "合格") if ok else ("NG", "ng", "不合格")
    return variants[0] if r < 0.85 else variants[1] if r < 0.92 else variants[2]


def _measure(item: str, ok: bool, rng: random.Random) -> float:
    center, width, sd = SPECS[item]
    if item == "APP":
        # 外観は傷・異物の点数（0 が最良）。OK は規格内、NG は規格外
        value = abs(rng.gauss(0, sd)) if ok else width + rng.uniform(0.5, 3.0)
        return round(min(value, width - 0.1) if ok else value, 1)
    if ok:
        value = min(max(rng.gauss(center, sd), center - width * 0.95), center + width * 0.95)
    else:
        value = center + rng.choice([-1, 1]) * width * rng.uniform(1.1, 1.8)
    return round(value, 3)


def build_lots(rng: random.Random, maintenance: list[list]) -> dict[str, list[list]]:
    maint_days: dict[str, list[dt.date]] = {}
    for _, line_id, day, *_ in maintenance:
        maint_days.setdefault(line_id, []).append(dt.date.fromisoformat(day))
    products_by_line: dict[str, list[tuple]] = {}
    for p in PRODUCTS:
        products_by_line.setdefault(p[3], []).append(p)

    lots: list[list] = []
    conditions: list[list] = []
    inspections: list[list] = []
    material_bases: dict[str, float] = {}
    for day in _weekdays():
        for line_id, *_ in LINES:
            days_since = _days_since(day, maint_days[line_id])
            for shift, code in (("日勤", "D"), ("夜勤", "N")):
                for k in range(1, LOTS_PER_SHIFT + 1):
                    pid, _, resin, _, target, pressure, cycle = rng.choice(products_by_line[line_id])
                    lot_id = f"LOT-{day:%Y%m%d}-{line_id}-{code}{k}"
                    date_text = day.strftime("%Y/%m/%d") if rng.random() < 0.10 else day.isoformat()
                    shift_text = code if rng.random() < 0.15 else shift
                    row = [
                        lot_id, date_text, _line_variant(line_id, rng), pid, shift_text,
                        rng.randint(800, 1200), round(rng.gauss(cycle, cycle * 0.04), 1), f"OP-{rng.randint(1, 24):03d}",
                    ]
                    lots.append(row)
                    if rng.random() < 0.01:
                        lots.append(list(row))

                    temp_dev = rng.gauss(_temp_offset(line_id, day), 2.5)
                    material_lot = f"RM-{resin}-{day:%Y%m}-{rng.randint(1, 4)}"
                    moisture = _material_moisture(material_lot, material_bases, rng)
                    celsius = target + temp_dev
                    fahrenheit = rng.random() < 0.05
                    conditions.append([
                        lot_id,
                        round(celsius * 9 / 5 + 32 if fahrenheit else celsius, 1),
                        "F" if fahrenheit else "C",
                        "" if rng.random() < 0.02 else round(rng.gauss(pressure, 4.0), 1),
                        round(rng.gauss(8.0, 1.0), 1),
                        "" if rng.random() < 0.03 else round(moisture, 3),
                        material_lot,
                    ])

                    if day > INSPECTION_CUTOFF:
                        continue
                    defective = rng.random() < _defect_probability(temp_dev, moisture, resin, days_since, shift == "夜勤")
                    ng_item = rng.choices(INSPECTION_ITEMS, weights=[3, 2, 5])[0] if defective else None
                    inspected_at = dt.datetime.combine(day + dt.timedelta(days=1), dt.time(10, 0))
                    for item in INSPECTION_ITEMS:
                        ok = item != ng_item
                        inspections.append([
                            lot_id, inspected_at.isoformat(sep=" "), item, _measure(item, ok, rng), _judgment(ok, rng),
                        ])
    return {"production_lots": lots, "process_conditions": conditions, "inspection_results": inspections}


def generate(out_dir: Path) -> None:
    rng = random.Random(SEED)
    maintenance = build_maintenance(rng)
    tables = build_lots(rng, maintenance)
    _write_csv(out_dir / "lines.csv", ["line_id", "line_name", "process", "installed_year"], [list(x) for x in LINES])
    _write_csv(
        out_dir / "products.csv",
        ["product_id", "product_name", "resin", "line_id", "target_mold_temp_c"],
        [list(p[:5]) for p in PRODUCTS],
    )
    _write_csv(
        out_dir / "production_lots.csv",
        ["lot_id", "production_date", "line_id", "product_id", "shift", "produced_qty", "cycle_time_sec", "operator_id"],
        tables["production_lots"],
    )
    _write_csv(
        out_dir / "process_conditions.csv",
        ["lot_id", "mold_temp", "temp_unit", "injection_pressure_mpa", "holding_time_sec", "resin_moisture_pct", "material_lot"],
        tables["process_conditions"],
    )
    _write_csv(
        out_dir / "inspection_results.csv",
        ["lot_id", "inspected_at", "inspection_item", "measured_value", "judgment"],
        tables["inspection_results"],
    )
    _write_csv(
        out_dir / "maintenance_logs.csv",
        ["maintenance_id", "line_id", "maintenance_date", "maintenance_type", "description"],
        maintenance,
    )


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "data"
    generate(out_dir)
    print(f"generated: {out_dir}")


if __name__ == "__main__":
    main()
