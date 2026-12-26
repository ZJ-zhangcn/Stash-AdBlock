#!/usr/bin/env python3
"""Top Widgets⁺：规则结构、冷启动广告入口与统计/日志放行。"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "TopWidgets.stoverride"

# 必须放行的（拦了 App 就废或白屏）
MUST_NOT_BLOCK = (
    "api.topwidgets.com", "api.firstfew.ai",
    "oss.topwidgets.com", "storm-oss.topwidgets.cn",
    "storm-oss-cdn.topwidgets.com", "single-page.topwidgets.com",
    "share.topwidgets.com", "t.topwidgets.com",
    "detailroi.com", "api-receiver.detailroi.com", "rule.detailroi.com",
    "fundingchoicesmessages.google.com",
    "sdk.e.qq.com", "v.gdt.qq.com",
    "log-api.pangolin-sdk-toutiao.com",
    "api-access.pangolin-sdk-toutiao1.com",
)

# 必须拦的（每家 SDK 至少一条）
MUST_HIT = {
    "api.toponad.com": "TopOn",
    "gdt.qq.com": "GDT",
    "gromore.pangolin-sdk-toutiao.com": "穿山甲",
    "api-access.pangolin-sdk-toutiao-b.com": "穿山甲冷启动取广",
    "sf3-fe-tos.pglstatp-toutiao.com": "穿山甲素材",
    "a.applovin.com": "AppLovin",
    "mintegral.com": "Mintegral",
    "unityads.unity3d.com": "Unity Ads",
    "gateway.unityads.unity3d.com": "Unity Ads",
    "a-adq.mediation.unity3d.com": "Unity AdQuality",
    "mobads.baidu.com": "百青藤",
    "mobads-logs.baidu.com": "百青藤",
    "cpro.baidustatic.com": "百青藤",
    "googleads.g.doubleclick.net": "AdMob",
    "pagead2.googlesyndication.com": "AdMob",
    "imasdk.googleapis.com": "AdMob",
    "api16-access-ttp.tiktokpangle.us": "Pangle 海外",
    "cdn-adn-https-new.mtgglobals.com": "Mintegral CDN",
    "ep2.facebook.com": "Meta SDK 归因（抓包 617）",
}


def rules(text):
    body = re.split(r"^[a-z-]+:", text.split("rules:", 1)[1], maxsplit=1, flags=re.M)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule, host):
    parts = rule.split(",")
    kind, target = parts[0], parts[1]
    if len(parts) < 3 or parts[2] != "REJECT":
        return False
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    return False


def decision(rules, host):
    for rule in rules:
        parts = rule.split(",")
        if len(parts) < 3:
            continue
        if (parts[0] == "DOMAIN" and host == parts[1]) or (
            parts[0] == "DOMAIN-SUFFIX" and
            (host == parts[1] or host.endswith("." + parts[1]))
        ):
            return parts[2]
    return None


PLUGIN = ROOT / "plugins" / "TopWidgets.lpx"


def check_loon_parity(stash_rules) -> None:
    """Loon 与 Stash 逐条一致，只差 Stash 专有的 ,no-track。"""
    loon = [l.strip() for l in PLUGIN.read_text(encoding="utf-8").splitlines()
            if re.match(r"^(DOMAIN|DOMAIN-SUFFIX),", l.strip())]
    assert len(loon) == len(stash_rules), f"Stash {len(stash_rules)} 条 vs Loon {len(loon)} 条"
    for s, l in zip(stash_rules, loon):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"


def main() -> int:
    rs = rules(SRC.read_text(encoding="utf-8"))
    assert len(rs) >= 40, f"规则太少: {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"), f"不支持的规则类型: {r}"
        assert len(parts) >= 3 and parts[2] in ("REJECT", "DIRECT"), f"策略无效: {r}"

    for h in MUST_NOT_BLOCK:
        assert decision(rs, h) != "REJECT", f"误拦业务/素材域: {decision(rs, h)} vs {h}"

    for h, sdk in MUST_HIT.items():
        assert any(hit(r, h) for r in rs), f"没覆盖 {sdk}: {h}"

    for h in ("log-api.pangolin-sdk-toutiao.com",
              "api-access.pangolin-sdk-toutiao1.com"):
        assert decision(rs, h) == "DIRECT", f"冷启动实测日志/统计应放行: {h}"

    names = [r.split(",")[1] for r in rs]
    dup = {n for n in names if names.count(n) > 1}
    assert not dup, f"重复域名: {dup}"

    check_loon_parity(rs)

    # 2026-12-20 抓包：/bff/advertisement/query 的 data 是广告位配置列表，置空；Stash/Loon 双端都有。
    text = SRC.read_text(encoding="utf-8")
    m = re.search(r"'(\^https://api\\\.topwidgets\\\.com/bff/advertisement/query) response-jq (.+)'", text)
    assert m, "缺 advertisement/query 的 body-rewrite"
    jq = m.group(2)
    out = subprocess.run(["jq", "-c", jq], input='{"ret":0,"data":[{"key":"splash_cold"}]}',
                         capture_output=True, text=True, check=True).stdout.strip()
    assert out == '{"ret":0,"data":[]}', out
    loon_src = PLUGIN.read_text(encoding="utf-8")
    assert "bff\\/advertisement\\/query" in loon_src and "hostname = api.topwidgets.com" in loon_src

    # 规则数量固定，改动必须同步 Stash 与 Loon。
    assert len(rs) == 48, f"规则数变了: {len(rs)}"
    print(f"topwidgets overrides ok ({len(rs)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
