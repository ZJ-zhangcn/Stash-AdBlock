#!/usr/bin/env python3
"""京东开屏：策略接口拦掉、素材只拦竖图、不误伤公共网关，双侧一致。

开屏有两条路，缺一条就还会看到开屏：
  1. smart_delivery_strategy 投放策略接口（HAR 实测，拦掉即无开屏）
  2. m.360buyimg.com/mobilecms/s<宽>x<高>_ 竖图素材
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "JD.stoverride"
PLUGIN = ROOT / "plugins" / "JD.lpx"

# 京东 App 的公共网关，任何规则都不许命中
SHARED_GATEWAY = ("https://api.m.jd.com/client.action?functionId=wareBusiness",
                  "https://api.m.jd.com/client.action?functionId=orderList")


def stash_rules(text):
    body = text.split("rules:", 1)[1].split("http:", 1)[0]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def loon_rules(text):
    return [l.strip() for l in text.splitlines() if re.match(r"^(URL-REGEX|DOMAIN)", l.strip())]


def pattern_of(rule):
    """`TYPE,pattern,REJECT[,opt]` —— pattern 里可能自带逗号（如 s\d{3,4}），
    只能从 REJECT 处反向切，不能按逗号取值。"""
    rest = rule.split(",", 1)[1]
    return rest.rsplit(",REJECT", 1)[0]


def hit(rule, url):
    return re.search(pattern_of(rule), url) is not None


def main() -> int:
    text = STASH.read_text(encoding="utf-8")
    rs = stash_rules(text)

    # 1) 策略接口必须在，且尾巴收紧（不许吃掉同前缀的其它 functionId）
    policy = [r for r in rs if "smart_delivery_strategy" in r]
    assert len(policy) == 1, f"策略规则数不对: {policy}"
    assert hit(policy[0], "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy&x=1")
    assert hit(policy[0], "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy")
    wider = "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy_v2x"
    assert not hit(policy[0], wider), "正则尾巴没收紧，会吃掉同前缀的其它 functionId"

    # 2) 素材规则只吃竖图，方图与横幅必须穿过
    creative = [r for r in rs if "360buyimg" in r]
    assert len(creative) == 1, f"素材规则数不对: {creative}"
    for url in ("https://m.360buyimg.com/mobilecms/s1125x2436_jfs/t1/x.jpg",
                "https://m.360buyimg.com/mobilecms/s1080x1920_jfs/t1/x.jpg"):
        assert hit(creative[0], url), f"竖图没命中: {url}"
    for url in ("https://m.360buyimg.com/mobilecms/s714x714_jfs/t1/x.jpg",
                "https://m.360buyimg.com/mobilecms/s1242x130_jfs/t1/x.jpg",
                "https://m.360buyimg.com/mobilecms/s400x400_jfs/t1/x.jpg"):
        assert not hit(creative[0], url), f"误伤非竖图: {url}"

    # 3) 公共网关不能被任何规则命中
    for r in rs:
        for url in SHARED_GATEWAY:
            assert not hit(r, url), f"误拦公共网关: {r}"

    # 4) MitM 必须覆盖两个被解密的域
    mitm = re.findall(r"^\s*-\s*'([^']+)'\s*$", text.split("mitm:", 1)[1], re.M)
    assert "api.m.jd.com" in mitm and "m.360buyimg.com" in mitm, f"MitM 不全: {mitm}"

    # 5) 双侧语义一致。Loon 规则行不能有逗号，所以 `{3,4}` 只能写成 `\d\d\d\d?`，
    #    字符串必然不同 —— 用同一批探针比命中结果，而不是比文本。
    lo = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert len(lo) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(lo)} 条\n{rs}\n{lo}"
    probes = (
        "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy",
        "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy&x=1",
        "https://api.m.jd.com/client.action?functionId=smart_delivery_strategy_v2x",
        "https://api.m.jd.com/client.action?functionId=wareBusiness",
        "https://m.360buyimg.com/mobilecms/s1125x2436_jfs/t1/x.jpg",
        "https://m.360buyimg.com/mobilecms/s1080x1920_jfs/t1/x.jpg",
        "https://m.360buyimg.com/mobilecms/s714x714_jfs/t1/x.jpg",
        "https://m.360buyimg.com/mobilecms/s1242x130_jfs/t1/x.jpg",
        "https://m.360buyimg.com/mobilecms/s400x400_jfs/t1/x.jpg",
    )
    for s, l in zip(rs, lo):
        assert [hit(s, u) for u in probes] == [hit(l, u) for u in probes], \
            f"两侧语义不一致:\nStash {s}\nLoon  {l}"

    lp = PLUGIN.read_text(encoding="utf-8")
    assert "hostname = m.360buyimg.com, api.m.jd.com" in lp, "Loon MitM 不全"
    assert "no-track" not in "".join(lo), "Loon 不支持 no-track"

    print(f"jd overrides ok ({len(rs)} rules)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
