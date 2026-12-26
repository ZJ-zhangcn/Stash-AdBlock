#!/usr/bin/env python3
"""missav.ai 覆写：规则结构 + 不误伤封面/视频源 + 代表域覆盖 + 双侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Missav.stoverride"
PLUGIN = ROOT / "plugins" / "Missav.lpx"

# 站内业务与内容域，任何一条都不许落在这些上（拦了会白屏/无封面/无视频）
BUSINESS = ("missav.ai", "doppiocdn.com", "surrit.com", "recombee.com",
            "cloudflare.com", "googleapis.com")

# 必须拦的代表域：抓包里真实出现过，且不是站内业务
MUST_HIT = {
    "go.mayzaent.com", "creative.greentrafsa.com", "cdn.storagexhd.com",
    "jp.medialhot.shop", "static.javhdhello.com", "stripchats.webcam",
    "stripchat.vision", "xhamsterlive.info", "sc7.com",
    "partwithner.com", "s.pine-harbor.shop", "sc.ec424.com", "exb.es344.com",
    "go.gasipedibexide.com", "creative.myavlive.com", "tsyndicate.com",
    "stripchatshow.global", "stripchatonline.com", "topcams.tv", "edge.1molchuan.top",
}


def rules(text):
    body = text.split("rules:", 1)[1]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def loon_rules(text):
    return [l.strip() for l in text.splitlines()
            if re.match(r"^DOMAIN(-SUFFIX)?,", l.strip())]


def hit(rule, host):
    kind, target = rule.split(",")[0], rule.split(",")[1]
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    return False


def check_loon_parity(stash_rules) -> None:
    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert len(loon) == len(stash_rules), f"Stash {len(stash_rules)} 条 vs Loon {len(loon)} 条"
    for s, l in zip(stash_rules, loon):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) >= 13, f"规则太少: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) >= 3 and parts[2] == "REJECT", f"策略不是 REJECT: {r}"

    # 一条都不能落在站内业务域上
    for r in rs:
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "www." + b), f"误拦业务域: {r}"

    for h in sorted(MUST_HIT):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    check_loon_parity(rs)

    print(f"missav overrides ok ({len(rs)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
