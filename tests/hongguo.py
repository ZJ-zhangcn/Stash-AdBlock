#!/usr/bin/env python3
"""红果短剧去广告：广告域全覆盖、正文域零误伤、双侧语义一致。

判据来自 App 自带 tnc.json（TTNet 调度配置）+ AliDNS 实测，
外加标注清楚的上游交叉（abclq 真机抓包案例 / hongguo-lite / HongGuo.module）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "Hongguo.stoverride"
PLUGIN = ROOT / "plugins" / "Hongguo.lpx"

# tnc.json 里 ad_default 声明的全部变体
AD_HOSTS = ("ad.zijieapi.com", "ads.zijieapi.com",
            "ads3-normal.zijieapi.com", "ads3-normal-hl.zijieapi.com",
            "ads3-normal-lq.zijieapi.com", "ads3-normal-lf.zijieapi.com",
            "ads5-normal.zijieapi.com", "ads5-normal-hl.zijieapi.com",
            "ads5-normal-lq.zijieapi.com", "ads5-normal-lf.zijieapi.com")
# 7.4.9 脱壳二进制明文里直接命中的广告域（A 层）
LOCAL_AD = ("p3-mgsdk-sign.byteimg.com", "mgsdk-sign.dailygn.com",
            "lf3-mgsdk-sign.dailygn.com", "lf6-mgsdk-sign.dailygn.com",
            "lf9-mgsdk-sign.dailygn.com", "lianmengapi.snssdk.com",
            "praisewindow.ugsdk.cn",
            "api-access.pangolin-sdk-toutiao.com",
            "api-access.pangolin-sdk-toutiao-b.com", "zlink.ugsdk.cn")
# 只有上游真机抓包支撑、7.4.9 里零命中的广告域（C 层，保留但不算实测）
UPSTREAM_AD = ("v3-reading-ad.qznovelvod.com", "p3-ad-sign.byteimg.com", "p6-ad-sign.byteimg.com",
               "p9-ad-sign.byteimg.com", "p1-luckycatopen.byteimg.com",
               "seeds-open.comfylink.com", "sd-gl.xinqiucc.com",
               "sf3-fe-tos.pglstatp-toutiao.com")

# 拦了就不能看剧 / 会坏功能的域
BIZ_HOSTS = ("p1-reading.byteimg.com", "p3-reading-sign.fqnovelpic.com",
             "p26-tt.byteimg.com", "p3-novel.byteimg.com",
             "api5-normal.fqnovel.com", "reading.snssdk.com",
             "v0-video-cn-private.qznovelvod.com",
             "pull-flv-1.douyincdn.com", "log5-applog.fqnovel.com",
             "mon11-misc.fqnovel.com",
             # 7.4.9 实证是 PCDN/P2P 正片加速，不能再拦
             "v0-video-cn-private.qznovelvod.com", "v11-reading-video.qznovelvod.com",
             "vc-brain.ndcpp.com", "vcl-hole.ndcpp.com",
             "vc-gate.ndcpp.com", "lf3-vccdn.ndcpp.com",
             # 小游戏 SDK 包本体与配置，只拦 -mgsdk-sign
             "mgsdk.dailygn.com", "lf3-cgp.dailygn.com",
             "lf6-mg-developer.dailygn.com")


def rules_of(text: str) -> list[str]:
    body = text.split("\nrules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule: str, host: str) -> bool:
    parts = rule.split(",")
    kind, pattern = parts[0], parts[1]
    if kind == "DOMAIN":
        return host == pattern
    if kind == "DOMAIN-SUFFIX":
        return host == pattern or host.endswith("." + pattern)
    if kind == "DOMAIN-KEYWORD":
        return pattern in host
    if kind == "URL-REGEX":
        # 宿主域判定：规则是整条 URL 正则，这里只回答「会不会命中该主机的某个路径」
        return re.search(pattern.replace("\\\\", "\\"), "https://" + host + "/api/ad/preload_ad/v3/") is not None
    if kind == "DOMAIN-REGEX":
        # 仓库里 DOMAIN-REGEX 一律写双反斜杠（与 DragonRead 一致，check.py 认这个），
        # 匹配前归一成单反斜杠。
        return re.fullmatch(pattern.replace("\\\\", "\\"), host) is not None
    raise AssertionError(f"未处理的规则类型 {kind}")


def main() -> int:
    rs = rules_of(STASH.read_text(encoding="utf-8"))
    assert len(rs) == 14, f"期望 13 条域名规则，实际 {len(rs)}: {rs}"

    for h in AD_HOSTS + LOCAL_AD + UPSTREAM_AD:
        assert any(hit(r, h) for r in rs), f"漏了广告域: {h}"
    for h in BIZ_HOSTS:
        assert not any(hit(r, h) for r in rs), f"误伤正文/接口域: {h}"

    # 广告网关正则要能吃掉换后缀 / 换分片，但不能吃掉内容域
    gw = [r for r in rs if r.startswith("DOMAIN-REGEX") and "zijieapi" in r][0]
    for h in ("ads3-normal-lf2.zijieapi.com", "ads7-normal.zijieapi.com", "ads.zijieapi.com"):
        assert hit(gw, h), f"变体没覆盖: {h}"
    for h in ("api3-normal.zijieapi.com", "mon.zijieapi.com", "gecko5.zijieapi.com"):
        assert not hit(gw, h), f"网关正则过宽，吃掉正常域: {h}"

    # 广告签名只能锚 -ad-sign / -mgsdk-sign，不能碰正片签名
    for kind in ("ad-sign", "mgsdk-sign"):
        r = [x for x in rs if kind in x and x.startswith("DOMAIN-REGEX")][0]
        assert hit(r, f"p7-{kind}.byteimg.com"), f"{kind} 新分片没覆盖"
        assert not hit(r, "p3-reading-sign.byteimg.com"), f"{kind} 误伤正片签名"
        assert not hit(r, "p3-novel-sign.byteimg.com"), f"{kind} 误伤正片签名"

    # Loon 侧逐条等价：网关 10 条 + KEYWORD 4 条 + 穿山甲 4 条 + 竞价 2 条
    # + 联盟/弹窗 2 条 + preload URL 1 条 + 落地页 1 条
    lp = [l.strip() for l in PLUGIN.read_text(encoding="utf-8").split("[MitM]")[0].splitlines()
          if l.strip() and not l.strip().startswith("#") and not l.strip().startswith("[")
          and not l.startswith("#!")]
    assert all("," not in r.split(",", 2)[-1] for r in lp), "Loon 规则行内不能有逗号"
    assert "no-track" not in "".join(lp), "Loon 不支持 no-track"
    for h in AD_HOSTS:
        assert f"DOMAIN,{h},REJECT" in lp, f"Loon 漏了 {h}"
    for h in LOCAL_AD + UPSTREAM_AD:
        assert any(hit(r, h) for r in lp), f"Loon 漏了 {h}"
    for h in BIZ_HOSTS:
        assert not any(hit(r, h) for r in lp), f"Loon 误伤 {h}"
    assert len(lp) == 25, f"Loon 规则数 {len(lp)} != 25"
    # preload_ad 只切路径，不能整域拦 ib.snssdk.com
    assert "URL-REGEX,^https://ib\\.snssdk\\.com/api/ad/preload_ad/v3/,REJECT" in lp
    assert not any(r.split(",")[:2] == ["DOMAIN", "ib.snssdk.com"] for r in lp)
    assert "URL-REGEX,^https://ib\\.snssdk\\.com/api/ad/preload_ad/v3/,REJECT,no-track" in rs
    # MitM 只解密 ib.snssdk.com
    mitig = [l.strip() for l in PLUGIN.read_text(encoding="utf-8").split("[MitM]")[1].splitlines() if l.strip()]
    assert mitig == ["hostname = ib.snssdk.com"], mitig

    # 两侧等价性用「同一批样本域两边都命中」来验（Stash 用正则展开，
    # 直接比规则字面量会假红）。样本已在上面 AD_HOSTS/UPSTREAM_AD/BIZ_HOSTS 里逐条跑过。

    print(f"hongguo overrides ok ({len(rs)} rules, loon {len(lp)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
