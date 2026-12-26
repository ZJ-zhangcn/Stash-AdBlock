#!/usr/bin/env python3
"""hanime1.me 覆写：域名规则覆盖广告域不误伤视频源，CSS 收口选择器齐备，双侧一致。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Hanime.stoverride"
PLUGIN = ROOT / "plugins" / "Hanime.lpx"
JS = ROOT / "scripts" / "hanime-hide-ads.js"

# 站内资源与视频主源，任何一条都不许落在这些上
BUSINESS = ("hanime1.me", "vdownload.hembed.com", "cdn.plyr.io",
            "code.jquery.com", "cdn.jsdelivr.net", "fonts.loli.net")

# 2026-12-09 CDP 抓包里真实出现的广告域
MUST_HIT = ("jads.co", "impactserving.com", "bluetrafficstream.com", "greentrafsa.com")


def stash_rules(text):
    body = text.split("rules:", 1)[1].split("http:", 1)[0]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def loon_rules(text):
    return [l.strip() for l in text.splitlines() if re.match(r"^DOMAIN(-SUFFIX)?,", l.strip())]


def hit(rule, host):
    kind, target = rule.split(",")[0], rule.split(",")[1]
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    return False


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    rs = stash_rules(text)
    assert len(rs) >= 4, f"规则太少: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) == 3 and parts[2] == "REJECT", f"策略不是 REJECT: {r}"

    for r in rs:
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "www." + b), f"误拦业务域: {r}"
    for h in MUST_HIT:
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    # 正例：真实广告子域必须命中
    for h in ("poweredby.jads.co", "cdn.impactserving.com",
              "go.bluetrafficstream.com", "creative.greentrafsa.com"):
        assert any(hit(r, h) for r in rs), f"子域没覆盖: {h}"

    # CSS 只存在于 JS 里，Stash 与 Loon 共用。
    js = JS.read_text(encoding="utf-8")
    css_match = re.search(r"const CSS = '([^']*)'", js)
    assert css_match, "脚本里没有 CSS 常量"
    css = css_match.group(1)

    assert "- name: 'hanime-hide-ads'" in text, "Stash 没有 http.script 条目"
    assert "'hanime-hide-ads':" in text, "script-providers 未定义 hanime-hide-ads"
    assert "  body-rewrite:" not in text, "body-rewrite 会因 CSS 空格解析失败"

    for sel in ('[class*="ad-container"]', '[class*="ad-scale"]', '[class*="sidebar-ad"]',
                '[class*="juicyads"]', '[class*="sponsor-bg"]',
                'iframe[src*="bluetrafficstream"]', "hanime-hide-ads.js",
                '#mobile-ad', '#double-banners-adjust', '#vertical-ad-container',
                'a[href*="erodalabs.com"]', '.home-genre-tabs-wrapper:has('):
        if sel.endswith(".js"):
            assert sel in text, f"script-providers 没指向 {sel}"
        else:
            assert sel in css, f"CSS 缺选择器: {sel}"

    # 播放页 JuicyAds 的 92px 内联空条必须有针对性选择器
    assert '#player-div-wrapper > div[style*="height: 92px"]' in css, "缺 92px 空条选择器"

    # Stash 与 Loon 规则逐条一致
    lo = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert sorted(rs) == sorted(lo), f"两侧规则不一致\nstash={rs}\nloon={lo}"

    # Loon 侧脚本路径与 hostname
    lp = PLUGIN.read_text(encoding="utf-8")
    assert "hanime-hide-ads.js" in lp, "Loon 脚本路径缺失"
    assert "hostname = hanime1.me,*.hanime1.me" in lp, "Loon MitM hostname 不完整"
    # Loon 规则行不能有逗号以外的问题；脚本行正则不能含 {0,3}（按逗号切分）
    assert "{0,3}" not in lp, "Loon 不支持 {0,3}，用 [a-z]?[a-z]?[a-z]?"

    print(f"hanime overrides ok ({len(rs)} rules, css {len(css)}B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
