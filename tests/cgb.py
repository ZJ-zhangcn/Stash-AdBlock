#!/usr/bin/env python3
"""发现精彩（广发）覆写：开屏素材路径规则 + 浮窗 jq + 双侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "CGB.stoverride"
PLUGIN = ROOT / "plugins" / "CGB.lpx"

BUSINESS = ("static.95508.com", "8.95508.com", "wap.cgbchina.com.cn",
            "uem.cgbchina.com.cn", "cbae.cgbchina.com.cn", "sbzw.cgbchina.com.cn")

REAL = (
    "https://static.95508.com/mmg/ciop/sysabbr/cmep/images/popupads/20261225/cmep_1798163409550_%E5%90%AF%E5%8A%A8%E9%A1%B5-1125%C3%972436.png",
    "https://static.95508.com/mmg/ciop/sysabbr/cmep/images/popupads/20261223/cmep_1797996454997_QDY.jpg",
)
REAL = REAL + (
    "https://static.95508.com/mmg/ciop/sysabbr/cmep/images/apppopupads/20261215/cmep_1797331861541_x.png",
)
NEGATIVE = (
    "https://static.95508.com/mmg/ciop/images/subfield/floorImages/20260121/CIOP_1768979026022_%E5%88%87%E5%9B%BE%205-%E9%87%91%E5%88%9A%E4%BD%8D.png",
    "https://static.95508.com/mmg/images/subfield/floorImages/20260104/a.png",
)
FLOAT_URL = ("https://wap.cgbchina.com.cn/mdpNativeApi/cawp/h5-wealth-app/noSessionServlet/"
             "cawp/base/getPersonalizedRecommendations.fun")


def rules(text):
    body = text.split("rules:", 1)[1].split("http:", 1)[0]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def loon_rules(text):
    return [l.strip() for l in text.splitlines()
            if re.match(r"^(URL-REGEX|DOMAIN|DOMAIN-SUFFIX|DOMAIN-KEYWORD),", l.strip())]


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) == 1, f"规则数变了: {len(rs)}"
    kind, rx, pol = rs[0].split(",")[0], ",".join(rs[0].split(",")[1:-1]), rs[0].split(",")[-1]
    assert kind == "URL-REGEX" and pol == "REJECT", rs[0]
    crx = re.compile(rx)
    for u in REAL:
        assert crx.search(u), f"没命中: {u}"
    for u in NEGATIVE:
        assert not crx.search(u), f"误伤: {u}"
    for b in BUSINESS:
        assert b not in rx or "popupads" in rx, "规则不应整域拦业务主机"

    assert "getPersonalizedRecommendations\\.fun" in text and "advertisementData = null" in text, "浮窗 jq 缺失"
    assert "mitm:" in text and "wap.cgbchina.com.cn" in text

    lo = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    norm = lambda s: s.replace("\\/", "/")
    assert len(lo) == 1 and norm(lo[0]) == norm(rs[0]), f"两侧不一致: {lo} vs {rs}"

    lp = PLUGIN.read_text(encoding="utf-8")
    assert "getPersonalizedRecommendations\\.fun" in lp, "Loon 侧浮窗改写缺失"
    assert "advertisementData = null" in lp
    assert "hostname = wap.cgbchina.com.cn, static.95508.com, 8.95508.com" in lp, "MitM 必须含 static.95508.com，否则 URL-REGEX 空转"
    assert "    - 'static.95508.com'" in text and "    - '8.95508.com'" in text, "Stash MitM 缺静态域或网关"
    assert "alipay.client.getUnionResource" in (ROOT / "scripts" / "cgb-mgw.js").read_text(encoding="utf-8")
    assert "cgb-mgw.js" in lp and "cgb-mgw" in text, "开屏脚本两侧未挂"

    print("cgb overrides ok (1 rule)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
