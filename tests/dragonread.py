#!/usr/bin/env python3
"""番茄小说规则：命中该拦的，且不误伤正片 CDN 与风控域名。

误伤比漏拦更糟——p*-novel-sign / *-reading-video 被拦就是正文打不开。
python3 tests/dragonread.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "DragonRead.stoverride"
PLUGIN = ROOT / "plugins" / "DragonRead.lpx"

# 从文件里取正则，测试跟着文件走
def domregex(text: str) -> dict[str, str]:
    out = {}
    for m in re.finditer(r"DOMAIN-REGEX,(\^[^,]+),", text):
        out.setdefault(m.group(1), m.group(1))
    return out


def lpx_domains(text: str) -> set[str]:
    return {m.group(1) for m in re.finditer(r"^DOMAIN,([^,]+),REJECT", text, re.M)}


MUST_HIT = [
    "ad.zijieapi.com", "ads.zijieapi.com",
    "ads3-normal.zijieapi.com", "ads3-normal-lq.zijieapi.com", "ads5-normal-lf.zijieapi.com",
    "minigame5-normal-hl.zijieapi.com",
    "p3-ad-sign.byteimg.com", "p9-ad-sign.byteimg.com",
    "v5-reading-ad.qznovelvod.com", "v5-se-daily-reading-ad.qznovelvod.com",
]
# 拦了会出事的：正片 CDN、风控、离线包
MUST_MISS = [
    "p9-novel-sign.byteimg.com", "p3-novel-sign.byteimg.com",
    "v5-reading-video.qznovelvod.com",
    "api5-normal-lf.fqnovel.com", "api5-normal-sinfonlineb.fqnovel.com",
    "is.snssdk.com", "gecko.snssdk.com",
    "tnc3-alisc1.zijieapi.com",
]


def main() -> int:
    text = OVERRIDE.read_text(encoding="utf-8")
    pats = list(domregex(text).values())
    assert pats, "no DOMAIN-REGEX found"

    for h in MUST_HIT:
        assert any(re.match(p, h) for p in pats), f"漏拦: {h}"
    for h in MUST_MISS:
        bad = [p for p in pats if re.match(p, h)]
        assert not bad, f"误伤: {h} 被 {bad} 命中"

    # Loon 版逐条列出（没有正则），只保证 MUST_HIT 里列出的具体域名都在
    loon = lpx_domains(PLUGIN.read_text(encoding="utf-8"))
    for h in MUST_HIT:
        assert h in loon, f"Loon 漏: {h}"
    for h in MUST_MISS:
        assert h not in loon, f"Loon 误伤: {h}"

    # 广告预加载：只切路径，不能整域拦 ib.snssdk.com
    assert "URL-REGEX,^https://ib\\.snssdk\\.com/api/ad/preload_ad/v3/,REJECT,no-track" in text
    assert "DOMAIN,ib.snssdk.com" not in text
    lpx = PLUGIN.read_text(encoding="utf-8")
    assert "URL-REGEX,^https://ib\\.snssdk\\.com/api/ad/preload_ad/v3/,REJECT" in lpx
    assert "DOMAIN,ib.snssdk.com" not in lpx
    assert "ib.snssdk.com" in lpx.split("[MitM]")[1]

    # 穿山甲那条必须用 reject-dict（断连会被 SDK 当超时重试）
    assert "reject-dict" in text, "穿山甲接口要用 reject-dict，不能是域名 REJECT"
    assert "api-access.pangolin-sdk-toutiao" in text

    print("dragonread overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
