"""下载 UNESCO World Heritage List (whc001) 全量数据并保存原始快照。"""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
API_URL = "https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/records"
PAGE_SIZE = 100


def fetch_all() -> dict:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    all_rows = []
    total_count = None
    offset = 0

    with httpx.Client(
        timeout=60,
        follow_redirects=True,
        headers={"User-Agent": "heritage-course-project/1.0 (educational use)"},
    ) as client:
        while total_count is None or offset < total_count:
            params = {"limit": PAGE_SIZE, "offset": offset}
            response = None
            for attempt in range(5):
                try:
                    response = client.get(API_URL, params=params)
                    response.raise_for_status()
                    break
                except Exception as exc:
                    if attempt == 4:
                        raise RuntimeError(
                            f"UNESCO API 请求失败 offset={offset}: {exc}"
                        ) from exc
                    wait = 2 ** attempt
                    print(f"请求失败，{wait}s 后重试 offset={offset}: {exc}")
                    time.sleep(wait)

            payload = response.json()
            if total_count is None:
                total_count = int(payload["total_count"])
            rows = payload.get("results", [])
            if not rows:
                break
            all_rows.extend(rows)
            offset += len(rows)
            print(f"下载进度 {len(all_rows)}/{total_count}")

    if total_count is not None and len(all_rows) != total_count:
        raise RuntimeError(f"记录数不一致: 下载到 {len(all_rows)}，total_count={total_count}")

    now = datetime.now()
    snapshot = {
        "dataset": "whc001 / UNESCO World Heritage List",
        "source_url": API_URL,
        "license": "CC BY-SA 4.0",
        "attribution": "UNESCO World Heritage Centre",
        "retrieved_at": now.isoformat(timespec="seconds"),
        "total_count": total_count,
        "returned_count": len(all_rows),
        "results": all_rows,
    }
    out = RAW_DIR / f"unesco_whc001_{now:%Y%m%d}.json"
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"原始快照已保存: {out} ({out.stat().st_size} bytes)")
    return snapshot


if __name__ == "__main__":
    fetch_all()
