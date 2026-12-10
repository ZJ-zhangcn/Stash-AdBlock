#!/usr/bin/env python3
"""中国联通 1.0：穿山甲域名层；10010.com 业务域零误伤，双端一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "ChinaUnicom.stoverride"


def rules(text):
    body = text.split("\nrules:", 1)[1]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule, url):
    kind, target, *_ = rule.split(",")
    host = url.split("://", 1)[1].split("/", 1)[0].split(":")[0]
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    if kind == "DOMAIN":
        return host == target
    raise AssertionError(f"unsupported rule: {rule}")


def main():
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) == 2, f"规则条数应为 2，实际 {len(rs)}: {rs}"
    assert len(set(rs)) == len(rs), "有重复规则"
    assert all(r.endswith(",REJECT,no-track") for r in rs), f"策略必须全为 REJECT: {rs}"

    # 必须命中：AliDNS 实测存活的三条子域（取广 / 上报 / 素材）
    for url in (
        "https://api-access.pangolin-sdk-toutiao.com/api/ad/union/sdk/get_ads/",
        "https://log-api.pangolin-sdk-toutiao.com/api/ad/union/sdk/stats/",
        "https://sf3-fe-tos.pglstatp-toutiao.com/obj/csj-sdk-static/resources/bu_logoAd.png",
    ):
        assert any(hit(r, url) for r in rs), f"漏了实测域: {url}"
        print("  hit:", url)

    # 零误伤：业务域 + 非广告的联通域名 + 同族非穿山甲域
    for url in (
        "https://uac.10010.com/portal/Service/Mall",
        "https://m.client.10010.com/mobileService/viewClientFav",
        "https://act.10010.com/activity/x",
    ):
        assert not any(hit(r, url) for r in rs), f"误拦 {url}"

    assert "10010.com" not in "".join(rs), "业务域不得进规则"

    # 双端一致：Stash 去掉 no-track 后应与 Loon 规则逐条相同
    lpx = ROOT / "plugins" / "ChinaUnicom.lpx"
    assert lpx.exists(), "缺 plugins/ChinaUnicom.lpx"
    loon = [l.strip() for l in lpx.read_text(encoding="utf-8").splitlines()
            if l.strip().startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "URL-REGEX,", "IP-CIDR,"))]
    assert [r.replace(",no-track", "") for r in rs] == loon, f"双端不一致: {rs} vs {loon}"
    # 纯域名规则，不应出现 MitM
    assert "[MitM]" not in lpx.read_text(encoding="utf-8"), "纯域名规则不需要 MitM"

    print("unicom ok: 2 rules (穿山甲取广/上报/素材), 0 业务域, Loon parity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
