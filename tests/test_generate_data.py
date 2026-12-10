"""generate_data.py のテスト。

演習で使う性質を確認する。
- Part 1（dbt）: 生データに、直す対象のゆれ・欠損・重複・単位の違いがある
- Part 2（Agentic ML）: 不良と生産条件の関係を、モデルが学習できる
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

import pytest

import generate_data

CSV_FILES = {
    "lines.csv": ["line_id", "line_name", "process", "installed_year"],
    "products.csv": ["product_id", "product_name", "resin", "line_id", "target_mold_temp_c"],
    "production_lots.csv": [
        "lot_id", "production_date", "line_id", "product_id", "shift",
        "produced_qty", "cycle_time_sec", "operator_id",
    ],
    "process_conditions.csv": [
        "lot_id", "mold_temp", "temp_unit", "injection_pressure_mpa",
        "holding_time_sec", "resin_moisture_pct", "material_lot",
    ],
    "inspection_results.csv": ["lot_id", "inspected_at", "inspection_item", "measured_value", "judgment"],
    "maintenance_logs.csv": ["maintenance_id", "line_id", "maintenance_date", "maintenance_type", "description"],
}
NG = {"NG", "ng", "不合格"}


@pytest.fixture(scope="module")
def out_dir(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("data")
    generate_data.generate(path)
    return path


def read_rows(out_dir: Path, name: str) -> list[dict[str, str]]:
    with (out_dir / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def unique_lots(out_dir: Path) -> list[dict[str, str]]:
    seen: dict[str, dict[str, str]] = {}
    for r in read_rows(out_dir, "production_lots.csv"):
        seen.setdefault(r["lot_id"], r)
    return list(seen.values())


def defect_by_lot(out_dir: Path) -> dict[str, bool]:
    result: dict[str, bool] = defaultdict(bool)
    for r in read_rows(out_dir, "inspection_results.csv"):
        result[r["lot_id"]] |= r["judgment"] in NG
    return result


@pytest.mark.parametrize("name,header", CSV_FILES.items())
def test_csv_has_expected_header(out_dir, name, header):
    with (out_dir / name).open(encoding="utf-8") as f:
        assert next(csv.reader(f)) == header


def test_output_is_deterministic(out_dir, tmp_path):
    generate_data.generate(tmp_path)
    for name in CSV_FILES:
        assert (tmp_path / name).read_bytes() == (out_dir / name).read_bytes()


# ---- Part 1: dbt で直す対象 ----

def test_production_lots_contain_exact_duplicates(out_dir):
    rows = read_rows(out_dir, "production_lots.csv")
    counts = Counter(tuple(r.values()) for r in rows)
    duplicated = sum(c - 1 for c in counts.values())
    assert 0.005 <= duplicated / len(rows) <= 0.02
    # 重複は完全一致の行だけ。同じ lot_id で内容が違う行はない
    assert len({r["lot_id"] for r in rows}) == len(counts)


def test_production_date_has_two_formats(out_dir):
    dates = [r["production_date"] for r in read_rows(out_dir, "production_lots.csv")]
    assert any("-" in d for d in dates)
    assert any("/" in d for d in dates)


def test_line_id_has_case_and_space_variants(out_dir):
    ids = {r["line_id"] for r in read_rows(out_dir, "production_lots.csv")}
    assert ids != {i.strip().upper() for i in ids}
    assert {i.strip().upper() for i in ids} == {r["line_id"] for r in read_rows(out_dir, "lines.csv")}


def test_shift_has_japanese_and_code_values(out_dir):
    shifts = {r["shift"] for r in read_rows(out_dir, "production_lots.csv")}
    assert shifts == {"日勤", "夜勤", "D", "N"}


def test_mold_temp_mixes_celsius_and_fahrenheit(out_dir):
    rows = read_rows(out_dir, "process_conditions.csv")
    units = Counter(r["temp_unit"] for r in rows)
    assert set(units) == {"C", "F"}
    assert 0.02 <= units["F"] / len(rows) <= 0.10
    # 華氏の値は、摂氏に直すと摂氏の値と同じ範囲に入る
    for r in rows:
        temp = float(r["mold_temp"])
        celsius = (temp - 32) * 5 / 9 if r["temp_unit"] == "F" else temp
        assert 20 <= celsius <= 120


def test_process_conditions_have_missing_values(out_dir):
    rows = read_rows(out_dir, "process_conditions.csv")
    assert any(r["injection_pressure_mpa"] == "" for r in rows)
    assert any(r["resin_moisture_pct"] == "" for r in rows)
    assert all(r["mold_temp"] != "" for r in rows)


def test_judgment_has_code_variants(out_dir):
    judgments = {r["judgment"] for r in read_rows(out_dir, "inspection_results.csv")}
    assert judgments == {"OK", "ok", "合格", "NG", "ng", "不合格"}


def test_every_lot_has_process_conditions(out_dir):
    lots = {r["lot_id"] for r in unique_lots(out_dir)}
    conditions = [r["lot_id"] for r in read_rows(out_dir, "process_conditions.csv")]
    assert len(conditions) == len(set(conditions))
    assert set(conditions) == lots


# ---- Part 2: 予測の対象と、学習できる関係 ----

def test_recent_lots_are_not_inspected(out_dir):
    inspected = defect_by_lot(out_dir)
    lots = unique_lots(out_dir)
    recent = [r for r in lots if generate_data.parse_date(r["production_date"]) > generate_data.INSPECTION_CUTOFF]
    assert recent
    assert all(r["lot_id"] not in inspected for r in recent)
    old = [r for r in lots if r not in recent]
    assert all(r["lot_id"] in inspected for r in old)


def test_inspected_lot_has_all_items(out_dir):
    items = defaultdict(set)
    for r in read_rows(out_dir, "inspection_results.csv"):
        items[r["lot_id"]].add(r["inspection_item"])
    assert all(v == set(generate_data.INSPECTION_ITEMS) for v in items.values())


def test_overall_defect_rate_is_realistic(out_dir):
    defects = defect_by_lot(out_dir)
    rate = sum(defects.values()) / len(defects)
    assert 0.05 <= rate <= 0.15


def _rate(lot_ids: list[str], defects: dict[str, bool]) -> float:
    return sum(defects[i] for i in lot_ids) / len(lot_ids)


def _moisture_split(out_dir: Path, hygroscopic: bool) -> tuple[list[str], list[str]]:
    """検査済みのロットを、樹脂の吸湿性で絞ってから、水分が高い・低いに分ける。"""
    defects = defect_by_lot(out_dir)
    lots = {r["lot_id"]: r for r in unique_lots(out_dir)}
    resin = {r["product_id"]: r["resin"] for r in read_rows(out_dir, "products.csv")}
    rows = [
        r for r in read_rows(out_dir, "process_conditions.csv")
        if r["lot_id"] in defects and r["resin_moisture_pct"] != ""
        and (resin[lots[r["lot_id"]]["product_id"]] in generate_data.HYGROSCOPIC_RESINS) == hygroscopic
    ]
    high = [r["lot_id"] for r in rows if float(r["resin_moisture_pct"]) >= 0.20]
    low = [r["lot_id"] for r in rows if float(r["resin_moisture_pct"]) < 0.10]
    return high, low


def test_high_moisture_raises_defect_rate_only_for_hygroscopic_resins(out_dir):
    # PBT・ABS・PC は吸湿する樹脂で、乾燥不足が不良の原因になる
    defects = defect_by_lot(out_dir)
    high, low = _moisture_split(out_dir, hygroscopic=True)
    assert high and low
    assert _rate(high, defects) >= 2 * _rate(low, defects)


def test_moisture_does_not_affect_non_hygroscopic_resins(out_dir):
    # PP・POM は吸湿しにくく、通常は乾燥が要らない。水分で不良率が大きく変わらない
    defects = defect_by_lot(out_dir)
    high, low = _moisture_split(out_dir, hygroscopic=False)
    assert high and low
    assert _rate(high, defects) < 1.5 * max(_rate(low, defects), 0.01)


def test_high_moisture_lots_cluster_in_some_material_lots(out_dir):
    # 乾燥が足りない材料ロットがあり、そこから作ったロットの水分が高い
    by_material = defaultdict(list)
    for r in read_rows(out_dir, "process_conditions.csv"):
        if r["resin_moisture_pct"] != "":
            by_material[r["material_lot"]].append(float(r["resin_moisture_pct"]))
    means = {k: sum(v) / len(v) for k, v in by_material.items()}
    wet = [k for k, m in means.items() if m >= 0.20]
    assert 0.03 <= len(wet) / len(means) <= 0.25
    assert min(means.values()) < 0.12


def test_uninspected_lots_include_a_wet_hygroscopic_material_lot(out_dir):
    # Part 3 で「材料ロット単位でまとめて再乾燥する」を見せるため、予測の対象のロットに乾燥不足の材料ロットを入れる
    lots = {r["lot_id"]: r for r in unique_lots(out_dir)}
    resin = {r["product_id"]: r["resin"] for r in read_rows(out_dir, "products.csv")}
    wet_lots = defaultdict(int)
    for r in read_rows(out_dir, "process_conditions.csv"):
        lot = lots[r["lot_id"]]
        if (generate_data.parse_date(lot["production_date"]) > generate_data.INSPECTION_CUTOFF
                and resin[lot["product_id"]] in generate_data.HYGROSCOPIC_RESINS
                and r["resin_moisture_pct"] != "" and float(r["resin_moisture_pct"]) >= 0.18):
            wet_lots[r["material_lot"]] += 1
    assert max(wet_lots.values(), default=0) >= 3


def test_mold_temp_deviation_raises_defect_rate(out_dir):
    defects = defect_by_lot(out_dir)
    lots = {r["lot_id"]: r for r in unique_lots(out_dir)}
    target = {r["product_id"]: float(r["target_mold_temp_c"]) for r in read_rows(out_dir, "products.csv")}
    far, near = [], []
    for r in read_rows(out_dir, "process_conditions.csv"):
        if r["lot_id"] not in defects:
            continue
        temp = float(r["mold_temp"])
        celsius = (temp - 32) * 5 / 9 if r["temp_unit"] == "F" else temp
        dev = abs(celsius - target[lots[r["lot_id"]]["product_id"]])
        (far if dev >= 5 else near if dev < 2 else []).append(r["lot_id"])
    assert _rate(far, defects) >= 2 * _rate(near, defects)


def test_long_interval_since_maintenance_raises_defect_rate(out_dir):
    defects = defect_by_lot(out_dir)
    maint = defaultdict(list)
    for r in read_rows(out_dir, "maintenance_logs.csv"):
        maint[r["line_id"]].append(generate_data.parse_date(r["maintenance_date"]))
    long_, short = [], []
    for r in unique_lots(out_dir):
        if r["lot_id"] not in defects:
            continue
        day = generate_data.parse_date(r["production_date"])
        past = [d for d in maint[r["line_id"].strip().upper()] if d <= day]
        if not past:
            continue
        days = (day - max(past)).days
        (long_ if days >= 35 else short if days < 15 else []).append(r["lot_id"])
    assert _rate(long_, defects) >= 1.5 * _rate(short, defects)
