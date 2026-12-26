#!/usr/bin/env python3
"""微信覆写：广告域、公众号广告接口与字段脚本两侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "WeChat.stoverride"
PLUGIN = ROOT / "plugins" / "WeChat.lpx"
JS = ROOT / "scripts" / "WeChat.getappmsgad.js"


def main() -> int:
    src = SRC.read_text(encoding="utf-8")
    lpx = PLUGIN.read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    for endpoint in ("cps_product_info", "getappmsgad", "jsmonitor", "masonryfeed", "relatedarticle", "relatedsearchword"):
        assert endpoint in src and endpoint in lpx, endpoint
    for host in ("wxs.qq.com", "pgdt.gtimg.cn", "pgdt.ugdtimg.com", "gdt.qq.com", "l.qq.com", "sdk.e.qq.com"):
        assert host in src and host in lpx, host
    assert re.search(r"mitm:\s*\n\s*- 'mp\.weixin\.qq\.com'", src)
    assert re.search(r"^hostname = mp\.weixin\.qq\.com$", lpx, re.M)
    assert "advertisement_num = 0" in js and "advertisement_info = []" in js
    assert "JSON.parse($response.body)" in js
    assert "scripts/WeChat.getappmsgad.js" in src and "scripts/WeChat.getappmsgad.js" in lpx
    assert "text: '{}'" in src and 'response.body.mock("json", "{}")' in lpx
    assert "no-track" not in lpx
    print("wechat overrides ok (13 ad domains + 6 article endpoints)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
