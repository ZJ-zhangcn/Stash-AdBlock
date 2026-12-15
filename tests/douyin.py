#!/usr/bin/env python3
"""抖音去广告：广告路径全命中、正文/直播/登录零误伤、双侧一致、feed jq 行为。

判据来自 App 自带 douyin_tnc.json（TTNet 调度配置）里 pattern_group 的
/api/ad/ 路径族，以及全量明文里 31 条 /api/ad/ 接口；feed 的 is_ads /
raw_ad_data 来自 41.5.0 脱壳版二进制字符串。
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "Douyin.stoverride"
PLUGIN = ROOT / "plugins" / "Douyin.lpx"

# tnc.json 的 dispatch 目标主机 + App 里出现的原始别名
API_HOSTS = ("api.amemv.com", "api3-core-c.amemv.com", "api3-normal-c.amemv.com",
             "api-eagle.amemv.com", "api.snssdk.com", "aweme.snssdk.com",
             "aweme-eagle.snssdk.com")

# App 明文里实际存在的 /api/ad/ 路径
AD_PATHS = ("/api/ad/v1/splash/stock/", "/api/ad/v16/splash/preload",
            "/api/ad/splash/stock/realtime/v14", "/api/ad/splash/stock/realtime/v15",
            "/api/ad/splash/aweme/v15/", "/api/ad/v1/slot/", "/api/ad/v1/long/video/",
            "/api/ad/v1/recall_ads/banner/", "/api/ad/v1/banner", "/api/ad/v1/comment",
            "/api/ad/v1/aggregate", "/api/ad/v1/adlink", "/api/ad/v1/inspire",
            "/api/ad/v1/live_cmm", "/api/ad/v1/attach/material", "/api/ad/v0/egg")

# 绝不能碰：推荐流 / 视频 / 直播 / 登录 / 消息 / 埋点 / 视频 CDN
BIZ_URLS = (
    "https://api3-core-c.amemv.com/aweme/v1/feed/",
    "https://api3-normal-c.amemv.com/aweme/v2/feed/",
    "https://api.amemv.com/aweme/v1/aweme/post/",
    "https://aweme.snssdk.com/aweme/v1/user/",
    "https://api3-normal-c.amemv.com/v1/message/send",
    "https://api3-normal-c.amemv.com/service/2/device_register/",
    "https://log.snssdk.com/service/2/log_settings/",
    "https://api3-core-c.amemv.com/webcast/room/live_room_id/",
    "https://v3-web.douyinvod.com/1/video.mp4",
    "https://p3-sign.douyinpic.com/obj/cover.jpg",
    "https://api3-core-c.amemv.com/passport/token/beat/v2/",
    "https://api.amemv.com/api/adx/v1/not-ad-prefix",
)

AD_URLS = [f"https://{h}{p}" for h in API_HOSTS for p in AD_PATHS[:5]] + [
    "https://ad.zijieapi.com/api/ad/v1/slot/?aid=1",
    "https://api-access.pangolin-sdk-toutiao.com/api/ad/union/sdk/get_ads",
    "https://sf3-fe-tos.pglstatp-toutiao.com/obj/ad-pattern/renderer",
    "https://p3-be-pack-sign.pglstatp-toutiao.com/img/ad.union.api",
    "https://sf3-be-pack.pglstatp-toutiao.com/ad/toutiao.mp4",
]


def stash_rules() -> list[str]:
    body = STASH.read_text(encoding="utf-8").split("\nrules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def loon_rules() -> list[str]:
    return [l.strip() for l in PLUGIN.read_text(encoding="utf-8").splitlines()
            if l.strip().startswith(("DOMAIN,", "URL-REGEX,"))]


def hit(rule: str, url: str) -> bool:
    kind = rule.split(",")[0]
    pattern = rule.split(",")[1]
    host = re.sub(r"^https?://", "", url).split("/")[0]
    if kind == "DOMAIN":
        return host == pattern
    if kind == "DOMAIN-SUFFIX":
        return host == pattern or host.endswith("." + pattern)
    if kind == "DOMAIN-KEYWORD":
        return pattern in host
    if kind == "URL-REGEX":
        # 仓库里 URL-REGEX 一律写\/双反斜杠，归一后编译
        return re.search(pattern.replace("\\/", "/").replace("\\\\", "\\"), url) is not None
    raise AssertionError(f"未处理的规则类型 {kind}")


def stash_rewrites() -> list[tuple[str, str]]:
    out = []
    for line in STASH.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*- '(\^https[^ ]+) response-jq (.+)'$", line)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def loon_rewrites() -> list[tuple[str, str]]:
    """Loon [Rewrite] 里的 response.json.jq 行：(url 正则, jq)。"""
    out = []
    for line in PLUGIN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$",
                     line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def run_jq(prog: str, payload: Any) -> Any:
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload),
                       capture_output=True, text=True)
    assert r.returncode == 0, f"jq 失败: {r.stderr[:200]}"
    return json.loads(r.stdout)


# feed 改写要命中的主机 / 路径
FEED_URLS = (
    "https://api3-core-c.amemv.com/aweme/v2/feed/?cursor=0&count=6",
    "https://api3-normal-c.amemv.com/aweme/v1/feed/",
    "https://api.amemv.com/aweme/v1/feed/related_detail/",
    "https://api-eagle.amemv.com/aweme/v2/feed/",
    "https://aweme.snssdk.com/aweme/v2/feed/",
    "https://aweme-eagle.snssdk.com/aweme/v1/feed/related_detail/",
    "https://api.snssdk.com/aweme/v2/feed/",
)
# 不该被 feed 改写命中的
FEED_SAFE = (
    "https://api3-core-c.amemv.com/aweme/v1/aweme/post/",
    "https://api3-core-c.amemv.com/aweme/v1/comment/list/",
    "https://api3-core-c.amemv.com/aweme/v1/search/item/",
    "https://api.amemv.com/aweme/v1/user/profile/self/",
)


def main() -> int:
    rs = stash_rules()
    assert len(rs) == 7, f"期望 7 条规则，实际 {len(rs)}"
    assert "DOMAIN,ad.zijieapi.com,REJECT" in "".join(rs), "广告网关应整域拦"

    for u in AD_URLS:
        assert any(hit(r, u) for r in rs), f"漏了广告请求: {u}"
    for u in BIZ_URLS:
        assert not any(hit(r, u) for r in rs), f"误伤正文/功能: {u}"

    # MitM 必须覆盖到承载 /api/ad/ 的那组主机，否则路径规则不生效
    mitm = STASH.read_text(encoding="utf-8").split("mitm:", 1)[1]
    for h in API_HOSTS + ("ad.zijieapi.com",):
        assert f"'{h}'" in mitm, f"MitM 漏了 {h}"

    # Loon 侧等价：同样的样本域两边都要一致
    lp = loon_rules()
    assert len(lp) == 7, f"Loon 规则数 {len(lp)} != 7"
    assert all("," not in r.split(",", 2)[-1] for r in lp), "Loon 尾部不能有多余逗号"
    assert "no-track" not in "".join(lp), "Loon 不支持 no-track"
    for u in AD_URLS:
        assert any(hit(r.replace("\\/", "/").replace("\\\\", "\\"), u) for r in lp), \
            f"Loon 漏了广告请求: {u}"
    for u in BIZ_URLS:
        assert not any(hit(r.replace("\\/", "/").replace("\\\\", "\\"), u) for r in lp), \
            f"Loon 误伤: {u}"

    # 关键反向断言：QUIC / frontier / 埋点 都不能出现在规则里（上游 wool 在拦，这里刻意不拦）
    allrules = "".join(rs) + "".join(lp)
    for bad in ("quic", "frontier", "log.snssdk.com", "mon.", "amemv.com,REJECT"):
        assert bad not in allrules, f"不该出现的规则片段: {bad}"

    # ---- 信息流混排广告：body-rewrite、双侧一致、jq 行为 ----
    rws = stash_rewrites()
    assert len(rws) == 1, f"期望 1 条 body-rewrite，实际 {len(rws)}"
    lrw = loon_rewrites()
    assert len(lrw) == 1, f"Loon 期望 1 条 feed rewrite，实际 {len(lrw)}"
    (su, sp), (lu, lp_) = rws[0], lrw[0]
    assert sp == lp_, "Stash / Loon 的 feed jq 不一致"
    assert lu.replace("\\/", "/") == su, f"feed URL 正则不一致: {lu[:80]}"
    feed_re = re.compile(su)
    for u in FEED_URLS:
        assert feed_re.search(u), f"feed 正则未命中: {u}"
    for u in FEED_SAFE:
        assert not feed_re.search(u), f"feed 正则误命中: {u}"

    # 删 is_ads 为真 / raw_ad_data 非空的条目；正常条目与 has_more 保留
    got = run_jq(sp, {"status_code": 0, "has_more": 1, "aweme_list": [
        {"aweme_id": "1", "is_ads": False},
        {"aweme_id": "2", "is_ads": True},
        {"aweme_id": "3", "raw_ad_data": " {\"system_origin\": 1} "},
        {"aweme_id": "4", "raw_ad_data": "  "},
        {"aweme_id": "5"},
        {"aweme_id": "6", "is_ads": True},
    ]})
    assert [x.get("aweme_id") for x in got["aweme_list"]] == ["1", "4", "5"], got["aweme_list"]
    assert got["has_more"] == 1 and got["status_code"] == 0

    # aweme_details 同样处理（相关推荐）
    got = run_jq(sp, {"aweme_details": [{"aweme_id": "a", "is_ads": True}, {"aweme_id": "b"}]})
    assert got["aweme_details"] == [{"aweme_id": "b"}]

    # 无列表 / 类型不对：原样放行
    for payload in ({}, {"aweme_list": None}, {"aweme_list": "x"}, {"aweme_list": [None, 1, "s"]}):
        assert run_jq(sp, payload) == payload

    # Loon 侧：7 个 feed 主机都要有 QUIC / 非 HTTPS 443 降级
    lpx = PLUGIN.read_text(encoding="utf-8")
    for h in API_HOSTS:
        assert f"AND,((DOMAIN,{h}),(PROTOCOL,QUIC)),REJECT" in lpx, f"Loon 缺 QUIC 降级: {h}"
        assert f"AND,((DOMAIN,{h}),(DEST-PORT,443),(NOT,((PROTOCOL,HTTPS)))),REJECT" in lpx, \
            f"Loon 缺 443 降级: {h}"

    print(f"douyin overrides ok ({len(rs)} rules, {len(AD_URLS)} ad urls blocked, "
          f"{len(BIZ_URLS)} biz urls intact, {len(rws)} feed rewrite)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
