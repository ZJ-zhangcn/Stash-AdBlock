#!/usr/bin/env python3
"""中国联通 1.1：13.3 解密 IPA 复核穿山甲 SDK；域名层、10010.com 业务域零误伤。"""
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
    plugin_text = (ROOT / "plugins" / "ChinaUnicom.lpx").read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) == 2, f"规则条数应为 2，实际 {len(rs)}: {rs}"
    assert rs == [
        "DOMAIN-SUFFIX,pangolin-sdk-toutiao.com,REJECT,no-track",
        "DOMAIN-SUFFIX,pglstatp-toutiao.com,REJECT,no-track",
    ], f"规则应只覆盖穿山甲取广与素材域: {rs}"
    assert len(set(rs)) == len(rs), "有重复规则"
    assert all(r.endswith(",REJECT,no-track") for r in rs), f"策略必须全为 REJECT: {rs}"

    # IPA 静态证据：CSJ 版本与素材 CDN，域名记录通过 AliDNS 查询可解析。
    for evidence in (
        "org.cocoapods.CSJAdSDK",
        "6.7.2",
        "sf3-fe-tos.pglstatp-toutiao.com",
    ):
        assert evidence in text or evidence in plugin_text, f"缺少 IPA 证据注释: {evidence}"

    # 必须命中：SDK 的动态取广/上报子域与素材 CDN
    for url in (
        "https://api-access.pangolin-sdk-toutiao.com/api/ad/union/sdk/get_ads/",
        "https://log-api.pangolin-sdk-toutiao.com/api/ad/union/sdk/stats/",
        "https://sf3-fe-tos.pglstatp-toutiao.com/obj/csj-sdk-static/resources/bu_logoAd.png",
    ):
        assert any(hit(r, url) for r in rs), f"规则未覆盖动态 SDK 子域或素材 URL: {url}"
        print("  covered:", url)

    # 裸父域的 DNS 返回空 Answer，避免父域规则的误报回归。
    for url in (
        "https://pangolin-sdk-toutiao.com/",
        "https://pglstatp-toutiao.com/",
    ):
        assert any(hit(r, url) for r in rs), f"规则需按 suffix 覆盖将来出现的子域: {url}"

    # 零误伤：业务域与非穿山甲广告域名
    for url in (
        "https://uac.10010.com/portal/Service/Mall",
        "https://m.client.10010.com/mobileService/viewClientFav",
        "https://act.10010.com/activity/x",
        "https://m1.ad.10010.com/small_video/uploadImg/icon.png",
        "https://smartad.10010.com/msupport/count/businessLogPoint",
        "https://img.client.10010.com/adnew/play_center/",
        "https://mon.snssdk.com/monitor",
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

    print("unicom ok: 2 rules (CSJ取广/上报父域 + 素材CDN), 10010.com business domains untouched, Stash/Loon parity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
