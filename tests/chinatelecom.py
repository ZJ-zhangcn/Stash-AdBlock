#!/usr/bin/env python3
"""中国电信 3.0：14.0.0 脱壳 IPA 的 40 个广告位接口 + 旧开屏/联盟层；业务接口不误伤。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "ChinaTelecom.stoverride"

# 14.0.0 主二进制 string 表里的广告接口路径（与 stoverride 注释 A 节一致）
AD_ENDPOINTS = [
    "query/queryAdvertisingSpace", "query/queryCustomerAdvertising", "query/queryAdRotation",
    "query/queryMyChannelAdvSpace", "query/queryRechargeMarketing", "query/queryRechargePageAD",
    "query/queryRechargePageADSpace", "query/queryRechargePageTabADSpace", "query/querySettingPageAdList",
    "query/queryTabCardAdList", "query/queryUpgrade5GAd", "query/queryHomepageMarketingFloor",
    "query/queryIndexNearTabADSpa", "query/queryLocalTabAdSpace", "query/queryBusHallAdvSpace",
    "query/queryIntegralAd", "query/queryAIMarketingService", "query/assistAdvSpace",
    "query/bottomTieADSpace", "query/compoundADSpace", "query/compoundADSpaceNew",
    "query/directSeedingAdGuide", "query/qryBroadbandADSpace", "query/qryNearConfigAdvertising",
    "query/qryTraAdvertisingSpace", "query/rechargeCenterCommonADFloor", "query/usageAnalysisCommonADFloor",
    "query/yzfMallAdArea", "query/advertising/compositeAd", "query/advertising/mallPackageAd",
    "query/advertising/serviceChannelAd", "query/getPopUpWindows", "query/recommendDirectSeedingList",
    "query/loginSuspendWindow", "query/suspendWindowForQuery", "query/suspendWindowForWap",
    "query/suspendWindowV2", "query/suspend/suspendWindow", "query/queryRollImage", "query/queryGuessYouLike",
]

MITM_HOSTS = [
    "capp.189.cn", "appupdates.189.cn", "zt-app.go189.cn", "cloud.189.cn",
    "appg.189.cn", "appgoadsz.189.cn", "appgosz.189.cn", "greyappad.189.cn", "appkefusz.189.cn",
]


def rules(text):
    body = text.split("\nrules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def rule_hit(rule, url):
    """按一条规则判断它会不会拦到 url（域名/IP 比 host，URL-REGEX 比整条 URL）。"""
    kind, target, policy, *_ = rule.split(",")
    if kind == "URL-REGEX":
        return re.search(target, url) is not None
    host = url.split("://", 1)[1].split("/", 1)[0].split(":")[0]
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    if kind == "IP-CIDR":
        import ipaddress
        try:
            return ipaddress.ip_address(host) in ipaddress.ip_network(target)
        except ValueError:
            return False
    raise AssertionError(f"unsupported rule: {rule}")


def hits(rs, url):
    return [r for r in rs if rule_hit(r, url)]


def main():
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) == 14, f"规则条数应为 14，实际 {len(rs)}: {rs}"
    assert len(set(rs)) == len(rs), "有重复规则"

    # 必须命中：2.x 抓包实证的冷启动入口（含显式 443）
    for url in (
        "https://capp.189.cn:443/mobile/pa/queryMiniList",
        "https://capp.189.cn/mobile/pa/queryMiniList",
        "https://appupdates.189.cn/actives/multiactiveiosclient.json",
    ):
        assert hits(rs, url), f"漏了抓包实证端点: {url}"
        print("  hit:", url)

    # 必须命中：开屏/广告位网关（URL 层）
    for url in (
        "https://zt-app.go189.cn/zt-app/welcome/index.json?shopid=20004",
        "https://zt-app.go189.cn/zt-app/ad/list?ticket=x",
        "https://cloud.189.cn/include/splash/splash.json",
    ):
        assert hits(rs, url), f"漏了开屏端点: {url}"
        print("  hit:", url)

    # 必须命中：14.0.0 的 40 个广告接口（三种网关/带前缀/带查询串都要覆盖）
    for p in AD_ENDPOINTS:
        for url in (
            f"https://appgoadsz.189.cn/{p}",
            f"https://appgosz.189.cn/{p}?t=1",
            f"https://appg.189.cn:9443/pa/{p}",
            f"https://appkefusz.189.cn/pav2/{p}?x=1",
        ):
            assert hits(rs, url), f"漏了广告接口: {url}"

    # 必须命中：21CN 联盟与广告服务器
    for url in ("https://ad.21cn.com/x", "https://admarket.21cn.com/y"):
        assert hits(rs, url), f"漏了联盟域: {url}"
    for ip in ("122.229.8.47", "122.229.29.89"):
        assert any(rule_hit(r, f"http://{ip}/") for r in rs), f"漏了广告 IP: {ip}"

    # 必须命中：IPA 内的推广外链
    assert hits(rs, "http://y.buslive.cn/higame/?userID=t"), "漏了 IPA 外链"

    # 零误伤：业务域、同网关业务接口、首页模块、共享 CDN、埋点，以及名字相近的非广告路径
    for url in (
        "https://www.189.cn/",
        "https://shouji.189.cn/qq_conn/100778628",
        "https://cservice.client.189.cn:9092/tariffDesc/tariff_index.html",
        "https://go.a.189.cn:9011/personal/personaldz.html",
        "https://esimapple.crm.189.cn/x",
        "https://cloud.189.cn/web/login",
        "https://api.cloud.189.cn/guns/getUserInfo?shopid=20004",
        "https://zt-app.go189.cn/zt-app/versionInfo?appid=CtClient",
        "https://www.189.cn/include/splash/notes",
        "https://appupdates.189.cn/actives/areacodes.json",
        "https://appupdates.189.cn/actives/CDNNoticeConfig.json",
        "https://appupdates.189.cn/actives/clientmonitor.json",
        "https://capp.189.cn/mobile/pa/otherApi",
        "https://capp.189.cn:443/mobile/user/info",
        # appgoadsz/appgosz 同网关上真实存在的非广告接口（405 探到的）
        "https://appgoadsz.189.cn/query/queryRechargePageV2",
        "https://appgoadsz.189.cn/query/queryMyOrder",
        "https://appgoadsz.189.cn/query/getFeedList",
        "https://appgosz.189.cn/query/queryHomepageAICard",
        "https://appgosz.189.cn/query/queryHotNav",
        "https://appgosz.189.cn/query/queryOffersAndBroadband",
        "https://appgoadsz.189.cn/query/userActivity/queryActivityInfo",
        "https://appgoadsz.189.cn/query/queryDesktopWidgetList",
        "https://appgoadsz.189.cn/query/getCareGuideDialog",
        "https://appgoadsz.189.cn/query/queryNotificationGuideDialog",
        "https://appgoadsz.189.cn/query/queryScreenshotSharingConfig",
        "https://appgosz.189.cn/query/queryRechargePageADX",  # (\?|$) 锚定，不能前缀误伤
        "https://offlinedata.alicdn.com/x.json",
        "https://h.trace.qq.com/kv",
        "https://2fy.buslive.cn/x",
        "https://ad.189.cn/x",
    ):
        bad = hits(rs, url)
        assert not bad, f"误拦 {url} ← {bad}"

    # host 限定在 189.cn 子域内，别的站点同路径不拦
    assert not hits(rs, "https://example.com/query/queryAdvertisingSpace")

    # 同域不同路径必须分开：拦住 welcome/ad，放开 versionInfo
    base = "https://zt-app.go189.cn/zt-app/"
    assert hits(rs, base + "welcome/x") and hits(rs, base + "ad/x")
    assert not hits(rs, base + "versionInfo")

    # MITM：新增广告网关 + 原有四台；不把 189.cn 整域解密
    mitm = re.findall(r"^\s*mitm:\s*\n((?:\s*- '[^']+'\s*\n)+)", text, re.M)
    assert mitm, "缺 http.mitm"
    hosts = re.findall(r"- '([^']+)'", mitm[0])
    assert hosts == MITM_HOSTS, hosts
    assert "189.cn" not in hosts, "不能把 189.cn 整域解密"
    # 老的四条字面主机 URL-REGEX 必须在 MITM；新的三条用子域正则，由 host 限定保证范围
    for r in rs:
        if not r.startswith("URL-REGEX") or "([a-z0-9-]+\\.)*189\\.cn" in r:
            continue
        plain = r.replace("\\", "")
        assert "://" in plain, f"URL-REGEX 里找不到主机: {r}"
        host = plain.split("://", 1)[1].split("/", 1)[0]
        m = re.match(r"[a-z0-9.-]+", host)
        assert m, f"取不到主机名: {r}"
        host = m.group(0)
        assert any(host == h or host.endswith(h) for h in hosts), f"{host} 未解密"

    # 双端一致：Stash 去掉 no-track 后应与 Loon 规则逐条相同
    lpx = ROOT / "plugins" / "ChinaTelecom.lpx"
    assert lpx.exists(), "缺 plugins/ChinaTelecom.lpx"
    lpx_text = lpx.read_text(encoding="utf-8")
    loon = [l.strip() for l in lpx_text.splitlines()
            if l.strip().startswith(("DOMAIN,", "URL-REGEX,", "IP-CIDR,"))]
    stash_slim = [r.replace(",no-track", "") for r in rs]
    # Loon 惯例把 / 写成 \/（见 Douyin.lpx），正则语义等价，比对前归一
    norm = [r.replace("\\/", "/") for r in loon]
    assert stash_slim == norm, f"双端不一致:\nStash={stash_slim}\nLoon ={norm}"
    # Loon 的 MitM 主机与 Stash 相同
    lm = re.search(r"^\s*hostname\s*=\s*(.+)$", lpx_text, re.M)
    assert lm, "Loon 缺 [MitM] hostname"
    assert [h.strip() for h in lm.group(1).split(",")] == hosts, "MitM 主机不一致"
    assert "#!version=3.0.0" in lpx_text and "version: '3.0.0'" in text

    print("chinatelecom ok: 14 rules (7 URL + 6 domain/IP + 1 IPA), 40 ad endpoints, 9 MITM hosts, Loon parity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
