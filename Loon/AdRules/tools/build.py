#!/usr/bin/env python3
"""从上游两份大盘规则生成 Loon 可用的规则文件与插件。

上游（均为公开维护、非本仓库原创）：
  anti-AD            https://github.com/privacy-protection-tools/anti-AD
                     surge2.txt（点前缀 DOMAIN-SET 格式）
  blackmatrix7       https://github.com/blackmatrix7/ios_rule_script
                     rule/Loon/Advertising/Advertising_Domain.list（同样点前缀）

产物分两档，取自两源的交集/并集，而不是我手工挑：
  rules/core.list      两源都收录的域名（精度优先，误拦风险低）
  rules/full.list      两源并集（覆盖面优先）
  rules/keyword.list   两源中的 DOMAIN-KEYWORD（可选，误伤面大，默认不装）
  plugins/AdBlock-Core.lpx  广告 SDK 网络域名，插件内联版，无需 MitM

用法：python3 tools/build.py [--cache DIR]
"""
import argparse
import collections
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {
    "antiad": "https://anti-ad.net/surge2.txt",
    "bm7": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/Advertising/Advertising_Domain.list",
    "bm7rule": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/Advertising/Advertising.list",
    "bm7ver": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/Advertising/README.md",
    "antiadver": "https://anti-ad.net/surge2.txt",
}

# 只放行「必需的业务主机」，不放大根域。
#
# 教训：早先这里写的是 `qq.com`、`baidu.com` 这类整根，结果 `gdt.qq.com`（腾讯广点通）
# 因为父域被放行而漏掉，广告照样出。现在按精确主机（含其子域）列，大根域一概不进。
ALLOW = {
    # 自己的服务
    "942645.xyz", "zhangjiner.com",
    # 微信 / QQ 必需业务
    "weixin.qq.com", "mp.weixin.qq.com", "open.weixin.qq.com", "wx.qq.com",
    "res.wx.qq.com", "long.weixin.qq.com", "szminorshort.weixin.qq.com",
    "im.qq.com", "qqmail.com", "mail.qq.com", "smtp.qq.com",
    # 支付 / 电商必需业务
    "openapi.alipay.com", "render.alipay.com", "gw.alipayobjects.com",
    "h5.m.taobao.com", "gw.api.taobao.com", "g.alicdn.com", "img.alicdn.com",
    "api.m.jd.com", "img14.360buyimg.com",
    "pay.pinduoduo.com", "mobile.yangkeduo.com",
    "apimobile.meituan.com", "p0.meituan.net",
    # 内容平台必需业务
    "api.bilibili.com", "i0.hdslb.com", "upos-sz-mirrorcos.bilivideo.com",
    "aweme.snssdk.com", "api5-normal-c-lf.amemv.com",
    "www.baidu.com", "map.baidu.com",
    "www.zhihu.com", "api.zhihu.com",
    "www.xiaohongshu.com", "edith.xiaohongshu.com",
    # 系统 / 开发
    "apple.com", "icloud.com", "mzstatic.com", "gstatic.com", "googleapis.com",
    "github.com", "githubusercontent.com", "jsdelivr.net", "npmjs.com", "pypi.org",
    "microsoft.com", "windowsupdate.com", "msftconnecttest.com",
}

# 广告 SDK 自报名片段：用于从并集里筛出插件内联的轻量档（不是手工挑域名）。
SDK_MARKERS = (
    "pangolin", "pglstatp", "csj", "gromore", "bytedance", "byteimg",
    "gdt.qq.com", "gdtimg", "gtimg", "toponad", "anythink",
    "applovin", "unityads", "unity3d", "mintegral", "vungle", "ironsource",
    "chartboost", "admob", "adcolony", "inmobi", "adnxs", "appnexus",
    "mopub", "startapp", "supersonic", "fyber", "adview", "kuaishou",
    "umeng", "umengcloud", "umtrack", "talkingdata", "growingio",
    "adjust.com", "appsflyer", "kochava", "branch.io", "tenjin",
)

