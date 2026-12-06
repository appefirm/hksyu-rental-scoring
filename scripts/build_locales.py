"""从简体原文生成繁體（zh-Hant）词条。

做法：以 `src/i18n.py` 里 EN 字典的 **key**（也就是简体原文）为准，
用 OpenCC 的 s2t 规则转成繁體，写到 `src/locales/zh-Hant.json`。
这样界面只维护「简体 + 英文」两份，繁體永远是机械转换的结果，不会漏词或走神。

运行：
    # opencc 未装进主环境时，先装到项目内的 .deps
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


# OpenCC 偶尔会给出香港不常用的异体字，这里统一修正为香港常用繁體字形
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
