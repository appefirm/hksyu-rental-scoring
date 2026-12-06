"""用 Google Maps Directions API 回填真实通勤耗时（可选，需要 API Key）。

用法：
    export GOOGLE_MAPS_API_KEY=xxxx
    python3 scripts/fetch_google_commute.py --dry-run          # 先看会改哪些行
    python3 scripts/fetch_google_commute.py --district 北角    # 只回填一个片区
    python3 scripts/fetch_google_commute.py --limit 3          # 试跑 3 条

流程：
  1. 地理编码：Property_Name + District -> (lat, lng)，结果缓存到 data/coordinates.csv
     （若该文件已存在则直接复用，可手工校正坐标后重跑）
  2. 对每套房源 × 2 个目的地 × 3 个时段窗口调用 transit 路线规划
  3. 写回 data/listings.csv 的 Commute_*/Peak_Delay_Ratio_* 列，其余列原样保留

时段窗口固定为「下一个周二」的 08:30 / 18:00 / 14:00（香港时间），
与 PRD §4.1 模式 A 的采集口径一致。

注意：Google 的 transit duration 不含实时路况抖动，峰值拥堵体现在班次与等候上，
因此回填后 Peak_Delay_Ratio 可能低于模型估算值——这是真实值，应据实使用。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
LISTINGS = ROOT / "data" / "listings.csv"
COORDS = ROOT / "data" / "coordinates.csv"

HK_TZ = ZoneInfo("Asia/Hong_Kong")
DEST_COORDS = {
    "HKSYU": (22.2846, 114.1977),   # 树仁大学 宝马山慧翠道 10 号
    "Central": (22.2819, 114.1582),  # 中环 皇后大道中
}
WINDOWS = {"AM": (8, 30), "PM": (18, 0), "Off": (14, 0)}

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
DIRECTIONS_URL = "https://maps.googleapis.com/maps/api/directions/json"


def _get(url: str, params: dict, retries: int = 3) -> dict:
    full = f"{url}?{urllib.parse.urlencode(params)}"
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(full, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"请求失败：{url} ({last_err})")


def _next_tuesday() -> datetime:
    today = datetime.now(HK_TZ)
    delta = (1 - today.weekday()) % 7 or 7
    return (today + timedelta(days=delta)).replace(minute=0, second=0, microsecond=0)


def geocode(name: str, district: str, key: str) -> tuple[float, float]:
    data = _get(
        GEOCODE_URL,
        {"address": f"{name}, {district}, Hong Kong", "key": key, "language": "zh-HK", "region": "hk"},
    )
    if data.get("status") != "OK" or not data.get("results"):
        raise RuntimeError(f"地理编码失败：{name} ({district}) -> {data.get('status')}")
    loc = data["results"][0]["geometry"]["location"]
    return float(loc["lat"]), float(loc["lng"])


def transit_minutes(origin: tuple[float, float], dest: tuple[float, float], when: datetime, key: str) -> int:
    data = _get(
        DIRECTIONS_URL,
        {
            "origin": f"{origin[0]},{origin[1]}",
            "destination": f"{dest[0]},{dest[1]}",
            "mode": "transit",
            "departure_time": int(when.timestamp()),
            "language": "zh-HK",
            "key": key,
        },
    )
    if data.get("status") != "OK" or not data.get("routes"):
        raise RuntimeError(f"路线规划失败：{data.get('status')}")
    leg = data["routes"][0]["legs"][0]
    return max(1, round(leg["duration"]["value"] / 60))


def load_coords() -> dict[str, tuple[float, float]]:
    if not COORDS.exists():
        return {}
    out: dict[str, tuple[float, float]] = {}
    with COORDS.open(encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            out[row["Listing_ID"]] = (float(row["lat"]), float(row["lng"]))
    return out


def save_coords(coords: dict[str, tuple[float, float]]) -> None:
    with COORDS.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Listing_ID", "lat", "lng"])
        for lid, (lat, lng) in sorted(coords.items()):
            writer.writerow([lid, f"{lat:.6f}", f"{lng:.6f}"])


def main() -> int:
    ap = argparse.ArgumentParser(description="回填 Google Maps 真实通勤耗时")
    ap.add_argument("--key", default=os.environ.get("GOOGLE_MAPS_API_KEY", ""), help="Google Maps API Key")
    ap.add_argument("--district", default="", help="只处理指定片区")
    ap.add_argument("--limit", type=int, default=0, help="最多处理 N 条（试跑用）")
    ap.add_argument("--dry-run", action="store_true", help="只打印将执行的操作，不调用 API")
    args = ap.parse_args()

    with LISTINGS.open(encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        fieldnames = reader.fieldnames or []

    if not fieldnames:
        print("listings.csv 为空或缺少表头", file=sys.stderr)
        return 1

    targets = [r for r in rows if not args.district or r["District"] == args.district]
    if args.limit:
        targets = targets[: args.limit]

    if args.dry_run or not args.key:
        print(f"将处理 {len(targets)} 条房源；目的地 {list(DEST_COORDS)}；时段 {list(WINDOWS)}")
        for r in targets[:5]:
            print(f"  - {r['Listing_ID']} {r['Property_Name']} ({r['District']})")
        if not args.key:
            print("\n未提供 API Key（--key 或 GOOGLE_MAPS_API_KEY），仅做预览。", file=sys.stderr)
            return 0
        return 0

    coords = load_coords()
    tuesday = _next_tuesday()
    ok, failed = 0, 0

    for i, row in enumerate(targets, start=1):
        lid = row["Listing_ID"]
        try:
            if lid not in coords:
                coords[lid] = geocode(row["Property_Name"], row["District"], args.key)
            origin = coords[lid]
            for dest, dcoord in DEST_COORDS.items():
                values: dict[str, int] = {}
                for tag, (hh, mm) in WINDOWS.items():
                    when = tuesday.replace(hour=hh, minute=mm)
                    values[tag] = transit_minutes(origin, dcoord, when, args.key)
                row[f"Commute_AM_{dest}"] = values["AM"]
                row[f"Commute_PM_{dest}"] = values["PM"]
                row[f"Commute_Off_{dest}"] = values["Off"]
                row[f"Peak_Delay_Ratio_{dest}"] = round(values["AM"] / max(values["Off"], 1), 2)
            ok += 1
            print(f"[{i}/{len(targets)}] {lid} {row['Property_Name']} 完成")
        except RuntimeError as exc:
            failed += 1
            print(f"[{i}/{len(targets)}] {lid} 跳过：{exc}", file=sys.stderr)
        if i % 10 == 0:
            save_coords(coords)
        time.sleep(0.15)

    save_coords(coords)
    with LISTINGS.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n完成：成功 {ok} 条，失败 {failed} 条。坐标缓存 -> {COORDS}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