# 轻量档判定：域名里的**标签**或**根域**恰好是广告语义词，而不是任意位置出现 "ad"。
# 用标签精确匹配（split('.')）而不是子串，否则 "read.com"、"broadband.com" 全中。
AD_LABELS = {
    "ad", "ads", "adv", "advert", "adverts", "adserver", "adservice", "adzone",
    "adx", "adnxs", "adsrv", "adsystem", "adtech", "adtechus", "adcolony",
    "banner", "banners", "popup", "popunder", "promo", "promos", "sponsor",
    "track", "tracker", "tracking", "tracker2", "log", "logs", "logapi",
    "stat", "stats", "statistics", "analytics", "beacon", "pixel", "metrics",
    "metric", "click", "clicks", "clicktrack", "impression", "impressions",
    "dsp", "ssp", "rtb", "adx2", "monet", "monetization", "mediba",
    "doubleclick", "googlesyndication", "googleadservices", "adservice",
    "umeng", "umengcloud", "cnzz", "talkingdata", "growingio", "appsflyer",
}
# 这些根域的任意子域都是广告/统计，整棵收进轻量档。
AD_ROOTS = {
    "doubleclick.net", "googleadservices.com", "googlesyndication.com",
    "google-analytics.com", "googletagmanager.com", "googletagservices.com",
    "app-measurement.com", "firebaseinstallations.googleapis.com",
    "pangolin-sdk-toutiao.com", "pglstatp-toutiao.com", "csjplatform.com",
    "gdt.qq.com", "gdtimg.com", "pgdt.gtimg.cn", "adsmind.gdtimg.com",
    "umeng.com", "umengcloud.com", "umtrack.com", "cnzz.com",
    "talkingdata.com", "talkingdata.net", "growingio.com",
    "adjust.com", "appsflyer.com", "kochava.com", "branch.io", "tenjin.io",
    "adnxs.com", "appnexus.com", "rubiconproject.com", "pubmatic.com",
    "openx.net", "criteo.com", "criteo.net", "taboola.com", "outbrain.com",
    "scorecardresearch.com", "quantserve.com", "moatads.com", "admaster.com.cn",
    "miaozhen.com", "allyes.com", "tanx.com", "alimama.com", "mmstat.com",
    "irs01.com", "irs01.net", "adview.cn", "adview.com",
    # 主流广告 SDK 自己的根域（子域全是取广/上报，整棵可拦）
    "applovin.com", "applvn.com", "mintegral.com", "toponad.com", "anythinktech.com",
    "vungle.com", "chartboost.com", "ironsrc.com", "unityads.unity3d.com",
    "adcolony.com", "inmobi.com", "mopub.com", "startappservice.com",
    "supersonicads.com", "fyber.com", "adfit.afp.qq.com", "bugly.qq.com",
    "csjplatform.com", "bytedance.com.ad", "pangle.io", "gromore.com",
    # 大厂自有统计/广告位（父域是业务域不能整棵拦，这里只精确收广告主机）
    "cpro.baidu.com", "pos.baidu.com", "hm.baidu.com", "eclick.baidu.com",
    "mobads.baidu.com", "union.baidu.com", "afd.l.google.com",
    "pagead2.googlesyndication.com", "securepubads.g.doubleclick.net",
    "amazon-adsystem.com", "assoc-amazon.com", "ads.tiktok.com",
    "analytics.tiktok.com", "business-api.tiktok.com", "log.tiktokv.com",
    "an.facebook.com", "analytics.facebook.com", "connect.facebook.net",
}


def fetch(url: str, cache: Path) -> str:
    cache.mkdir(parents=True, exist_ok=True)
    p = cache / re.sub(r"[^\w.-]", "_", url)[-120:]
    if p.exists() and p.stat().st_size > 1024:
        return p.read_text(encoding="utf-8", errors="replace")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 build.py"})
    with urllib.request.urlopen(req, timeout=120) as r:
        text = r.read().decode("utf-8", errors="replace")
    p.write_text(text, encoding="utf-8")
    return text


