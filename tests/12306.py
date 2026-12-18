#!/usr/bin/env python3
"""铁路12306 覆写：静态证据域名命中、业务域不误拦、Stash/Loon parity。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "12306.stoverride"
PLUGIN = ROOT / "plugins" / "12306.lpx"
MUST_HIT = {
    "api.htp.ad-scope.com.cn",
    "api-htp.beizi.biz",
    "sdk.beizi.biz",
}
BUSINESS = {
    "mobile.12306.cn",
    "www.12306.cn",
    "wifi.12306.cn",
}


def stash_rules() -> list[str]:
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", STASH.read_text(), re.M)
            if r.startswith("DOMAIN,")]


def loon_rules() -> list[str]:
    return [line.strip() for line in PLUGIN.read_text().splitlines()
            if line.startswith("DOMAIN,")]


def hit(rule: str, host: str) -> bool:
    _, target, *_ = rule.split(",")
    return target == host


def main() -> int:
    stash = stash_rules()
    loon = loon_rules()
    assert len(stash) == len(MUST_HIT) == len(loon), (stash, loon)
    assert all(r.endswith(",REJECT,no-track") for r in stash)
    assert loon == [r.replace(",no-track", "") for r in stash]
    for host in MUST_HIT:
        assert any(hit(r, host) for r in stash), f"未覆盖静态证据域: {host}"
    for host in BUSINESS:
        assert not any(hit(r, host) for r in stash), f"误拦业务域: {host}"
    text = STASH.read_text()
    for marker in ("BonSplashAD", "BeiZiSplash", "MSSplashAd", "req_ad"):
        assert marker in text, f"证据说明缺少: {marker}"
    print(f"12306 overrides ok ({len(stash)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
