#!/usr/bin/env python3
"""抖音去广告：广告路径全命中、正文/直播/登录零误伤、双侧一致。

判据来自 App 自带 douyin_tnc.json（TTNet 调度配置）里 pattern_group 的
/api/ad/ 路径族，以及全量明文里 31 条 /api/ad/ 接口。
"""
import re
import sys
from pathlib import Path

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

    print(f"douyin overrides ok ({len(rs)} rules, {len(AD_URLS)} ad urls blocked, "
          f"{len(BIZ_URLS)} biz urls intact)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
