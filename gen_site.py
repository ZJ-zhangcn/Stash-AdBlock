#!/usr/bin/env python3
"""从 Stash/*.stoverride 与 plugins/*.lpx 的元数据生成 site/plugins.json。

站点只读这一份 JSON，元数据永远以覆写/插件文件为准，不在页面里重复维护。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
BASE = "https://zj-zhangcn.github.io/Stash-AdBlock"
OUT = ROOT / "site" / "plugins.json"

YAML = re.compile(r"^(\w+):\s*'?([^'\n]+?)'?\s*$", re.M)
LPX = re.compile(r"^#!(\w+)\s*=\s*(.+?)\s*$", re.M)


def read_meta(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    pairs = LPX.findall(text) if path.suffix == ".lpx" else YAML.findall(text)
    meta = {}
    for k, v in pairs:
        meta.setdefault(k, v)
    return meta, text


def build() -> dict:
    items = []
    for f in sorted((ROOT / "Stash").glob("*.stoverride")):
        meta, text = read_meta(f)
        plugin = ROOT / "plugins" / f"{f.stem}.lpx"
        pmeta, ptext = read_meta(plugin) if plugin.exists() else ({}, "")
        items.append({
            "id": f.stem,
            "name": meta.get("name", f.stem),
            "desc": pmeta.get("desc") or meta.get("desc", ""),
            "icon": f"{BASE}/icons/{meta['icon'].rsplit('/', 1)[-1]}"
            if meta.get("icon") else "",
            "category": meta.get("category", ""),
            "version": meta.get("version", ""),
            "date": meta.get("date", ""),
            "mitm": bool(re.search(r"^\s+mitm:", text, re.M)) or "[MitM]" in ptext,
            "stash": f"{BASE}/Stash/{f.name}",
            "loon": f"{BASE}/plugins/{plugin.name}" if plugin.exists() else "",
        })

    # 只有 Loon 插件、没有 Stash 覆写的条目（第三方覆写移植）也要进画廊，
    # 否则页面看不到，用户只能靠 README 摸地址。
    known = {i["id"] for i in items}
    for plugin in sorted((ROOT / "plugins").glob("*.lpx")):
        if plugin.stem in known:
            continue
        pmeta, ptext = read_meta(plugin)
        items.append({
            "id": plugin.stem,
            "name": pmeta.get("name", plugin.stem),
            "desc": pmeta.get("desc", ""),
            "icon": f"{BASE}/icons/{pmeta['icon'].rsplit('/', 1)[-1]}"
            if pmeta.get("icon") else "",
            "category": pmeta.get("tag", ""),
            "version": pmeta.get("version", ""),
            "date": pmeta.get("date", ""),
            "mitm": "[MitM]" in ptext,
            "stash": "",
            "loon": f"{BASE}/plugins/{plugin.name}",
        })

    if not items:
        raise SystemExit("no overrides found")
    return {
        "repo": "https://github.com/ZJ-zhangcn/Stash-AdBlock",
        "base": BASE,
        "items": items,
    }


def main() -> int:
    data = build()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(data['items'])} item(s) -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
