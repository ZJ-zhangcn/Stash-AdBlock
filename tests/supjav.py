#!/usr/bin/env python3
"""supjav 覆写：域名规则覆盖广告联盟不误伤业务域，CSS 收口齐备，双侧一致。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Supjav.stoverride"
PLUGIN = ROOT / "plugins" / "Supjav.lpx"
JS = ROOT / "scripts" / "supjav-hide-ads.js"

# 站内资源与必要第三方，任何一条都不许落在这些上
BUSINESS = ("supjav.com", "img.supjav.com", "challenges.cloudflare.com",
            "www.googletagmanager.com")

MUST_HIT = ("mnaspm.com", "mayzaent.com", "tapioni.com", "greentrafsa.com",
            "pinkyplayground.org", "djsalcbhew47.lol")

# 抓包里真实出现的广告子域，必须命中
AD_SUBS = ("go.mnaspm.com", "go.mayzaent.com", "cdn2.tapioni.com",
           "creative.greentrafsa.com", "40fx.djsalcbhew47.lol")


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
    assert len(rs) >= 6, f"规则太少: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) == 3 and parts[2] == "REJECT", f"策略不是 REJECT: {r}"
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "www." + b), f"误拦业务域: {r}"

    for h in MUST_HIT:
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"
    for h in AD_SUBS:
        assert any(hit(r, h) for r in rs), f"广告子域没覆盖: {h}"

    js = JS.read_text(encoding="utf-8")
    css_match = re.search(r"const CSS = '([^']*)'", js)
    assert css_match, "脚本里没有 CSS 常量"
    css = css_match.group(1)

    assert "- name: 'supjav-hide-ads'" in text, "Stash 没有 http.script 条目"
    assert "'supjav-hide-ads':" in text, "script-providers 未定义 supjav-hide-ads"
    assert "  body-rewrite:" not in text, "body-rewrite 会因 CSS 空格解析失败"
    assert "supjav-hide-ads.js" in text, "script-providers 没指向脚本"

    assert '[class*="movv-ad"]' in css, "CSS 缺 movv-ad 前缀选择器"

    # 弹窗链路：剥第三方 script + window.open 白名单，缺一个就还会弹外站
    assert "stripThirdPartyScripts" in js, "脚本没有剥第三方 <script src>"
    assert "window.open=function" in js, "脚本没有 window.open 守卫"
    assert "challenges.cloudflare.com" in js, "白名单漏了 CF 人机验证，剥了整站打不开"
    assert "googletagmanager" in js, "白名单漏了站点统计"

    lo = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert sorted(rs) == sorted(lo), f"两侧规则不一致\nstash={rs}\nloon={lo}"

    lp = PLUGIN.read_text(encoding="utf-8")
    assert "supjav-hide-ads.js" in lp, "Loon 脚本路径缺失"
    assert "hostname = supjav.com,*.supjav.com" in lp, "Loon MitM hostname 不完整"
    assert "{0,3}" not in lp, "Loon 不支持 {0,3}，用 [a-z]?[a-z]?[a-z]?"

    print(f"supjav overrides ok ({len(rs)} rules, css {len(css)}B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