def dot_domains(text: str) -> set:
    """解析点前缀 DOMAIN-SET 格式，返回纯域名集合。

    上游混了裸 IPv4（如 `.103.21.91.144`），那不是域名，DOMAIN-SUFFIX 拦 IP 无效
    且会让规则文件校验不通过，这里直接丢掉。
    """
    out = set()
    for line in text.splitlines():
        s = line.strip().lower()
        if not s or s.startswith(("#", "!", "//")):
            continue
        if s.startswith("."):
            s = s[1:]
        s = s.rstrip(".")
        if not re.fullmatch(r"[a-z0-9._-]+", s) or "." not in s:
            continue
        if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", s):
            continue
        # 脏数据过滤：TLD 必须是字母或 punycode（`mg.5pk`、`pgl.example0101` 是上游垃圾）
        if not re.fullmatch(r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+([a-z]{2,}|xn--[a-z0-9-]+)", s):
            continue
        out.add(s)
    return out


def keywords(text: str) -> list:
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("DOMAIN-KEYWORD,"):
            k = s.split(",", 1)[1].strip()
            if k and k not in out:
                out.append(k)
    return out


def allowed(domain: str) -> bool:
    for a in ALLOW:
        if domain == a or domain.endswith("." + a):
            return True
    return False


def version_of(texts: dict) -> dict:
    """从上游文件头抓版本号，写进生成文件头部。"""
    v = {}
    for k in ("antiad", "bm7"):
        m = re.search(r"#\s*(?:UPDATED|VER)[:=]\s*(\S+)", texts[k])
        if m:
            v[k] = m.group(1)
    return v


def write_rules(path: Path, domains, header: list) -> int:
    """规则集文件**不带策略**。

    Loon 生态的惯例（blackmatrix7 / CrazyRule 都是这样）是文件只写 `DOMAIN-SUFFIX,域名`，
    策略由订阅行末尾的 `policy = REJECT` 决定。带了策略字段的文件在别家客户端或
    旧版 Loon 上会被当成非法行整条跳过。
    """
    lines = [f"# {h}" for h in header]
    for d in sorted(domains):
        lines.append(f"DOMAIN-SUFFIX,{d}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(domains)


def light(domains) -> set:
    """轻量档：标签级精确命中广告语义词，或落在明确广告根域下。

    只做 suffix 匹配，且判定单位是完整标签——这样 `ad.example.com` 进、
    `read.example.com` 不进。
    """
    out = set()
    for d in domains:
        labels = d.split(".")
        if any(lb in AD_LABELS for lb in labels):
            out.add(d)
            continue
        for root in AD_ROOTS:
            if d == root or d.endswith("." + root):
                out.add(d)
                break
    return out


def build_plugin(path: Path, domains, version: str) -> int:
    """插件内联核心档，自包含、不依赖远端文件，装完即生效。

    走插件而不是 [Remote Rule] 的原因：插件停用/换方案只动一个开关，
    规则订阅则需要改主配置。代价是插件文件约 3 MB，Loon 解析百万级规则无压力。
    """
    picked = sorted(domains)
    head = [
        "#!name=通用去广告（轻量档）",
        "#!desc=Domain-level 去广告：拦 {n} 个广告联盟/统计/广告 SDK 域名，含字节、腾讯、Meta、Google、AppLovin、Mintegral 等主流广告 SDK 根域。纯域名规则，不需要证书；页内广告与自有域名的广告拦不掉。".format(n=len(picked)),
        "#!author=ZJ-zhangcn",
        "#!homepage=https://github.com/ZJ-zhangcn/Stash-AdBlock/tree/main/Loon/AdRules",
        "#!icon=https://zj-zhangcn.github.io/Stash-AdBlock/icons/PDD.jpg",
        "#!date=2026-12-10",
        "#!version=1.0.0",
        "#!tag=去广告",
        "",
        f"# 来源：anti-AD + blackmatrix7/ios_rule_script，两源交集（tools/build.py 生成，勿手改）。",
        f"# 上游版本：{version}",
        f"# 规则数：{len(picked)}",
        "# 已知上限：同一域名既服务内容又服务广告时拦不掉；开屏素材缓存会延迟生效，先清缓存再测。",
        "# 误拦放行：本地规则优先级高于插件，在本地规则最前面加 DOMAIN-SUFFIX,<域名>,DIRECT。",
        "",
        "[Rule]",
    ]
    body = [f"DOMAIN-SUFFIX,{d},REJECT" for d in picked]
    path.write_text("\n".join(head + body) + "\n", encoding="utf-8")
    return len(picked)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.expanduser("~/.hermes/cache/scratch/adb"))
    args = ap.parse_args()
    cache = Path(args.cache)

    texts = {k: fetch(u, cache) for k, u in SOURCES.items()}
    anti = dot_domains(texts["antiad"])
    bm = dot_domains(texts["bm7"])
    if len(anti) < 10000 or len(bm) < 10000:
        print(f"FAIL 上游解析异常 anti={len(anti)} bm={len(bm)}")
        return 1

    core = {d for d in (anti & bm) if not allowed(d)}
    full = {d for d in (anti | bm) if not allowed(d)}
    kws = [k for k in keywords(texts["bm7rule"]) if len(k) >= 5]

    ver = version_of(texts)
    verstr = " / ".join(f"{k}={v}" for k, v in ver.items()) or "unknown"

    r = ROOT / "rules"
    r.mkdir(exist_ok=True)
    n_core = write_rules(r / "core.list", core, [
        "Loon 去广告 · 核心档（两源交集，精度优先）",
        "生成：tools/build.py，勿手改。来源 anti-AD + blackmatrix7/ios_rule_script。",
        f"上游版本：{verstr}",
        f"规则数：{len(core)}",
    ])
    n_full = write_rules(r / "full.list", full, [
        "Loon 去广告 · 完整档（两源并集，覆盖优先）",
        "生成：tools/build.py，勿手改。来源 anti-AD + blackmatrix7/ios_rule_script。",
        f"上游版本：{verstr}",
        f"规则数：{len(full)}",
    ])
    (r / "keyword.list").write_text(
        "\n".join([
            "# Loon 去广告 · 关键词档（可选）",
            "# DOMAIN-KEYWORD 会匹配域名任意位置，误伤面明显大于 suffix 规则，默认不要装。",
            "# 只在核心档仍漏广告、且能接受个别 App 异常时启用。",
            "# 本文件不带策略，订阅时在行末加 policy = REJECT。",
            f"# 规则数：{len(kws)}",
            "",
        ] + [f"DOMAIN-KEYWORD,{k}" for k in kws]) + "\n",
        encoding="utf-8",
    )

    pdir = ROOT / "plugins"
    pdir.mkdir(exist_ok=True)
    lite = light(full)
    n_plug = build_plugin(pdir / "AdBlock-Core.lpx", lite, verstr)
    print(f"light={len(lite)}")

    print(f"core={n_core} full={n_full} keyword={len(kws)} plugin={n_plug}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
