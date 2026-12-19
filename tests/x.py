#!/usr/bin/env python3
"""X（推特）去广告：广告域全覆盖、业务域零误伤、双侧一致、不带 MitM。

判据：X 12.53 脱壳 IPA（com.atebits.Tweetie2）静态审计 —— XAppLibraries 里
GADMobileAds 取广域 + T1Twitter 的 googleSSPNative*AdUnitID / is*SSPEnabled、
XServiceLibraries 的 TFSTwitterPromotedSSPMetadata / AdsIDSync、以及
XC 证书固定（所以本覆写刻意不带 MitM）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "X.stoverride"
PLUGIN = ROOT / "plugins" / "X.lpx"

# 必须拦的（每个域名对应包内实测出处）
MUST_HIT = {
    "googleads.g.doubleclick.net": "AdMob 取广（XAppLibraries 字符串）",
    "googleads.g.doubleclick-cn.net": "AdMob 国内取广",
    "pagead2.googlesyndication.com": "AdMob /pagead/gen_204 日志",
    "googleadservices.com": "Google 广告点击跳转",
    "imasdk.googleapis.com": "GMA native_video.html",
    "ddl.app-ads-services.com": "GMA 安装转化回传",
    "analytics.twitter.com": "广告 ID 同步 / 归因",
    "analytics.x.com": "广告 ID 同步 / 归因",
    "static.ads-twitter.com": "X 广告像素（上游域名层）",
}

# 绝不能碰（拦了 App 废 / 业务域 / 订阅与深链）
MUST_NOT_BLOCK = (
    "api.twitter.com", "api.x.com", "graphql.twitter.com",
    "upload.twitter.com", "upload.x.com",
    "pbs.twimg.com", "video.twimg.com", "abs.twimg.com", "video-s.twimg.com",
    "ton.twitter.com", "caps.twitter.com", "cards.twitter.com", "concon.twitter.com",
    "t.co", "x.com", "twitter.com", "www.x.com", "www.twitter.com",
    "help.x.com", "help.twitter.com", "privacy.x.com", "legal.x.com",
    "ads.x.com", "ads.twitter.com", "ads-api.x.com", "ads-api.twitter.com",
    "scribe.twitter.com", "syndication.twitter.com",
    "twitter.app.link", "twitter-alternate.app.link", "twitter.tlnk.io",
    "app-measurement.com", "admob-gmats.uc.r.appspot.com",
    "accounts.google.com", "oauth2.googleapis.com",
)


def stash_rules() -> list[str]:
    body = SRC.read_text(encoding="utf-8").split("\nrules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules() -> list[str]:
    return [l.strip() for l in PLUGIN.read_text(encoding="utf-8").splitlines()
            if l.strip().startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))]


def hit(rule: str, host: str) -> bool:
    parts = rule.split(",")
    kind, target = parts[0], parts[1]
    if len(parts) < 3 or parts[2] != "REJECT":
        return False
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    raise AssertionError(f"未处理的规则类型 {kind}")


def main() -> int:
    rs = stash_rules()
    assert len(rs) == 9, f"期望 9 条规则，实际 {len(rs)}: {rs}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) == 4 and parts[2] == "REJECT" and parts[3] == "no-track", f"规则格式不对: {r}"

    for h, why in MUST_HIT.items():
        assert any(hit(r, h) for r in rs), f"没覆盖 {why}: {h}"
    for h in MUST_NOT_BLOCK:
        assert not any(hit(r, h) for r in rs), f"误拦业务域: {h}"

    # 覆盖断言：suffix 要罩住真正的取广子域
    for h in ("googleads.g.doubleclick.net", "googleads4.g.doubleclick.net",
              "tpc.googlesyndication.com", "pagead2.googlesyndication.com",
              "www.googleadservices.com"):
        assert any(hit(r, h) for r in rs), f"suffix 没覆盖 {h}"

    # 证书固定：MitM 只能覆盖网页版 x.com，绝不能碰 api.x.com / api.twitter.com。
    src = SRC.read_text(encoding="utf-8")
    mitm = set(re.findall(r"^\s+- '([^']+)'\s*$", src.split("\nhttp:", 1)[1].split("script:", 1)[0], re.M)) if "\nhttp:" in src else set()
    assert mitm == {"x.com", "www.x.com"}, f"Stash mitm 只该有 x.com/www.x.com，实际 {mitm}"
    assert "api.x.com" not in src.split("mitm:", 1)[1].split("script:", 1)[0], "api.x.com 不能进 mitm（原生 App 固定证书）"
    assert "x-web-hide-ads" in src, "覆写缺少网页版去广告脚本"
    assert "body-rewrite" not in src and "url-rewrite" not in src, "不该带重写"
    lpx = PLUGIN.read_text(encoding="utf-8")
    loon_mitm = set(re.findall(r"hostname\s*=\s*(.+)", lpx))
    assert loon_mitm == {"x.com,www.x.com"}, f"Loon MitM 不对: {loon_mitm}"
    assert "api." not in lpx.split("[MitM]", 1)[1], "Loon MitM 不能带 api 主机"
    assert "x-web-hide-ads.js" in lpx, "Loon 缺少网页版去广告脚本"
    assert (ROOT / "scripts" / "x-web-hide-ads.js").exists(), "脚本文件缺失"

    # 双侧逐条一致（只差 Stash 专有 ,no-track）
    lp = loon_rules()
    assert len(lp) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(lp)} 条"
    for s, l in zip(rs, lp):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"
    for r in lp:
        assert not any(hit(r, h) for h in MUST_NOT_BLOCK), f"Loon 误拦: {r}"

    # 不能有重复域名
    names = [r.split(",")[1] for r in rs]
    dup = {n for n in names if names.count(n) > 1}
    assert not dup, f"重复域名: {dup}"

    print(f"x overrides ok ({len(rs)} rules, {len(MUST_HIT)} must-hit, "
          f"{len(MUST_NOT_BLOCK)} biz intact, web-only MitM)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
