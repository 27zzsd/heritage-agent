"""清洗 UNESCO whc001 原始快照，输出 CSV 与统计报告。"""

from __future__ import annotations

import csv
import html
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from babel import Locale


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_FILE = DATA_DIR / "raw" / "unesco_whc001_20261229.json"
CLEAN_FILE = DATA_DIR / "heritage_clean.csv"
REPORT_FILE = DATA_DIR / "clean_report.json"

CATEGORY_ZH = {
    "Cultural": "文化遗产",
    "Natural": "自然遗产",
    "Mixed": "文化与自然双重遗产",
}

REGION_ZH = {
    "Europe and North America": "欧洲和北美",
    "Asia and the Pacific": "亚洲和太平洋",
    "Latin America and the Caribbean": "拉丁美洲和加勒比",
    "Africa": "非洲",
    "Arab States": "阿拉伯地区",
}

# UNESCO 数据中少量中文名缺失；这里只补答辩常用词的别名，不改写原始字段。
ALIASES = {
    "1442": [
        "丝绸之路：长安—天山廊道",
        "丝绸之路：长安-天山廊道路网",
        "丝绸之路：长安—天山廊道的路网",
    ],
}

FIELDS = [
    "id_no",
    "name_zh",
    "name_en",
    "display_name",
    "aliases",
    "year_inscribed",
    "category_code",
    "category_zh",
    "region",
    "region_zh",
    "states_names",
    "countries_json",
    "iso_codes",
    "is_transnational",
    "lat",
    "lng",
    "point_count",
    "criteria_txt",
    "criteria_codes",
    "danger",
    "area_hectares",
    "description_en",
    "description_zh",
    "source_url",
]


def clean_text(value: Any) -> str:
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(value))
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [item.strip() for item in str(value).split(",") if item.strip()]


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def extract_points(row: dict) -> tuple[list[tuple[float, float]], str]:
    geom = row.get("coordinates")
    if isinstance(geom, dict) and "geometry" in geom:
        geom = geom["geometry"]
    if isinstance(geom, dict):
        points: list[tuple[float, float]] = []
        coords = geom.get("coordinates")
        geom_type = str(geom.get("type") or "")

        def collect(items: Any) -> None:
            if not isinstance(items, (list, tuple)):
                return
            if len(items) >= 2 and all(isinstance(x, (int, float)) for x in items[:2]):
                try:
                    points.append((float(items[0]), float(items[1])))
                except (TypeError, ValueError):
                    pass
                return
            for item in items:
                collect(item)

        collect(coords)
        if points:
            return points, geom_type

    # 备用字段（部分 ODS 数据集会提供）
    geo = row.get("geo_point_2d")
    if isinstance(geo, dict) and geo.get("lon") is not None and geo.get("lat") is not None:
        try:
            return [(float(geo["lon"]), float(geo["lat"]))], "geo_point_2d"
        except (TypeError, ValueError):
            pass
    return [], "missing"


