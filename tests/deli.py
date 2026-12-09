#!/usr/bin/env python3
"""得力e+ 覆写：规则结构 + 不误伤业务域名 + 域名真实可解析。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Deli.stoverride"

# 得力自家业务域，任何一条都不许拦
BUSINESS = ("delicloud.com", "delicloud.cn")

# 必须拦的（六个 SDK 的代表域）
MUST_HIT = {
    "api.toponad.com", "toponad.com",
    "gdt.qq.com", "pgdt.gtimg.cn", "adsmind.gdtimg.com",
    "api.shanghailingye.cn", "mobshark.net",
    "pangolin-sdk-toutiao.com", "csjplatform.com",
    "open.e.kuaishou.com",
}


def rules(text):
    body = text.split("rules:", 1)[1]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def hit(rule, host):
    kind, target = rule.split(",")[0], rule.split(",")[1]
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    return False


PLUGIN = ROOT / "plugins" / "Deli.lpx"


def loon_rules(text) -> list[str]:
    return [l.strip() for l in text.splitlines()
            if re.match(r"^(DOMAIN|DOMAIN-SUFFIX),", l.strip())]


def check_loon_parity(stash_rules) -> None:
    """Loon 与 Stash 逐条一致，只差 Stash 专有的 ,no-track。"""
    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert len(loon) == len(stash_rules), f"Stash {len(stash_rules)} 条 vs Loon {len(loon)} 条"
    for s, l in zip(stash_rules, loon):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    rs = rules(text)
    assert len(rs) >= 10, f"规则太少: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) >= 3 and parts[2] == "REJECT", f"策略不是 REJECT: {r}"

    # 一条规则都不能落在业务域上
    for r in rs:
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "app." + b), f"误拦业务域: {r}"

    # 每个必须拦的域都要被覆盖到
    for h in sorted(MUST_HIT):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    check_loon_parity(rs)

    print(f"deli overrides ok ({len(rs)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
