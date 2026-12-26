#!/usr/bin/env python3
"""小红书去广告：域名规则只拦广告域、jq 行为正确、双侧逐条一致。

判据：小红书 9.60.1 脱壳 IPA（com.xingin.discover，discover.app）静态审计 +
RuCu6/可莉 kelee 上游插件字段（splash_config 的 ads_groups、system_service/config 的 splash、
v6/homefeed 的 ads_info）。没有真机抓包，响应样本按上游字段构造，验证逻辑而非响应结构。
python3 tests/xiaohongshu.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Xiaohongshu.stoverride"
PLUGIN = ROOT / "plugins" / "Xiaohongshu.lpx"

MUST_HIT = {
    "ad.xiaohongshu.com": "广告落地页",
    "ad-splash.xiaohongshu.com": "开屏取广后端",
    "splash-online-decision.xiaohongshu.com": "开屏在线决策",
    "ads-img-al.xhscdn.com": "广告素材 CDN",
    "ads-img-bak.xhscdn.com": "广告素材 CDN 备用",
    "odm.app-ads-services.com": "Google Ads 应用转化 SDK",
    "muf.app-ads-services.com": "Google Ads 应用转化 SDK",
    "www.app-ads-services.com": "Google Ads 应用转化 SDK",
}

# 绝不能碰：主网关 / 业务域 / 业务素材 CDN / applinks 落地
MUST_NOT_BLOCK = (
    "edith.xiaohongshu.com", "www.xiaohongshu.com", "pages.xiaohongshu.com",
    "agree.xiaohongshu.com", "oia.xiaohongshu.com", "search.xiaohongshu.com",
    "fe-platform.xhscdn.com", "picasso-static.xiaohongshu.com",
    "sns-img-qc.xhscdn.com", "live.xhscdn.com", "fe-static.xhscdn.com",
    "media.xhscdn.com", "xhslink.com",
)


def stash_rules() -> list[str]:
    text = OVERRIDE.read_text(encoding="utf-8").split("\nhttp:", 1)[0]
    return re.findall(r"^  - '([^']+)'$", text, re.M)


def loon_rule_lines() -> list[str]:
    text = PLUGIN.read_text(encoding="utf-8")
    sec = re.search(r"^\[Rule\]\n(.*?)\n\[", text, re.M | re.S).group(1)
    return [l.strip() for l in sec.splitlines() if l.strip() and not l.startswith("#")]


def hit(rule: str, host: str) -> bool:
    parts = rule.split(",")
    if parts[0] not in ("DOMAIN", "DOMAIN-SUFFIX"):
        return False
    if len(parts) < 3 or parts[2] != "REJECT":
        return False
    if parts[0] == "DOMAIN":
        return host == parts[1]
    return host == parts[1] or host.endswith("." + parts[1])


def rewrites() -> list[tuple[str, str]]:
    out = []
    for line in OVERRIDE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s*'(\^https[^ ]+) response-jq (.+)'\s*$", line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def run(prog: str, payload: Any) -> Any:
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload),
                       capture_output=True, text=True)
    assert r.returncode == 0, f"jq 编译失败: {r.stderr}\nprog={prog[:140]}"
    return json.loads(r.stdout)


def prog_for(rws, needle: str) -> str:
    needle = needle.replace("\\", "")
    hits = [p for u, p in rws if needle in u.replace("\\", "")]
    assert len(hits) == 1, f"{needle}: 命中 {len(hits)} 条"
    return hits[0]


def loon_rewrites() -> list[tuple[str, str]]:
    out = []
    for line in PLUGIN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$",
                     line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def check_loon_parity(rws) -> None:
    loon = loon_rewrites()
    assert len(loon) == len(rws), f"Stash {len(rws)} 条 vs Loon {len(loon)} 条"
    for (su, sp), (lu, lp) in zip(rws, loon):
        assert sp == lp, f"jq 不一致:\nStash={sp[:100]}\nLoon ={lp[:100]}"
        assert lu.replace("\\/", "/") == su, f"URL 正则不匹配: Stash={su} Loon={lu}"


def main() -> int:
    rs = stash_rules()
    assert len(rs) == 8, f"期望 8 条域名规则，实际 {len(rs)}"
    for r in rs:
        parts = r.split(",")
        assert len(parts) == 4, f"规则格式不对: {r}"
        assert parts[0] == "DOMAIN", f"不应出现整域通配规则: {r}"
        assert parts[2] == "REJECT" and parts[3] == "no-track", f"规则策略不对: {r}"

    for h, why in MUST_HIT.items():
        assert any(hit(r, h) for r in rs), f"没覆盖 {why}: {h}"
    for h in MUST_NOT_BLOCK:
        assert not any(hit(r, h) for r in rs), f"误拦业务域: {h}"

    src = OVERRIDE.read_text(encoding="utf-8")
    assert "  mitm:\n    - 'edith.xiaohongshu.com'\n    - 'rec.xiaohongshu.com'\n" in src, "MitM 应挂 edith + rec"
    assert "xiaohongshu.com'" not in src.split("http:", 1)[1].split("url-rewrite:", 1)[0].replace(
        "edith.xiaohongshu.com", "").replace("rec.xiaohongshu.com", ""), "MitM 不应挂整域 xiaohongshu.com"

    # url-rewrite：两条 reject-dict，只命中 ads 路径，不碰业务路径
    url_rw = re.findall(r"^    - '(\^https[^ ]+) - reject-dict'$", src, re.M)
    assert len(url_rw) == 2, f"期望 2 条 reject-dict，实际 {len(url_rw)}"
    assert any(re.compile(p).search("https://edith.xiaohongshu.com/api/sns/v1/ads/resource?x=1")
               for p in url_rw), "ads 资源路径没被 reject-dict 覆盖"
    assert any(re.compile(p).search(
        "https://edith.xiaohongshu.com/api/sns/v1/content/video/get_ads_info?note_id=1")
        for p in url_rw), "get_ads_info 没被 reject-dict 覆盖"
    for pat in url_rw:
        rx = re.compile(pat)
        for biz in ("https://edith.xiaohongshu.com/api/sns/v1/system_service/config",
                    "https://edith.xiaohongshu.com/api/sns/v1/feed",
                    "https://edith.xiaohongshu.com/api/sns/v1/ads/generalx",
                    "https://edith.xiaohongshu.com/api/sns/v1/ads/",
                    "https://edith.xiaohongshu.com/api/sns/v1/content/video/get_ads_info_x"):
            assert not rx.search(biz), f"reject-dict 误伤 {biz}"

    # 开屏决策：ads_groups / ads 的起止时间推到 2090，其余字段与元素原样
    rws = rewrites()
    assert len(rws) == 3, f"期望 3 条 body-rewrite，实际 {len(rws)}"
    for _, p in rws:
        run(p, {})
    got = run(prog_for(rws, "splash_config"), {"data": {"ads_groups": [
        {"start_time": 1, "end_time": 2, "ads": [{"start_time": 3, "end_time": 4}, None, "x"]},
        None, {}]}})
    g0 = got["data"]["ads_groups"][0]
    assert g0["start_time"] == 3818332800 and g0["end_time"] == 3818419199
    assert g0["ads"][0] == {"start_time": 3818332800, "end_time": 3818419199}
    assert g0["ads"][1:] == [None, "x"]
    assert got["data"]["ads_groups"][1] is None
    assert run(prog_for(rws, "splash_config"), {"data": {"x": 1}}) == {"data": {"x": 1}}

    # 整体配置：只删 data.splash，其它字段留
    got = run(prog_for(rws, "v1/system_service/config"),
              {"data": {"splash": {"ads": [1]}, "app_theme": {"a": 1}}})
    assert got == {"data": {"app_theme": {"a": 1}}}
    assert run(prog_for(rws, "v1/system_service/config"), {"data": "x"}) == {"data": "x"}

    # 首页信息流：只剔带 ads_info 的项；直播卡 / 带货卡 / 非对象元素原样
    got = run(prog_for(rws, "v6/homefeed"), {"data": [
        {"id": "ad", "ads_info": {"x": 1}}, {"id": "note"}, None, "x",
        {"id": "live", "model_type": "live_v2"}, {"id": "goods", "note_attributes": ["goods"]}]})
    assert [i.get("id") for i in got["data"] if isinstance(i, dict)] == ["note", "live", "goods"]
    assert None in got["data"] and "x" in got["data"]
    got = run(prog_for(rws, "v6/homefeed"), {"data": {"items": [
        {"id": "ad", "ads_info": 1}, {"id": "note"}], "cursor": "1"}})
    assert got["data"]["items"] == [{"id": "note"}] and got["data"]["cursor"] == "1"
    assert run(prog_for(rws, "v6/homefeed"), {"data": "x"}) == {"data": "x"}

    # Loon 侧：域名规则逐条一致（只差 no-track）、QUIC 降级、MitM 覆盖
    lr = loon_rule_lines()
    plain = [l for l in lr if l.startswith("DOMAIN,")]
    assert len(plain) == len(rs), f"Loon {len(plain)} 条域名规则 vs Stash {len(rs)}"
    for s, l in zip(rs, plain):
        assert l == s.replace(",no-track", ""), f"不一致: Stash={s} Loon={l}"
    assert any("PROTOCOL,QUIC" in l and "edith.xiaohongshu.com" in l for l in lr)
    assert any("DEST-PORT,443" in l for l in lr)
    assert "hostname = edith.xiaohongshu.com" in PLUGIN.read_text(encoding="utf-8")
    assert "reject-dict" in PLUGIN.read_text(encoding="utf-8")
    check_loon_parity(rws)

    print(f"xiaohongshu overrides ok ({len(rs)} domain rules, {len(rws)} jq rewrites, 2 reject-dict)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
