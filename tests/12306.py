#!/usr/bin/env python3
"""铁路12306 覆写：SDK 域名、请求脚本与业务域隔离。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "12306.stoverride"
PLUGIN = ROOT / "plugins" / "12306.lpx"
SCRIPT = ROOT / "scripts" / "12306-request.js"

MUST_REJECT = {
    "api.htp.ad-scope.com.cn",
    "api-htp.beizi.biz",
    "sdk.beizi.biz",
}
BUSINESS = {"mobile.12306.cn", "www.12306.cn", "wifi.12306.cn"}


def domain_rules(text: str) -> set[str]:
    return set(re.findall(r"DOMAIN,([^,]+),(?:REJECT|DIRECT)", text))


def main() -> int:
    stash = STASH.read_text(encoding="utf-8")
    loon = PLUGIN.read_text(encoding="utf-8")
    script = SCRIPT.read_text(encoding="utf-8")

    assert MUST_REJECT <= domain_rules(stash)
    assert MUST_REJECT <= domain_rules(loon)
    assert "DOMAIN,ad.12306.cn,DIRECT" in stash
    assert "DOMAIN,ad.12306.cn,DIRECT" in loon
    assert "DOMAIN,ad.12306.cn,REJECT" not in stash
    assert "DOMAIN,ad.12306.cn,REJECT" not in loon

    assert not (MUST_REJECT & BUSINESS)
    assert "ad\\.12306\\.cn/ad/ser/getAdList" in stash
    assert "mobile\\.12306\\.cn/otsmobile/app/mgs(?:/mgw)?\\.htm" in stash
    assert "mgs(?:/mgw)?\\.htm" in script
    assert "requires-body=true" in loon
    assert "com.cars.otsmobile.newHomePageBussData" in script
    assert 'placement === "0007"' in script
    assert 'placement === "G0054"' in script
    assert "return $done({});" in script

    print("12306 overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())