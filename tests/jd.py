#!/usr/bin/env python3
"""京东：开屏窄规则 + 主网关响应净化脚本，Stash/Loon 对齐。"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "JD.stoverride"
PLUGIN = ROOT / "plugins" / "JD.lpx"
SCRIPT_URL = "https://raw.githubusercontent.com/zbsdsb/loon-adblock-plugins/890f64953efc870d4ca6cc5ec19b048c88ec73bb/JD_remove_ads_v2.js"
STRIP_URL = "https://zj-zhangcn.github.io/Stash-AdBlock/scripts/JD.strip-encrypt-headers.js"
STRIP_SCRIPT = ROOT / "scripts" / "JD.strip-encrypt-headers.js"


def run_strip(headers):
    harness = """
const headers = JSON.parse(process.argv[2]);
global.$request = {headers};
global.$done = (value) => process.stdout.write(JSON.stringify(value || {}));
require(process.argv[1]);
"""
    out = subprocess.run(
        ["node", "-e", harness, str(STRIP_SCRIPT), json.dumps(headers)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out.stdout)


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
    assert STRIP_URL in stash and STRIP_URL in loon
    assert "type: request" in stash and "http-request ^https:\\/\\/api\\.m\\.jd\\.com\\/ " in loon
    assert "J-E-C" in STRIP_SCRIPT.read_text(encoding="utf-8")
    stripped = run_strip({"J-E-C": "1", "J-E-H": "1", "Available-Dictionary": "x", "User-Agent": "ua"})
    assert stripped == {"headers": {"User-Agent": "ua"}}, stripped
    assert run_strip({"User-Agent": "ua"}) == {}
    assert "type: response" in stash and "http-response" in loon and "requires-body=true" in loon
    assert "hostname = m.360buyimg.com, api.m.jd.com" in loon
    assert "no-track" not in loon
    print(f"jd overrides ok ({len(rs)} rules + request header strip + pinned response script)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
