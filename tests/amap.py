#!/usr/bin/env python3
"""高德地图：只拦截真机捕获的阿里妈妈开屏接口。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "Amap.stoverride"
PLUGIN = ROOT / "plugins" / "Amap.lpx"
CAPTURED = (
    "https://amap-aos-info-nogw.amap.com/ws/aos/alimama/splash_screen_rt?ent=2",
    "https://m5.amap.com/ws/valueadded/alimama/splash_screen",
)
PASS = (
    "https://amap-aos-info-nogw.amap.com/ws/aos/alimama/splash_screen_rt_backup?ent=2",
    "https://amap-aos-info-nogw.amap.com/ws/aos/other?ent=2",
    "https://m5.amap.com/ws/valueadded/weather/v2",
)


def blocked(rule, url):
    kind, pattern, action = rule.split(",", 2)
    return kind == "URL-REGEX" and action.startswith("REJECT") and re.search(pattern, url)


def main():
    assert STASH.is_file(), f"missing {STASH}"
    assert PLUGIN.is_file(), f"missing {PLUGIN}"
    stash_text = STASH.read_text(encoding="utf-8")
    plugin_text = PLUGIN.read_text(encoding="utf-8")
    stash_rules = re.findall(r"(?m)^\s*- '([^']+)'$", stash_text.split("rules:", 1)[1].split("\nhttp:", 1)[0])
    loon_rules = re.findall(r"(?m)^URL-REGEX,.+$", plugin_text.split("[Rule]", 1)[1].split("[MitM]", 1)[0])
    assert len(stash_rules) == len(loon_rules) == 2
    for url in CAPTURED:
        assert any(blocked(r, url) for r in stash_rules), f"Stash misses {url}"
        assert any(blocked(r, url) for r in loon_rules), f"Loon misses {url}"
    for url in PASS:
        assert not any(blocked(r, url) for r in stash_rules), f"Stash overmatches {url}"
        assert not any(blocked(r, url) for r in loon_rules), f"Loon overmatches {url}"
    assert "amap-aos-info-nogw.amap.com" in stash_text.split("mitm:", 1)[1]
    assert "hostname = amap-aos-info-nogw.amap.com, m5.amap.com" in plugin_text
    sys.path.insert(0, str(ROOT))
    from check import check_plugin
    errors = check_plugin(PLUGIN)
    assert not errors, "\n".join(errors)
    print("amap overrides ok (2 narrow splash rules, Stash/Loon parity)")


if __name__ == "__main__":
    main()
