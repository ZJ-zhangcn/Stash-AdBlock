#!/usr/bin/env python3
"""中国电信 2.0：域名/IP 层 + 开屏 URL 层；业务域与共享 CDN 不误伤。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "ChinaTelecom.stoverride"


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
    assert len(rs) == 11, f"规则条数应为 11，实际 {len(rs)}: {rs}"
    assert len(set(rs)) == len(rs), "有重复规则"

    # 必须命中：抓包实证的冷启动广告下发（含显式 443）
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

    # 必须命中：21CN 联盟与广告服务器
    for url in ("https://ad.21cn.com/x", "https://admarket.21cn.com/y"):
        assert hits(rs, url), f"漏了联盟域: {url}"
    for ip in ("122.229.8.47", "122.229.29.89"):
        assert any(rule_hit(r, f"http://{ip}/") for r in rs), f"漏了广告 IP: {ip}"

    # 必须命中：IPA 内的推广外链
    assert hits(rs, "http://y.buslive.cn/higame/?userID=t"), "漏了 IPA 外链"

    # 零误伤：业务域、首页模块、共享 CDN、埋点，以及同域的非广告路径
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
        "https://offlinedata.alicdn.com/x.json",
        "https://h.trace.qq.com/kv",
        "https://2fy.buslive.cn/x",
        "https://ad.189.cn/x",
    ):
        bad = hits(rs, url)
        assert not bad, f"误拦 {url} ← {bad}"

    # 同域不同路径必须分开：拦住 welcome/ad，放开 versionInfo
    base = "https://zt-app.go189.cn/zt-app/"
    assert hits(rs, base + "welcome/x") and hits(rs, base + "ad/x")
    assert not hits(rs, base + "versionInfo")

    # MITM 只覆盖真正需要解密的三台，不把 189.cn 整域解密
    mitm = re.findall(r"^\s*mitm:\s*\n((?:\s*- '[^']+'\s*\n)+)", text, re.M)
    assert mitm, "缺 http.mitm"
    hosts = re.findall(r"- '([^']+)'", mitm[0])
    assert hosts == ["capp.189.cn", "appupdates.189.cn", "zt-app.go189.cn", "cloud.189.cn"], hosts
    assert "189.cn" not in hosts, "不能把 189.cn 整域解密"
    # 所有 URL-REGEX 的主机都必须在这份 MITM 里
    for r in rs:
        if r.startswith("URL-REGEX"):
            # 规则体是正则，先把转义去掉再按 :// 取主机，避免被 ^https?:// 里的 ? 干扰
            plain = r.replace("\\", "")
            assert "://" in plain, f"URL-REGEX 里找不到主机: {r}"
            host = plain.split("://", 1)[1].split("/", 1)[0]
            # 规则里可能带 (:443)? 这类可选端口，取主机名部分即可
            m = re.match(r"[a-z0-9.-]+", host)
            assert m, f"取不到主机名: {r}"
            host = m.group(0)
            assert any(host == h or host.endswith(h) for h in hosts), f"{host} 未解密"

    # 双端一致：Stash 去掉 no-track 后应与 Loon 规则逐条相同
    lpx = ROOT / "plugins" / "ChinaTelecom.lpx"
    assert lpx.exists(), "缺 plugins/ChinaTelecom.lpx"
    loon = [l.strip() for l in lpx.read_text(encoding="utf-8").splitlines()
            if l.strip().startswith(("DOMAIN,", "URL-REGEX,", "IP-CIDR,"))]
    stash_slim = [r.replace(",no-track", "") for r in rs]
    # Loon 惯例把 / 写成 \/（见 Douyin.lpx），正则语义等价，比对前归一
    norm = [r.replace("\\/", "/") for r in loon]
    assert stash_slim == norm, f"双端不一致:\nStash={stash_slim}\nLoon ={norm}"
    # Loon 的 MitM 主机与 Stash 相同
    lm = re.search(r"^\s*hostname\s*=\s*(.+)$", lpx.read_text(encoding="utf-8"), re.M)
    assert lm, "Loon 缺 [MitM] hostname"
    assert [h.strip() for h in lm.group(1).split(",")] == hosts, "MitM 主机不一致"

    print("chinatelecom ok: 11 rules (4 URL + 6 domain/IP + 1 IPA), 4 MITM hosts, Loon parity")
    return 0


if __name__ == "__main__":
    sys.exit(main())
