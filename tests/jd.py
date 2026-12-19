#!/usr/bin/env python3
"""京东：开屏窄规则 + 主网关响应净化脚本，Stash/Loon 对齐。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "JD.stoverride"
PLUGIN = ROOT / "plugins" / "JD.lpx"
SCRIPT_URL = "https://raw.githubusercontent.com/zbsdsb/loon-adblock-plugins/890f64953efc870d4ca6cc5ec19b048c88ec73bb/JD_remove_ads_v2.js"


def stash_rules(text):
    return re.findall(r"^\s*- '([^']+)'\s*$", text.split("rules:", 1)[1].split("script-providers:", 1)[0], re.M)


def hit(rule, url):
    if rule.startswith("DOMAIN,"):
        return url.split("/", 3)[2] == rule.split(",")[1]
    if rule.startswith("DOMAIN-SUFFIX,"):
        host = url.split("/", 3)[2]
        return host == rule.split(",")[1] or host.endswith("." + rule.split(",")[1])
    if rule.startswith("URL-REGEX,"):
        pattern = rule.split(",", 1)[1].rsplit(",REJECT", 1)[0]
        return re.search(pattern, url) is not None
    return False


def main() -> int:
    stash = STASH.read_text(encoding="utf-8")
    loon = PLUGIN.read_text(encoding="utf-8")
    rs = stash_rules(stash)
    assert len(rs) == 6
    policy = next(r for r in rs if "smart_delivery_strategy" in r)
    assert hit(policy, "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy&x=1")
    assert hit(policy, "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy")
    assert not hit(policy, "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy_v2x")
    creative = next(r for r in rs if "360buyimg" in r)
    assert hit(creative, "https://m.360buyimg.com/mobilecms/s1125x2436_jfs/t1/x.jpg")
    assert not hit(creative, "https://m.360buyimg.com/mobilecms/s714x714_jfs/t1/x.jpg")
    assert not hit(creative, "https://m.360buyimg.com/mobilecms/s1242x130_jfs/t1/x.jpg")
    for url in ("https://api.m.jd.com/client.action?functionId=wareBusiness", "https://api.m.jd.com/client.action?functionId=orderList"):
        assert not any(hit(r, url) for r in rs), url
    assert SCRIPT_URL in stash and SCRIPT_URL in loon
    assert "type: response" in stash and "http-response" in loon and "requires-body=true" in loon
    assert "hostname = m.360buyimg.com, api.m.jd.com" in loon
    assert "no-track" not in loon
    print(f"jd overrides ok ({len(rs)} rules + pinned response script)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