def main() -> None:
    snapshot = json.loads(RAW_FILE.read_text(encoding="utf-8"))
    rows = snapshot["results"]
    locale = Locale.parse("zh_Hans")
    cleaned: list[dict[str, Any]] = []
    missing_zh_ids: list[str] = []
    missing_coord_ids: list[str] = []
    missing_iso_ids: list[str] = []
    missing_criteria_ids: list[str] = []
    point_types: Counter[str] = Counter()

    for row in rows:
        hid = str(row.get("id_no", "")).strip()
        if not hid:
            continue
        name_zh = clean_text(row.get("name_zh"))
        name_en = clean_text(row.get("name_en"))
        if not name_zh:
            missing_zh_ids.append(hid)
        display_name = name_zh or name_en
        date_value = str(row.get("date_inscribed") or "")
        match = re.search(r"\d{4}", date_value)
        year = int(match.group(0)) if match else None
        category_code = str(row.get("category") or "").strip()
        category_zh = CATEGORY_ZH.get(category_code, category_code)
        region = str(row.get("region") or "").strip()
        states = as_list(row.get("states_names"))
        isos = as_list(row.get("iso_codes"))
        if not isos:
            missing_iso_ids.append(hid)

        countries = []
        for index, state in enumerate(states):
            iso = isos[index].upper() if index < len(isos) else ""
            name_zh_country = locale.territories.get(iso, "") if iso else ""
            countries.append({"iso": iso, "name_en": state, "name_zh": name_zh_country or state})
        countries_json = json.dumps(countries, ensure_ascii=False)

        points, geom_type = extract_points(row)
        point_types[geom_type] += 1
        if not points:
            missing_coord_ids.append(hid)
            lat = None
            lng = None
            point_count = 0
        else:
            lng = sum(p[0] for p in points) / len(points)
            lat = sum(p[1] for p in points) / len(points)
            point_count = len(points)

        criteria_txt = str(row.get("criteria_txt") or "")
        criteria_codes = re.findall(r"\(([ivxlcdm]+)\)", criteria_txt, flags=re.I)
        if not criteria_txt:
            missing_criteria_ids.append(hid)
        transnational_raw = row.get("transboundary")
        is_transnational = as_bool(transnational_raw) if transnational_raw is not None else len(states) > 1

        cleaned.append(
            {
                "id_no": hid,
                "name_zh": name_zh,
                "name_en": name_en,
                "display_name": display_name,
                "aliases": "|".join(ALIASES.get(hid, [])),
                "year_inscribed": year if year is not None else "",
                "category_code": category_code,
                "category_zh": category_zh,
                "region": region,
                "region_zh": REGION_ZH.get(region, region),
                "states_names": "|".join(states),
                "countries_json": countries_json,
                "iso_codes": "|".join(isos),
                "is_transnational": str(is_transnational).lower(),
                "lat": "" if lat is None else round(lat, 8),
                "lng": "" if lng is None else round(lng, 8),
                "point_count": point_count,
                "criteria_txt": criteria_txt,
                "criteria_codes": "|".join(code.lower() for code in criteria_codes),
                "danger": str(as_bool(row.get("danger"))).lower(),
                "area_hectares": "" if row.get("area_hectares") is None else row.get("area_hectares"),
                "description_en": clean_text(row.get("short_description_en")),
                "description_zh": clean_text(row.get("short_description_zh")),
                "source_url": f"https://whc.unesco.org/en/list/{hid}",
            }
        )

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with CLEAN_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(cleaned)

    years = [row["year_inscribed"] for row in cleaned if row["year_inscribed"] != ""]
    clean_report = {
        "source_file": str(RAW_FILE),
        "source_total_count": snapshot.get("total_count"),
        "cleaned_count": len(cleaned),
        "unique_id_count": len({row["id_no"] for row in cleaned}),
        "missing_name_zh_count": len(missing_zh_ids),
        "missing_name_zh_ids": missing_zh_ids,
        "missing_coordinates_count": len(missing_coord_ids),
        "missing_coordinates_ids": missing_coord_ids,
        "missing_iso_count": len(missing_iso_ids),
        "missing_iso_ids": missing_iso_ids,
        "missing_criteria_count": len(missing_criteria_ids),
        "missing_criteria_ids": missing_criteria_ids,
        "transnational_count": sum(1 for row in cleaned if row["is_transnational"] == "true"),
        "category_counts": dict(Counter(row["category_zh"] for row in cleaned)),
        "region_counts": dict(Counter(row["region"] for row in cleaned)),
        "year_min": min(years) if years else None,
        "year_max": max(years) if years else None,
        "coordinate_geometry_counts": dict(point_types),
        "alias_overrides": len(ALIASES),
        "notes": [
            "date_inscribed 是列入世界遗产名录的年份，不是建造年代。",
            "name_zh 缺失时 display_name=name_en，并在报告列出缺失 id。",
            "坐标 MultiPoint 使用所有点的平均经纬度作为代表点，point_count 保留点数。",
            "id=148 缺 iso_codes，保留 Heritage 记录但无法建立 LOCATED_IN 关系。",
            "id=1567 与 id=868 在 API 中无坐标，文本可答但不会进入地图接口。",
            "id=1442 丝绸之路中文名为空，额外提供 aliases 中文别名，不改原始字段。",
        ],
    }
    REPORT_FILE.write_text(json.dumps(clean_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in clean_report.items() if not k.endswith("_ids")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
