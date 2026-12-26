#!/usr/bin/env python3
"""得力e+ 覆写：规则命中 + 不误伤业务/非目标域 + Stash/Loon parity。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Deli.stoverride"

# 得力自家业务域，任何一条都不许拦
BUSINESS = ("delicloud.com", "delicloud.cn", "v2-app.delicloud.com")

# 必须拦的（原有 SDK 域名 + 解密 IPA 中的新端点）
MUST_HIT = {
    "api.toponad.com", "toponad.com",
    # 2026-12-20 抓包：TopOn 实际在跑的入口
    "api.anythinktech.com", "tk.anythinktech.com", "img.anythinktech.com",
    "adx-strategy-api-cn.statisticslinks.com", "da.statisticslinks.com",
    "gdt.qq.com", "pgdt.gtimg.cn", "adsmind.gdtimg.com",
    "api.shanghailingye.cn", "mobshark.net",
    "pangolin-sdk-toutiao.com", "csjplatform.com",
    "open.e.kuaishou.com",
    "api.htp.ad-scope.com.cn", "sdk-api.adn-plus.com.cn",
    "sdk-event.beizi.biz", "sdk.adx.adwangmai.com",
    "sdk-cfg.adx.adwangmai.com", "static.adwangmai.com",
    "oss.cdn.adintl.cn", "sdkcfg.adintl.cn",
    "bid.buluken.com", "sl.buluken.com", "sdkconf.buluken.com",
    "t.hs.lingjuad.com",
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

    # 业务域不被拦
    for r in rs:
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "app." + b), f"误拦业务域: {r}"

    # 仅拦 Oct 素材 CDN，不扩大到 AdIntl 反馈页/测试域。
    for h in ("www.adintl.cn", "test.s.adintl.cn"):
        assert not any(hit(r, h) for r in rs), f"误拦非素材端点: {h}"

    # 每个必须拦的域都要被覆盖到
    for h in sorted(MUST_HIT):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"

    check_loon_parity(rs)

    print(f"deli overrides ok ({len(rs)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
