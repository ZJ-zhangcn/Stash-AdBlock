#!/usr/bin/env python3
"""携程去广告：域名规则只拦广告域、url-rewrite 只命中 tripAds、双侧逐条一致。

判据：携程旅行 8.99.0 脱壳 IPA（ctrip.com，CTRIP_WIRELESS.app）静态审计 +
fmz200/wool_scripts 上游插件（tripAds / _ma.gif）。没有真机抓包，只验证规则语义。
python3 tests/ctrip.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Ctrip.stoverride"
PLUGIN = ROOT / "plugins" / "Ctrip.lpx"

MUST_HIT = {
    "ma-adx.ctrip.com": "广告曝光像素主机",
}

# 绝不能碰：主网关 / 业务域 / 上游提到但不属于广告的域
MUST_NOT_BLOCK = (
    "m.ctrip.com", "gateway.m.ctrip.com", "www.ctrip.com", "ctrip.com",
    "m.ctripcorp.com", "trip.com", "c-ctrip.com", "adx.ctrip.com",
    "mbd.baidu.com", "m.ctripqa.com",
)


def stash_rules() -> list[str]:
    text = OVERRIDE.read_text(encoding="utf-8").split("\nhttp:", 1)[0]
    return re.findall(r"^  - '([^']+)'$", text, re.M)


def loon_rule_lines() -> list[str]:
    text = PLUGIN.read_text(encoding="utf-8")
    sec = re.search(r"^\[Rule\]\n(.*?)\n\[", text, re.M | re.S).group(1)
    return [l.strip() for l in sec.splitlines() if l.strip() and not l.startswith("#")]


def hit(rule: str, host: str) -> bool:
    parts = rule.split(",")
    if parts[0] not in ("DOMAIN", "DOMAIN-SUFFIX"):
        return False
    if len(parts) < 3 or parts[2] != "REJECT":
        return False
    if parts[0] == "DOMAIN":
        return host == parts[1]
    return host == parts[1] or host.endswith("." + parts[1])


def main() -> int:
    rs = stash_rules()
    assert len(rs) == 1, f"期望 1 条域名规则，实际 {len(rs)}: {rs}"
    for r in rs:
        parts = r.split(",")
        assert len(parts) == 4, f"规则格式不对: {r}"
        assert parts[0] == "DOMAIN", f"不应出现整域通配规则: {r}"
        assert parts[2] == "REJECT" and parts[3] == "no-track", f"规则策略不对: {r}"

    for h, why in MUST_HIT.items():
        assert any(hit(r, h) for r in rs), f"没覆盖 {why}: {h}"
    for h in MUST_NOT_BLOCK:
        assert not any(hit(r, h) for r in rs), f"误拦业务域: {h}"

    src = OVERRIDE.read_text(encoding="utf-8")
    assert "  mitm:\n    - 'm.ctrip.com'\n" in src, "MitM 只应挂 m.ctrip.com"
    assert "body-rewrite" not in src, "没有真机抓包，不应凭空写 body-rewrite"

    # url-rewrite：只拦 13916/json/tripAds，不碰同网关其它 SOA2 路径
    url_rw = re.findall(r"^    - '(\^https[^ ]+) - reject-dict'$", src, re.M)
    assert len(url_rw) == 1, f"期望 1 条 reject-dict，实际 {len(url_rw)}"
    rx = re.compile(url_rw[0])
    for ok in ("https://m.ctrip.com/restapi/soa2/13916/json/tripAds?_adType=1&_impId=2",
               "https://m.ctrip.com/restapi/soa2/13916/json/tripAds"):
        assert rx.search(ok), f"tripAds 没被 reject-dict 覆盖: {ok}"
    for biz in ("https://m.ctrip.com/restapi/soa2/13916/json/tripAdsX",
                "https://m.ctrip.com/restapi/soa2/13916/json/getTimeZoneServerIpList?__gw_os=IOS",
                "https://m.ctrip.com/restapi/soa2/28072/json/getLevelPopups",
                "https://m.ctrip.com/restapi/soa2/13916/json/",
                "https://m.ctrip.com/restapi/soa2/10348/GetAppUpdateInfo.json"):
        assert not rx.search(biz), f"reject-dict 误伤 {biz}"

    # Loon 侧：域名规则逐条一致（只差 no-track）、QUIC 降级、MitM 覆盖
    lr = loon_rule_lines()
    plain = [l for l in lr if l.startswith("DOMAIN,")]
    assert len(plain) == len(rs), f"Loon {len(plain)} 条域名规则 vs Stash {len(rs)}"
    for s, l in zip(rs, plain):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"
    assert any("PROTOCOL,QUIC" in l and "m.ctrip.com" in l for l in lr)
    assert any("DEST-PORT,443" in l for l in lr)
    assert "hostname = m.ctrip.com" in PLUGIN.read_text(encoding="utf-8")
    assert "tripAds(\\?|$) reject-dict" in PLUGIN.read_text(encoding="utf-8")

    print(f"ctrip overrides ok ({len(rs)} domain rule, 1 reject-dict)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
