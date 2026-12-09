#!/usr/bin/env python3
"""jable 覆写：域名规则覆盖广告域不误伤视频源，CSS 收口选择器齐备，双侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Jable.stoverride"
PLUGIN = ROOT / "plugins" / "Jable.lpx"
JS = ROOT / "scripts" / "jable-hide-ads.js"

# 站内资源与视频主源，任何一条都不许落在这些上
BUSINESS = ("jable.tv", "mushroomtrack.com")

# 2026-12-09 CDP 抓包里真实出现的广告域
MUST_HIT = {
    "cdn.tapioni.com", "cdn2.tapioni.com", "static.adxadserv.com", "ads.adxadserv.com",
    "a.magsrv.com", "s.magsrv.com", "a.labadena.com", "creative.greentrafsa.com",
    "go.mnaspm.com", "imasdk.googleapis.com", "s0.2mdn.net",
}

# 顶栏导航站链接：拦了点了没反应，必须放过
NAV_SAFE = ("141jj.com", "huu29.com", "huu32.com", "fuu78.com", "theporndude.com")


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
    assert len(rs) >= 10, f"规则太少: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) == 3 and parts[2] == "REJECT", f"策略不是 REJECT: {r}"

    for r in rs:
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "www." + b), f"误拦业务域: {r}"
        for n in NAV_SAFE:
            assert not hit(r, n), f"误拦导航站: {r}"

    for h in sorted(MUST_HIT):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    # CSS 收口：每一类空槽都要有对应选择器
    # CSS 只存在于 JS 里：Stash 与 Loon 共用 scripts/jable-hide-ads.js。
    css_match = re.search(r"const CSS = '([^']*)'", JS.read_text(encoding="utf-8"))
    assert css_match, "脚本里没有 CSS 常量"
    css = css_match.group(1)
    # Stash 侧必须用 http.script 引用同一份脚本（body-rewrite 的 replace-regex
    # 按空格分词，CSS 里的空格会导致导入报错或错配）。
    assert "- name: 'jable-hide-ads'" in text, "Stash 没有 http.script 条目"
    assert "'jable-hide-ads':" in text, "script-providers 未定义 jable-hide-ads"
    assert "  body-rewrite:" not in text, "body-rewrite 会因 CSS 空格解析失败"

    for sel in ("[data-adxad-v3]", "iframe.na", ".text-sponsor", ".plyr__ads",
                ".right-sidebar .row > div:has(> div a[href]:not([href*=\"jable.tv\"]))"):
        assert sel in css, f"CSS 没覆盖 {sel}"
    assert "display:none" in css, "CSS 没有 display:none"

    # 侧栏判定必须是「指向站外」，不能反过来把站内卡片也藏了
    assert ':not([href*="jable.tv"])' in css, "侧栏判定不是站外链接"

    js = JS.read_text(encoding="utf-8")
    assert css in js, "Loon 脚本的 CSS 与 Stash 不一致"
    assert "jable-hide-ads.js" in PLUGIN.read_text(encoding="utf-8"), "插件没引用脚本"
    assert "jable-hide-ads" in js, "脚本缺少幂等标记"

    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert loon == rs, f"Loon 规则与 Stash 不一致:\n{loon}\n{rs}"

    print(f"jable overrides ok ({len(rs)} rules, css {len(css)}B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
