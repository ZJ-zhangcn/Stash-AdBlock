#!/usr/bin/env python3
"""盒马规则：jq 能编译、删对该删的、缺字段原样返回；双侧 jq 逐字节一致。

真实 mtop 响应拿不到（接口签名，脱机一律 FAIL_SYS_API_NOT_FOUNDED），
样本按可莉 MrHema / 杏九 Freshippo 两份上游用到的字段构造，验证逻辑而非响应结构。
python3 tests/hema.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Hema.stoverride"
PLUGIN = ROOT / "plugins" / "Hema.lpx"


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
    assert len(rws) == 10, f"期望 10 条 body-rewrite，实际 {len(rws)}"
    core = [(u, p) for u, p in rws if "def prune(" not in p]
    prune = [p for u, p in rws if "def prune(" in p]
    assert len(core) == 9 and len(prune) == 1
    prune = prune[0]
    for _, p in rws:
        run(p, {})

    # 0. 开屏视频两条域名还在，且 Loon 有 QUIC / 非 HTTPS 443 降级
    stash_rules = re.findall(r"^  - '([^']+)'$",
                            OVERRIDE.read_text(encoding="utf-8").split("\nhttp:", 1)[0], re.M)
    assert "DOMAIN,cloud.video.taobao.com,REJECT,no-track" in stash_rules
    assert "DOMAIN,video-zb.cloudvideocdn.taobao.com,REJECT,no-track" in stash_rules
    plugin_text = PLUGIN.read_text(encoding="utf-8")
    assert "PROTOCOL,QUIC" in plugin_text and "DEST-PORT,443" in plugin_text
    assert "hostname = acs-m.freshippo.com" in plugin_text

    # 1. 开屏（pageType 70）：scenes 清空 + hasMore / defaultFirstFeeds.hasMore 置 "false"
    #    （只剔 bizCode 命中的场景、hasMore 仍 true 时真机会把开屏拿回来）
    got = run(prog_for(core, "querysinglepage"), {"data": {"pageType": "70", "hasMore": "true",
        "defaultFirstFeeds": {"hasMore": "true", "scenes": [1]}, "scenes": [
        {"bizCode": "poweron_ad"}, None, {"bizCode": "three_row_circle"}]}})
    assert got["data"]["scenes"] == []
    assert got["data"]["hasMore"] == "false"
    assert got["data"]["defaultFirstFeeds"] == {"hasMore": "false", "scenes": [1]}
    # pageName 含「开机屏」也按开屏处理
    got = run(prog_for(core, "querysinglepage"), {"data": {"pageName": "开机屏", "scenes": [{"bizCode": "x"}]}})
    assert got["data"]["scenes"] == [] and got["data"]["hasMore"] == "false"
    # 其它 pageType：只剔开屏 bizCode 的场景，null / 非对象元素原样留（不许因 .bizCode 抛错）
    got = run(prog_for(core, "querysinglepage"), {"data": {"pageType": "1", "scenes": [
        {"bizCode": "poweron_ad"}, {"bizCode": "k"}, None, "x"]}})
    assert got["data"]["scenes"] == [{"bizCode": "k"}, None, "x"]

    # 1b. 门店页（pageType 216）：只留三个 shop_walk_* 场景
    got = run(prog_for(core, "querysinglepage"), {"data": {"pageType": "216", "scenes": [
        {"bizCode": "shop_walk_top_picture"}, {"bizCode": "shop_walk_shop_util"},
        {"bizCode": "three_row_circle"}, {}]}})
    assert [s.get("bizCode") for s in got["data"]["scenes"]] == [
        "shop_walk_top_picture", "shop_walk_shop_util"]

    # 2. 首页 pageType 1：留顶部 tab（index_8_tab）+ 金刚区（three_row_circle）；别的 pageType 不动
    got = run(prog_for(core, "queryindexpage"), {"data": {"pageType": "1", "scenes": [
        {"bizCode": "index_8_tab"}, {"bizCode": "big_wind_1_4"},
        {"bizCode": "three_row_circle"}, {"bizCode": "new_user_zone"}, {}]}})
    assert [s.get("bizCode") for s in got["data"]["scenes"]] == ["index_8_tab", "three_row_circle"]
    got = run(prog_for(core, "queryindexpage"),
              {"data": {"pageType": "2", "scenes": [{"bizCode": "x"}]}})
    assert got["data"]["scenes"] == [{"bizCode": "x"}]

    # 3. 底部瀑布流：pageType 5 留 100028（瀑布流）+ 100037（热卖榜榜单卡）；购物车 / 我的 整段清空
    got = run(prog_for(core, "querytabfeedstream"), {"data": {"pageType": "5", "pageName": "首页",
                                                           "scenes": [{"sceneType": "100028"},
                                                                      {"sceneType": "100004"},
                                                                      {"sceneType": "100037"},
                                                                      {"sceneType": "100029"}]}})
    assert [s["sceneType"] for s in got["data"]["scenes"]] == ["100028", "100037"]
    for page in ("购物车", "我的"):
        got = run(prog_for(core, "querytabfeedstream"),
                  {"data": {"pageType": "5", "pageName": page, "scenes": [{"sceneType": "100028"}]}})
        assert got["data"]["scenes"] == [], page

    # 4. 新版频道页 pageType 216：只留 shop_walk_*
    got = run(prog_for(core, "query[Cc]hannelpage"), {"data": {"pageType": "216", "scenes": [
        {"bizCode": "shop_walk_bistro"}, {"bizCode": "banner_ad"}]}})
    assert [s["bizCode"] for s in got["data"]["scenes"]] == ["shop_walk_bistro"]

    # 5. 我的页：只留 6 个 sceneType（字符串 / 数字都认）
    got = run(prog_for(core, "querymypage"), {"data": {"scenes": [
        {"sceneType": "400029"}, {"sceneType": 400005}, {"sceneType": "400015"},
        {"sceneType": "999"}, {}]}})
    assert [s.get("sceneType") for s in got["data"]["scenes"]] == ["400029", 400005, "400015"]

    # 6. 新版频道瀑布流：scenes 清空
    got = run(prog_for(core, "querychannelfeedstream"),
              {"data": {"scenes": [{"sceneType": "1"}, {"sceneType": "2"}]}})
    assert got["data"]["scenes"] == []

    # 7. 无店 banner：banners 清空 + 两个无数据标记；缺 model 原样
    got = run(prog_for(core, "querynoshopbanner"),
              {"data": {"model": {"banners": [{"id": 1}]}, "empty": "false"}})
    assert got["data"]["model"]["banners"] == []
    assert got["data"]["empty"] == "true" and got["data"]["successAndHasData"] == "false"
    got = run(prog_for(core, "querynoshopbanner"), {"data": {"x": 1}})
    assert got == {"data": {"x": 1}}

    # 8. 底栏 Tab：只留 HOME / CLASSIFY / CART / MY，其余运营 tab 剔掉；缺字段不动
    got = run(prog_for(core, "shopdecideapi"), {"data": {"groupList": [
        {"ext": {"tabConfig": {"normalTabList": [{"code": "HOME"}, {"code": "PROMO"}, {"code": "CART"}],
                               "normalTabListB": [{"code": "MY"}, {"code": "X"}]}}},
        {"ext": {}}, {}]}})
    tc = got["data"]["groupList"][0]["ext"]["tabConfig"]
    assert [t["code"] for t in tc["normalTabList"]] == ["HOME", "CART"]
    assert [t["code"] for t in tc["normalTabListB"]] == ["MY"]
    assert got["data"]["groupList"][1] == {"ext": {}}

    # 9. 搜索页：title 命中的场景 / 子项删掉，正常场景留；无 title 的不动
    got = run(prog_for(core, "querysearchpage"), {"data": {"scenes": [
        {"title": "搜索热榜", "items": [{"title": "x"}]},
        {"title": "正常场景", "items": [{"title": "广告"}, {"title": "商品"}]},
        {"items": []}]}})
    sc = got["data"]["scenes"]
    assert [s.get("title") for s in sc] == ["正常场景", None]
    assert sc[0]["items"] == [{"title": "商品"}]

    # 9b. 通用 prune（杏九上游）：营销 title / 会员中心模块 / 省钱卡 / bottom_feed_stream(3) 全剔，
    #     subScenes 同步处理，null / 非对象元素原样留。
    got = run(prune, {"data": {"scenes": [
        {"title": "会员中心入口", "id": 1},
        {"title": "常用工具栏", "id": 2},
        {"title": "省钱卡入口", "id": 3},
        {"title": "今日疯抢", "id": 4},
        {"title": "正常场景", "id": 5, "subScenes": [{"title": "广告"}, {"title": "商品"}]},
        {"bizCode": "money_saving_card_entrance", "id": 6},
        {"content": [{"moduleCode": "xinhuiyuan_abc"}], "id": 7},
        {"content": [{"resourceSchemaCode": "vipCenterInTemplate"}], "id": 8},
        {"bizCode": "bottom_feed_stream", "content": [{"feedStreamType": "3"}], "id": 9},
        {"bizCode": "bottom_feed_stream", "content": [{"feedStreamType": "1"}], "id": 10},
        None, "s", 5]}})
    sc = got["data"]["scenes"]
    assert [x.get("id") if isinstance(x, dict) else x for x in sc] == [5, 10, None, "s", 5]
    assert sc[0]["subScenes"] == [{"title": "商品"}]

    # 10. 缺字段 / 非预期类型：原样返回或安全跳过，绝不抛错
    for _, p in rws:
        for payload in ({}, {"data": []}, {"data": None}, {"data": {"x": 1}},
                        {"data": {"scenes": [None, "x", 5], "pageType": "1", "pageName": "购物车"}},
                        {"data": {"scenes": None, "pageName": 5}},
                        {"data": {"scenes": [None], "pageType": "216"}},
                        {"data": {"groupList": "x", "model": "x"}}):
            run(p, payload)

    check_loon_parity(rws)

    print(f"hema overrides ok ({len(rws)} rewrites)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
