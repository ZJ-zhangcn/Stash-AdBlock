#!/usr/bin/env python3
"""淘宝去广告：只拦确定的埋点/跳转域，不碰主 API 与需要直连的业务域，双侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Taobao.stoverride"
PLUGIN = ROOT / "plugins" / "Taobao.lpx"

# 必须拦的（抓包/包内引用定位到的四条）
MUST_HIT = {
    "h-adashx.ut.taobao.com",      # 阿里妈妈曝光上报
    "click.mz.simba.taobao.com",   # 广告点击跳转
    "ulk.alimama.com",             # 联盟链接
    "tfc.alimama.com",
}

# 绝不能碰：主 API / 登录 / 图片 CDN（第三方插件显式 DIRECT 的同一批）
BUSINESS = (
    "acs.m.taobao.com", "guide-acs.m.taobao.com", "trade-acs.m.taobao.com",
    "atoken.m.taobao.com", "ossgw.alicdn.com", "hudong.alicdn.com",
)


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
    rs = rules(SRC.read_text(encoding="utf-8"))
    assert len(rs) == 4, f"规则数变了: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] == "DOMAIN", f"只用连接层 DOMAIN 规则: {r}"
        assert len(parts) >= 3 and parts[2] == "REJECT", f"策略不是 REJECT: {r}"

    for h in sorted(MUST_HIT):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    for b in BUSINESS:
        assert not any(hit(r, b) for r in rs), f"误拦业务域: {b}"

    # 不上证书：Loon 侧一旦加了 MitM/Script 就打破了「连接层解决」的前提
    text = PLUGIN.read_text(encoding="utf-8")
    assert "[MitM]" not in text and "[Script]" not in text, "Loon 侧不该有 MitM/Script"

    check_loon_parity(rs)

    print(f"taobao overrides ok ({len(rs)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
