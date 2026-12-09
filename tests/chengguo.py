#!/usr/bin/env python3
"""橙果短剧：IP 规则命中自建广告 SDK、不误伤站内；CSS 收口齐备；Stash/Loon 两侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Chengguo.stoverride"
PLUGIN = ROOT / "plugins" / "Chengguo.lpx"
JS = ROOT / "scripts" / "chengguo-hide-ads.js"

# 2026-12-09 CDP 抓包里真实出现（POST /api/sdk/ad/request）
AD_IPS = {"18.141.44.214", "47.131.152.211", "122.248.219.32"}
# 站内业务与海报 CDN，拦了页面就废
MUST_KEEP = ("chengguodj.com", "api2.chengguodj.com", "pic.tukqxb.cn")


def stash_rules(text):
    body = text.split("rules:", 1)[1].split("http:", 1)[0]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def loon_rules(text):
    return [l.strip() for l in text.splitlines() if re.match(r"^(IP-CIDR|DOMAIN)", l.strip())]


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    rs = stash_rules(text)
    assert len(rs) >= 3, f"规则太少: {rs}"

    ips = set()
    for r in rs:
        p = r.split(",")
        assert p[0] in ("IP-CIDR", "DOMAIN", "DOMAIN-SUFFIX"), f"意外规则类型: {r}"
        assert p[2] == "REJECT", f"策略不是 REJECT: {r}"
        if p[0] == "IP-CIDR":
            assert p[3] == "no-resolve", f"IP 规则缺 no-resolve: {r}"
            ips.add(p[1].split("/")[0])

    assert ips == AD_IPS, f"广告 IP 集合不符: {ips}"
    for r in rs:
        for k in MUST_KEEP:
            assert k not in r, f"误拦站内域: {r}"

    css = re.search(r"const CSS = '([^']*)'", JS.read_text(encoding="utf-8"))
    assert css, "脚本里没有 CSS 常量"
    css = css.group(1)
    assert "- name: 'chengguo-hide-ads'" in text, "Stash 没有 http.script 条目"
    assert "  body-rewrite:" not in text, "body-rewrite 会因 CSS 空格解析失败"

    assert '[class*="ssp-"]' in css and '[class*="xqbj-"]' in css, f"CSS 选择器不全: {css}"
    assert "display:none" in css

    js = JS.read_text(encoding="utf-8")
    assert css in js, "Loon 脚本的 CSS 与 Stash 不一致"
    assert "chengguo-hide-ads" in js, "脚本缺少幂等标记"
    assert "chengguo-hide-ads.js" in PLUGIN.read_text(encoding="utf-8"), "插件没引用脚本"

    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert loon == rs, f"Loon 规则与 Stash 不一致:\n{loon}\n{rs}"

    mitm = text.split("mitm:", 1)[1]
    assert "'chengguodj.com'" in mitm and "'*.chengguodj.com'" in mitm, "mitm 未覆盖裸域+通配"

    print(f"chengguo overrides ok ({len(rs)} rules, css {len(css)}B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
