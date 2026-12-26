#!/usr/bin/env python3
"""pornhub 覆写：mock 正则要命中真实 ads_batch，域名规则不误伤内容 CDN，双侧一致。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Pornhub.stoverride"
PLUGIN = ROOT / "plugins" / "Pornhub.lpx"

# 2026-12-09 抓包里的真实请求行，截到 path 为止（query 太长，只留前缀 + 完整 query 样本）
REAL_URLS = [
    "https://cn.pornhub.com/_xa/ads_batch?ads=true&channel%5Bcontext_page_type%5D=home&site_id=2",
    "https://www.pornhub.com/_xa/ads_batch?ads=true&channel%5Bcontext_page_type%5D=video",
    "https://pornhub.com/_xa/ads_batch?ads=true&zone=5",
]

# 不能被 ads_batch 规则命中的同域请求
NEGATIVE = [
    "https://cn.pornhub.com/_xa/deep_pixel?h=abc",
    "https://cn.pornhub.com/view_video.php?viewkey=67f1e2a2c4b1a",
    "https://ei.phncdn.com/www-static/js/ph-footer.js",
]

BUSINESS = ("pornhub.com", "phncdn.com")


def stash_rules(text):
    body = text.split("rules:", 1)[1].split("http:", 1)[0]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


def loon_rules(text):
    return [l.strip() for l in text.splitlines()
            if re.match(r"^DOMAIN(-SUFFIX)?,", l.strip())]


def stash_mock_n(text, idx):
    body = text.split("mock:", 1)[1]
    ms = re.findall(r"-\s*match:\s*'([^']+)'\s*\n\s*text:\s*'([^']*)'\s*\n\s*status-code:\s*(\d+)", body)
    assert len(ms) > idx, f"mock 条目不足 {idx+1} 条"
    return ms[idx][0], ms[idx][1], int(ms[idx][2])


def stash_mock(text):
    m = re.search(r"mock:\s*\n\s*-\s*match:\s*'([^']+)'\s*\n\s*text:\s*'([^']*)'\s*\n\s*status-code:\s*(\d+)", text)
    assert m, "找不到 mock 段"
    return m.group(1), m.group(2), int(m.group(3))


def loon_rewrite(text, suffix="reject-array"):
    for line in text.splitlines():
        if line.startswith("^") and line.rstrip().endswith(suffix):
            return line.split(" ")[0]
    raise AssertionError(f"找不到 {suffix} 复写")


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
    assert len(rs) == 4, f"域名规则应为 4 条，实际 {len(rs)}"

    for r in rs:
        parts = r.split(",")
        assert parts[0] == "DOMAIN-SUFFIX" and parts[2] == "REJECT", f"规则格式不对: {r}"
        for b in BUSINESS:
            assert not hit(r, b) and not hit(r, "cn." + b), f"误拦业务域: {r}"

    # 广告域必须都在规则里
    for h in ("pix-ht.trafficjunky.net", "static.trafficjunky.com",
              "media.trafficjunky.net", "t.fluxtrck.site", "go.rmishe.com"):
        assert any(hit(r, h) for r in rs), f"没覆盖: {h}"
    # 但同一联盟的跟踪域不能顺带把内容域带走
    assert not any(hit(r, "pix-fl.phncdn.com") for r in rs), "phncdn 被误杀"

    # mock 正则要命中真实请求，且不误伤同域其它接口
    pat, body, code = stash_mock(text)
    rx = re.compile(pat)
    assert (body, code) == ("[]", 200), f"mock 应返回 200 []，实际 {code} {body!r}"
    for u in REAL_URLS:
        assert rx.search(u), f"mock 没命中: {u}"
    for u in NEGATIVE:
        assert not rx.search(u), f"mock 误伤: {u}"
    # 2026-12-26 抓包 621：播放器贴片 VAST 接口 /_xa/ads 也要 mock 成 {}，且不能抢 ads_batch 的请求
    ads_pat, ads_body, ads_code = stash_mock_n(text, 1)
    arx = re.compile(ads_pat)
    assert (ads_body, ads_code) == ("{}", 200), f"贴片 mock 应返回 200 {{}}，实际 {ads_code} {ads_body!r}"
    for u in ("https://cn.pornhub.com/_xa/ads?zone=5", "https://www.pornhub.com/_xa/ads?x=1"):
        assert arx.search(u), f"贴片 mock 没命中: {u}"
    assert not arx.search(REAL_URLS[0]), "贴片 mock 抢了 ads_batch"
    assert not arx.search("https://cn.pornhub.com/_xa/ads_batch?ads=true"), "贴片 mock 误伤 ads_batch"

    # Loon 侧：规则逐条一致 + 复写正则命中同样的 URL
    loon = loon_rules(PLUGIN.read_text(encoding="utf-8"))
    assert loon == rs, f"Loon 规则与 Stash 不一致:\n{loon}\n{rs}"
    lrx = re.compile(loon_rewrite(PLUGIN.read_text(encoding="utf-8")))
    for u in REAL_URLS:
        assert lrx.search(u), f"Loon 复写没命中: {u}"
    for u in NEGATIVE:
        assert not lrx.search(u), f"Loon 复写误伤: {u}"
    lrx2 = re.compile(loon_rewrite(PLUGIN.read_text(encoding="utf-8"), "reject-dict"))
    assert lrx2.search("https://cn.pornhub.com/_xa/ads?zone=5"), "Loon 贴片复写没命中"
    assert not lrx2.search(REAL_URLS[0]), "Loon 贴片复写误伤 ads_batch"

    # CSS 收空槽：Stash 走 body-rewrite，Loon 走脚本，两边的选择器必须覆盖到
    # 广告位本身 + 容器格子 + 站内「检测到 Adblock」提示条。
    # CSS 只存在于 JS 里：Stash 与 Loon 共用 scripts/pornhub-hide-ads.js。
    js = (ROOT / "scripts" / "pornhub-hide-ads.js").read_text(encoding="utf-8")
    css_match = re.search(r"const CSS = '([^']*)'", js)
    assert css_match, "脚本里没有 CSS 常量"
    css = css_match.group(1)
    assert "- name: 'pornhub-hide-ads'" in text, "Stash 没有 http.script 条目"
    assert "  body-rewrite:" not in text, "body-rewrite 会因 CSS 空格解析失败"

    for sel in (".js_promoItem", ".adsbytrafficjunky", "dcgbb.alpha", "#js-abContainterMain"):
        assert sel in css, f"CSS 没覆盖 {sel}"
    assert "display:none" in css, "CSS 没有 display:none"

    assert css in js, "Loon 脚本的 CSS 与 Stash 不一致"
    assert "pornhub-hide-ads.js" in PLUGIN.read_text(encoding="utf-8"), "插件没引用脚本"

    print(f"pornhub overrides ok ({len(rs)} rules, mock {code} {body}, css {len(css)}B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
