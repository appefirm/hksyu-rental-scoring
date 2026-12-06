"""Generate Traditional Chinese (zh-Hant) locale entries from Simplified Chinese.

Uses the keys of `EN` in `src/i18n.py` as the Simplified Chinese baseline,
converts them with OpenCC (`s2t`), and writes `src/locales/zh-Hant.json`.

Usage:
    python -m pip install --target .deps opencc-python-reimplemented
    python scripts/build_locales.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".deps"))

from opencc import OpenCC  # noqa: E402

from src.i18n import EN  # noqa: E402


# Normalize OpenCC variants to standard Hong Kong Traditional Chinese characters
POST_FIX = {
    "峯": "峰",
    "裏": "裡",
    "麪": "麵",
    "啓": "啟",
    "爲": "為",
    "喫": "吃",
    "羣": "群",
    "彙": "匯",
    "炮臺山": "炮台山",
    "船塢裡": "船塢里",
    "差館裡": "差館里",
}


def _convert(cc: OpenCC, text: str) -> str:
    out = cc.convert(text)
    for wrong, right in POST_FIX.items():
        out = out.replace(wrong, right)
    return out


def main() -> None:
    cc = OpenCC("s2t")
    out = {src: _convert(cc, src) for src in EN}
    target = ROOT / "src" / "locales" / "zh-Hant.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8",
    )
    changed = sum(1 for k, v in out.items() if k != v)
    print(f"wrote {target.relative_to(ROOT)} · {len(out)} entries · {changed} converted")


if __name__ == "__main__":
    main()
