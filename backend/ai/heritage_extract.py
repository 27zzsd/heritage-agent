"""从管理员填写的一段介绍文字中提取结构化遗产字段。

约束：
- 只抽取原文明确出现的信息，不根据模型常识补全；
- 提取结果还要经过本地图谱已有的类别、地区、国家、标准校验；
- 没有识别到的字段直接不出现在返回字典中。
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from ai.heritage_admin import get_admin_meta
from ai.heritage_queries import CRITERIA_ORDER, normalize_category


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / "backend" / ".env", override=True)


def _llm() -> ChatOpenAI:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("未配置 DASHSCOPE_API_KEY，无法自动识别")
    return ChatOpenAI(
        model=os.getenv("DASHSCOPE_MODEL", "qwen4-max"),
        api_key=api_key,
        base_url=os.getenv(
            "DASHSCOPE_BASE_URL",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        ),
        streaming=False,
        temperature=0,
        timeout=60,
        # 与聊天模型一致：忽略系统代理，避免本机代理导致 DashScope 连接断开。
        http_client=httpx.Client(trust_env=False),
    )


def _json_object(text: Any) -> dict:
    if isinstance(text, list):
        text = "".join(
            str(block.get("text") or "") if isinstance(block, dict) else str(block)
            for block in text
        )
    raw = str(text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw)
    match = re.search(r"\{[\s\S]*\}", raw)
    if not match:
        return {}
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _optional_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def extract_heritage_fields(name: str, text: str) -> dict:
    """调用模型从介绍文字抽取字段，并在本地元数据范围内校验。"""
    name = str(name or "").strip()
    text = str(text or "").strip()
    if not text:
        return {}

    meta = get_admin_meta()
    category_lines = "、".join(
        f"{row['code']}={row.get('name_zh') or row['code']}" for row in meta["categories"]
    )
    region_lines = "、".join(
        f"{row['name']}={row.get('name_zh') or row['name']}" for row in meta["regions"]
    )
    country_lines = "、".join(
        f"{row['iso']}={row.get('name_zh') or row.get('name_en') or row['iso']}"
        for row in meta["countries"]
    )
    criteria_line = "、".join(CRITERIA_ORDER)
    prompt = f"""你是数据抽取工具，只能做“从原文提取”，不能补全或猜测。

请从下面这段介绍中抽取世界遗产字段。只有原文明确出现的信息才能填写：
- 列入年份：仅在出现“列入《世界遗产名录》”“入选”“收录”等表述并给出四位年份时填写；
- 类别：只能从 {category_lines} 中选，无法确定就 null；
- 地区：只能从 {region_lines} 中选，无法确定就 null；
- 国家：使用 ISO 代码数组，只能使用以下国家：{country_lines}；
- 入选标准：只能从 {criteria_line} 中选，返回代码数组；
- 别名：原文明确出现“又名/别称/也称/简称”等表述时填写；
- 纬度/经度：原文明确给出数字坐标时填写，否则 null；
- 面积（公顷）：原文明确给出时填写，否则 null；
- 濒危：原文明确说列入濒危名录时为 true，否则 null。

注意：
1. 名称“{name}”只用于帮助理解，不要因为名称而猜测年份、国家、类别；
2. 如果原文说“未列入”“不是世界遗产”，不要提取为世界遗产字段；
3. 原文没有的字段必须为 null 或空数组，不要从记忆补全；
4. 只返回一个 JSON 对象，不要 markdown 代码块，不要解释。

JSON 字段：
year_inscribed, category_code, region, countries, criteria_codes, aliases, lat, lng, area_hectares, danger

介绍原文：
{text}"""

    response = _llm().invoke(prompt)
    data = _json_object(getattr(response, "content", response))

    result: dict[str, Any] = {}
    year = _optional_int(data.get("year_inscribed"))
    if year is not None and 1000 <= year <= 2100:
        result["year_inscribed"] = year

    category = None
    if data.get("category_code"):
        try:
            category = normalize_category(data.get("category_code"))
        except ValueError:
            category = None
    if category and category in {row["code"] for row in meta["categories"]}:
        result["category_code"] = category

    region_map = {row["name"]: row for row in meta["regions"]}
    region_zh_map = {
        row.get("name_zh"): row["name"]
        for row in meta["regions"]
        if row.get("name_zh")
    }
    region = data.get("region")
    if region:
        region = region_map.get(region) or region_zh_map.get(region)
        if region:
            result["region"] = region["name"] if isinstance(region, dict) else region

    country_map: dict[str, str] = {}
    for row in meta["countries"]:
        iso = str(row["iso"]).upper()
        country_map[iso.lower()] = iso
        if row.get("name_zh"):
            country_map[str(row["name_zh"]).lower()] = iso
        if row.get("name_en"):
            country_map[str(row["name_en"]).lower()] = iso
    countries = []
    for item in data.get("countries") or []:
        code = country_map.get(str(item).strip().lower())
        if code and code not in countries:
            countries.append(code)
    if countries:
        result["countries"] = countries

    criteria_set = {row["code"] for row in meta["criteria"]}
    criteria = []
    for item in data.get("criteria_codes") or []:
        code = str(item).strip().strip("()")
        if code in criteria_set and code not in criteria:
            criteria.append(code)
    if criteria:
        result["criteria_codes"] = sorted(
            criteria,
            key=lambda code: CRITERIA_ORDER.index(code) if code in CRITERIA_ORDER else 99,
        )

    aliases = []
    for item in data.get("aliases") or []:
        clean = str(item).strip()
        if clean and clean != name and clean not in aliases:
            aliases.append(clean)
    if aliases:
        result["aliases"] = aliases[:20]

    lat = _optional_float(data.get("lat"))
    lng = _optional_float(data.get("lng"))
    if lat is not None and lng is not None and -90 <= lat <= 90 and -180 <= lng <= 180:
        result["lat"] = lat
        result["lng"] = lng

    area = _optional_float(data.get("area_hectares"))
    if area is not None and area >= 0:
        result["area_hectares"] = area

    if data.get("danger") is True:
        result["danger"] = True

    return result
