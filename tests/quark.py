#!/usr/bin/env python3
"""夸克覆写：域名 REJECT 命中 + 不误伤业务域 + Stash/Loon parity。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Quark.stoverride"
PLUGIN = ROOT / "plugins" / "Quark.lpx"

# 夸克/神马业务域，任何一条都不许拦
BUSINESS = (
    "m.quark.cn", "drive-m.quark.cn", "api.quark.cn", "image.quark.cn",
    "quark.sm.cn", "m.sm.cn", "vt.sm.cn", "cdn.sm.cn",
    "www.baidu.com", "m.baidu.com",
)

MUST_HIT = {
    "splash.quark.cn", "huichuan.sm.cn", "wolong-dsp.sm.cn", "adn.yolinkmob.com",
    "108078.com", "mon.snssdk.com", "mobads.baidu.com", "cpro.baidustatic.com",
    "jadyun.com", "dsp-x.jd.com", "opehs.tanx.com", "videoproxy.tanx.com",
    "open.e.kuaishou.com", "ulog-sdk.ksapisrv.com", "api.yunxish.com",
    "cpc-service-square.iggrowth.cn",
}


def rules(text):
    body = text.split("rules:", 1)[1]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule, host):
    kind, target = rule.split(",")[0], rule.split(",")[1]
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    return False


def loon_rules(text):
    return [l.strip() for l in text.splitlines()
            if re.match(r"^(DOMAIN|DOMAIN-SUFFIX),", l.strip())]


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) >= 20, f"规则太少: {len(rs)}"
    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持: {r}"
        assert parts[2] == "REJECT", f"策略不是 REJECT: {r}"

    for r in rs:
        for b in BUSINESS:
            assert not hit(r, b), f"误拦业务域: {r} vs {b}"

    for h in sorted(MUST_HIT):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert len(loon) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(loon)} 条"
    for s, l in zip(rs, loon):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"

    sys.path.insert(0, str(ROOT))
    from check import check_plugin
    errors = check_plugin(PLUGIN)
    assert not errors, "\n".join(errors)
    print(f"quark overrides ok ({len(rs)} rules, parity)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
