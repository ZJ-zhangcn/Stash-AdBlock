#!/usr/bin/env python3
"""得物规则：6.6.5 冷启动已确认广告接口与响应结构摘要；body 未落盘，jq 边界用夹具验证。
python3 tests/dewu.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Dewu.stoverride"
PLUGIN = ROOT / "plugins" / "Dewu.lpx"

# 合并规则里列到的广告接口 + advertisement 前缀
AD_URLS = [
    "https://app.dewu.com/api/v1/app/advertisement/adv/openScreenAdv/check?x=1",
    "https://app.dewu.com/api/v1/app/advertisement/adv/launch/preloadLaunchScreenAdv",
    "https://app.dewu.com/api/v1/app/advertisement/adv/getHomePopAdv?tab=1",
    "https://app.dewu.com/api/v1/app/adv/getOrderConfirmPopAdv",
    "https://app.dewu.com/api/v1/app/nine-tails/home/adv/layer",
    "https://app.dewu.com/api/v1/app/aggregate/biz/infoAndPaySuccessBannerAdv",
    "https://app.dewu.com/v1/reply/pop-banner",
    "https://app.dewu.com/hacking-newbie/v1/adv/moc/popups",
    "https://app.dewu.com/hacking-newbie/v1/common/home/new-activate/adv/layer",
    "https://app.dewu.com/hacking-newbie/v1/app/coupon/module?x=1",
    "https://app.dewu.com/hacking-activity/v1/landing-page/adv-bar",
    "https://app.dewu.com/api/v1/app/search/lexicon/v3/background_words?x=1",
    "https://app.dewu.com/api/v1/app/search/lexicon/v1/rank_words?x=1",
    "https://app.dewu.com/sns-rec/v1/search/hotword-list?x=1",
    "https://app.dewu.com/sns-rec/v1/search/word-skip/new-list?x=1",
    "https://app.dewu.com/api/v1/app/userConfig-biz/popUpWindowApi/queryPopUpWindows",
    "https://app.dewu.com/hacking-growth-app/v1/common/pop/all-config",
    "https://app.dewu.com/sns-act/v1/h5/slidebar/home",
    "https://app.dewu.com/api/v1/app/index/ice/flow/general-mix-feed?x=1",
    "https://app.dewu.com/sns-rec/v1/recommend/all/feed?x=1",
]

# 不该被合并规则命中的正常接口
AD_URLS_SAFE = [
    "https://app.dewu.com/api/v1/app/index/ice/shopping/fusion-module",
    "https://app.dewu.com/api/v1/app/order-core/order/orderBuyerCoreQueryUnitApi/buyerOrderListNoticeList",
]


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
    # 两边都去掉正则转义再比，调用处可以照抄插件里的写法
    needle = needle.replace("\\", "")
    hits = [p for u, p in rws if needle in u.replace("\\", "")]
    assert len(hits) == 1, f"{needle}: 命中 {len(hits)} 条"
    return hits[0]


def loon_rewrites() -> list[tuple[str, str]]:
    """从 Loon 插件取 (url 正则, jq 程序)。jq 在反引号里，不转义。"""
    out = []
    for line in PLUGIN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$",
                     line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def check_loon_parity(rws) -> None:
    """Loon 每条 jq 必须与 Stash 逐字节相同，URL 正则语义等价（只差 / 的转义）。"""
    loon = loon_rewrites()
    assert len(loon) == len(rws), f"Stash {len(rws)} 条 vs Loon {len(loon)} 条"
    for (su, sp), (lu, lp) in zip(rws, loon):
        assert sp == lp, f"jq 不一致:\nStash={sp[:100]}\nLoon ={lp[:100]}"
        assert lu.replace("\\/", "/") == su, f"URL 正则不匹配: Stash={su} Loon={lu}"


def main() -> int:
    rws = rewrites()
    assert len(rws) == 11, f"期望 11 条 body-rewrite，实际 {len(rws)}"
    for _, p in rws:
        run(p, {})

    # 0. 规则 / MitM / Loon 侧 QUIC 降级
    text = OVERRIDE.read_text(encoding="utf-8")
    assert "DOMAIN,ad-tracking.dewu.com,REJECT,no-track" in text
    assert "    - 'app.dewu.com'" in text
    plugin_text = PLUGIN.read_text(encoding="utf-8")
    assert "hostname = app.dewu.com" in plugin_text
    assert "PROTOCOL,QUIC" in plugin_text and "DEST-PORT,443" in plugin_text

    # 1. 合并规则的 URL 正则：13 条广告接口都命中，2 条正常接口不命中
    for u in AD_URLS:
        assert any(re.compile(pattern).search(u) for pattern, _ in rws), f"未命中: {u}"
    blank_re = re.compile(rws[0][0])
    for u in AD_URLS_SAFE:
        assert not blank_re.search(u), f"误命中: {u}"

    # 2. 纯广告接口：对象 data 清成 {}，数组 data 清成 []，外层 code 保留，非预期类型不动
    blank = rws[0][1]
    got = run(blank, {"code": 0, "msg": "ok",
                      "data": {"dailyLaunchScreenAdvList": [{"advId": 1}],
                               "quotaLaunchScreenAdvList": [{"advId": 2}]}})
    assert got["data"] == {} and got["code"] == 0 and got["msg"] == "ok"
    assert run(blank, {"code": 0, "data": [{"hotWord": "x"}]})["data"] == []
    assert run(blank, {"code": 0, "data": "x"}) == {"code": 0, "data": "x"}
    assert run(blank, {"code": 0}) == {"code": 0}

    # 2b. 信息流只剔显式广告标记，正常卡片与缺字段卡片保留。
    feed = prog_for(rws, "general-mix-feed")
    got = run(feed, {"data": {"sections": [
        {"isAdv": True, "id": 1},
        {"isAdv": False, "id": 2},
        {"advVo": {"id": 3}},
        {"id": 4},
    ]}})
    assert [x["id"] for x in got["data"]["sections"]] == [2, 4]

    # 3. 我的页：去掉 creatorCenter/merchant/discountCoupon/toolBox，钱包只留四项，
    #    order 清空 cards、leadTools 去 carouselArea，其它模块保留
    got = run(prog_for(rws, "me/user-index"), {"data": {"modules": [
        {"key": "creatorCenter"},
        {"key": "toolBox"},
        {"key": "merchant"},
        {"key": "discountCoupon"},
        {"key": "wallet", "data": {"menus": [
            {"key": "coupon"}, {"key": "balance"}, {"key": "activity"}]}},
        {"key": "order", "data": {"cards": [1, 2]}},
        {"key": "leadTools", "data": {"menus": [
            {"ext": {"carouselArea": {}, "k": 1}}, {"ext": {"carouselArea": {}}}]}},
        {"key": "orders"},
        None,
        "x",
    ]}})
    mods = got["data"]["modules"]
    assert [m.get("key") if isinstance(m, dict) else m for m in mods] == [
        "wallet", "order", "leadTools", "orders", None, "x"]
    assert mods[1]["data"]["cards"] == []
    assert mods[2]["data"]["menus"] == [{"ext": {"k": 1}}, {}]
    assert [m["key"] for m in mods[0]["data"]["menus"]] == ["coupon", "balance"]

    # 4. 钱包页：moduleInfoDTO 只留 assetModule，moduleNames / groupNames 收敛
    got = run(prog_for(rws, "wallet/page/entrance"), {"data": {
        "groupInfoDTOS": [{"moduleInfoDTO": {"assetModule": {"amount": 1}, "other": 2}}],
        "moduleNames": ["assetModule", "other"],
        "groupNames": ["MAIN", "X", "ASYNC_GOODS_FEEDS"],
    }})
    d = got["data"]
    assert d["groupInfoDTOS"][0]["moduleInfoDTO"] == {"assetModule": {"amount": 1}}
    assert d["moduleNames"] == ["assetModule"]
    assert d["groupNames"] == ["MAIN", "ASYNC_GOODS_FEEDS"]

    # 5. 发现页：入口只留「消息中心」，其余 group 原样
    got = run(prog_for(rws, "discovery/index"), {"data": {"groups": [
        {"items": [{"title": "消息中心"}, {"title": "活动"}]},
        {"items": "x"},
        {},
    ]}})
    g = got["data"]["groups"]
    assert g[0]["items"] == [{"title": "消息中心"}]
    assert g[1] == {"items": "x"} and g[2] == {}

    # 5b. 杏九上游并入的端点
    got = run(prog_for(rws, "purchase-tab/list"), {"data": [{"tabType": 1}, {"tabType": 2}, "x"]})
    assert got["data"] == [{"tabType": 2}, "x"]

    got = run(prog_for(rws, "sns-rec/v1/du-tab"), {"data": {
        "second": [{"cId": "tagChanllenge"}, {"cId": "ok", "name": "关注"},
                   {"name": "运营频道"}, {"cType": 2}, "s"],
        "secondMoreV2": [{"cId": "tab_video_new"}]}})
    assert got["data"]["second"] == [{"cId": "ok", "name": "关注"}, "s"]
    assert got["data"]["secondMoreV2"] == []

    got = run(prog_for(rws, "search/content-tabs"), {"data": {"tabList": [1, 2], "x": 1}})
    assert got["data"] == {"tabList": [], "x": 1}

    lex = [p for u, p in rws if u.endswith("lexicon/v1/")]
    assert len(lex) == 1
    got = run(lex[0], {"data": {"rankList": [1], "embedWords": [], "foo": [{"word": "a"}],
                                "bar": [{"x": 1}], "keep": 5}})
    assert got["data"] == {"foo": [], "bar": [{"x": 1}], "keep": 5}

    got = run(prog_for(rws, "sns-dp/v1/order/info-agg"), {"data": {"freeOrder": {}, "a": 1}})
    assert got["data"] == {"a": 1}

    got = run(prog_for(rws, "buyerOrderList/agg"), {"data": {"orderList": [{
        "commonNoteList": [{"recommendProductInfo": {}, "id": 1}, {"type": 10, "id": 2},
                           {"text": "为你推荐", "id": 3}, {"id": 4}],
        "smallFootmark": 1, "sub": {"noteDesc": "x", "keep": 1}}]}})
    o = got["data"]["orderList"][0]
    assert o["commonNoteList"] == [{"id": 4}]
    assert o["sub"] == {"keep": 1} and "smallFootmark" not in o

    # 6. 缺字段 / 非预期类型：原样返回或安全跳过，绝不抛错
    for _, p in rws:
        for payload in ({}, {"data": []}, {"data": None}, {"data": {"x": 1}},
                        {"data": {"modules": None, "groups": "x", "groupInfoDTOS": 5}},
                        {"data": {"modules": [None, 5, "x"], "groups": [None]}}):
            run(p, payload)

    check_loon_parity(rws)

    print(f"dewu overrides ok ({len(rws)} rewrites)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
