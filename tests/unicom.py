#!/usr/bin/env python3
"""中国联通 1.2：13.3 解密 IPA 复核穿山甲 SDK；冷启动抓包确认首页 marketing bits 与 ad-pattern 请求。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "ChinaUnicom.stoverride"


def rules(text):
    body = text.split("\nrules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule, url):
    kind, target, *_ = rule.split(",")
    host = url.split("://", 1)[1].split("/", 1)[0].split(":")[0]
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    if kind == "DOMAIN":
        return host == target
    if kind == "URL-REGEX":
        return re.search(target, url) is not None
    raise AssertionError(f"unsupported rule: {rule}")


def main():
    text = SRC.read_text(encoding="utf-8")
    plugin_text = (ROOT / "plugins" / "ChinaUnicom.lpx").read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) == 3, f"规则条数应为 3，实际 {len(rs)}: {rs}"
    assert rs == [
        "DOMAIN-SUFFIX,pangolin-sdk-toutiao.com,REJECT,no-track",
        "DOMAIN-SUFFIX,pglstatp-toutiao.com,REJECT,no-track",
        "URL-REGEX,^https:\/\/(?:m\.)?client\.10010\.com\/mobileserviceNine(?:_pre)?\/api\/v1\/homeService\/getServiceHomeMarketingBits(?:\?|$),REJECT,no-track",
    ], f"规则应覆盖穿山甲与首页 marketing bits: {rs}"
    assert len(set(rs)) == len(rs), "有重复规则"
    assert all(r.endswith(",REJECT,no-track") for r in rs), f"策略必须全为 REJECT: {rs}"

    # IPA 静态证据：CSJ 版本与素材 CDN，域名记录通过 AliDNS 查询可解析。
    for evidence in (
        "org.cocoapods.CSJAdSDK",
        "6.7.2",
        "sf3-fe-tos.pglstatp-toutiao.com",
    ):
        assert evidence in text or evidence in plugin_text, f"缺少 IPA 证据注释: {evidence}"

    # 必须命中：SDK 的动态取广/上报子域与素材 CDN，以及首页 marketing bits。
    for url in (
        "https://api-access.pangolin-sdk-toutiao.com/api/ad/union/sdk/get_ads/",
        "https://log-api.pangolin-sdk-toutiao.com/api/ad/union/sdk/stats/",
        "https://sf3-fe-tos.pglstatp-toutiao.com/obj/csj-sdk-static/resources/bu_logoAd.png",
        "https://sf3-fe-tos.pglstatp-toutiao.com/obj/ad-pattern/renderer/package.json",
        "https://m.client.10010.com/mobileserviceNine_pre/api/v1/homeService/getServiceHomeMarketingBits",
        "https://m.client.10010.com/mobileserviceNine/api/v1/homeService/getServiceHomeMarketingBits?city=1",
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

    # 仅拦明确的营销路径；其余 HTTPS 业务仍只做直连检查。
    lpx = ROOT / "plugins" / "ChinaUnicom.lpx"
    assert lpx.exists(), "缺 plugins/ChinaUnicom.lpx"
    stash_http = SRC.read_text(encoding="utf-8")
    lpx_http = lpx.read_text(encoding="utf-8")
    assert "m.client.10010.com" in stash_http and "client.10010.com" in stash_http
    assert "m.client.10010.com" in lpx_http and "client.10010.com" in lpx_http
    loon = [l.strip() for l in lpx_http.splitlines()
            if l.strip().startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "URL-REGEX,", "IP-CIDR,"))]
    assert [r.replace(",no-track", "") for r in rs] == loon, f"双端不一致: {rs} vs {loon}"
    # 需要 MitM 的路径规则必须声明两个可能的 host。
    assert "\nhttp:\n  mitm:" in stash_http, "Stash 缺少 mitm 段"
    assert "[MitM]" in lpx_http, "Loon 缺少 MitM 段"
    # 2026-12-20 抓包：开屏出口 accountListData.htm 的 adv.startup_adv.advCntList，response-jq 置空。
    m = re.search(r"^\s*-\s*'(\^https[^ ]+) response-jq (.+)'\s*$", stash_http, re.M)
    assert m, "缺 accountListData 的 response-jq"
    prog = m.group(2)
    assert "accountListData" in m.group(1) and "advCntList" in prog
    import json, subprocess
    r = subprocess.run(["jq", "-c", prog], input=json.dumps({"adv": {"startup_adv": {"advCntList": [{"a": 1}], "buttonList": [{"b": 2}]}}}),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["adv"]["startup_adv"]["advCntList"] == [] and out["adv"]["startup_adv"]["buttonList"] == [], out
    # 无 adv 的响应原样透传
    r2 = subprocess.run(["jq", "-c", prog], input=json.dumps({"imgIndex": "3", "respCode": "0000"}), capture_output=True, text=True)
    assert r2.returncode == 0 and json.loads(r2.stdout) == {"imgIndex": "3", "respCode": "0000"}, r2.stdout
    # Loon 侧同一条 jq
    assert "response.json.jq(`" + prog + "`)" in lpx_http, "Loon Rewrite 与 Stash jq 不一致"
    assert "accountListData" in lpx_http
    # 首页弹窗（抢券弹窗）mock
    assert "homePopUpActivityNew" in stash_http and "homePopUpActivityNew" in lpx_http
    assert "非首页不展示弹窗" in stash_http and "非首页不展示弹窗" in lpx_http

    # 2026-12-26 抓包 605：其余营销位（浮窗横幅、顶部广告、活动 tab、我的页文案/推荐、搜索推荐、充值弹窗）。
    for host_path in ("FlowWindowAndBanner", "topBanner", "topTab/activityShow", "topTerminalShow",
                      "copywritingAdvertisement", "myRecommend", "precisionKeyAndActivity",
                      "searchRecommend/query", "intelligentRecommend/", "queryPopInfo"):
        assert host_path in stash_http.replace("\\/", "/") and host_path in lpx_http.replace("\\/", "/"), host_path
    assert "myRecommendShowFlag = false" in stash_http and "myRecommendShowFlag = false" in lpx_http
    for h in ("m.10010.com", "card.10010.com", "activity.10010.com"):
        assert h in stash_http and h in lpx_http, h
    print("unicom ok: 3 rules (CSJ + 首页 marketing bits) + 开屏 accountListData jq, 其余 10010.com 业务路径保留, Stash/Loon parity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
