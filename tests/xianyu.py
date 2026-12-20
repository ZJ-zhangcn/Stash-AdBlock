#!/usr/bin/env python3
"""闲鱼规则：jq 能编译，且只删广告、不误删正常内容；缺字段时原样返回。

真实 mtop 响应拿不到（接口签名，脱机一律 FAIL_SYS_API_NOT_FOUNDED），
所以按本机 IPA 内置快照与实际字段名构造样本，验证逻辑而非响应结构。
python3 tests/xianyu.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Xianyu.stoverride"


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


PLUGIN = ROOT / "plugins" / "Xianyu.lpx"


def rules(text: str) -> list[str]:
    body = text.split("rules:", 1)[1].split("\nhttp:", 1)[0]
    return re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)


def hit(rule: str, url: str) -> bool:
    kind, target, *_ = rule.split(",")
    if kind == "URL-REGEX":
        return re.search(target, url) is not None
    host = urlsplit(url).hostname or ""
    if kind == "DOMAIN":
        return host == target
    if kind == "DOMAIN-SUFFIX":
        return host == target or host.endswith("." + target)
    raise AssertionError(f"unsupported rule: {rule}")


def loon_rules() -> list[str]:
    text = PLUGIN.read_text(encoding="utf-8")
    body = text.split("[Rule]", 1)[1].split("[Rewrite]", 1)[0]
    return [line.strip() for line in body.splitlines()
            if line.strip().startswith(("DOMAIN,", "URL-REGEX,"))]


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
    # 两条规则可能共用同一段 jq（如开屏两个接口都清空 data），所以按顺序配对比较
    for (su, sp), (lu, lp) in zip(rws, loon):
        assert sp == lp, f"jq 不一致:\nStash={sp[:100]}\nLoon ={lp[:100]}"
        su = re.sub(r"\$$", "", su).replace("\\/", "/")
        assert lu.replace("\\/", "/") == su, f"URL 正则不匹配: Stash={su} Loon={lu}"


def main() -> int:
    stash_text = OVERRIDE.read_text(encoding="utf-8")
    rs = rules(stash_text)
    assert len(rs) == 6, f"期望 6 条广告规则，实际 {len(rs)}: {rs}"
    must_hit = (
        "https://video-ad.sm.cn/creative.mp4",
        "https://mamasearchad.cloudvideocdn.taobao.com/ad/creative.mp4",
        "https://ad-api.adn-plus.com.cn/mb/sdk1/json?x=1",
        "https://sdk-adx.voiceads.cn/ad/sdk-s2s/load?x=1",
        "https://msdk.voiceads.cn/sdk/req?x=1",
        "https://ssp.iytcdn.com/union/sdk/ad?x=1",
        "https://pre-ssp.iytcdn.com/union/sdk/ad",
    )
    must_pass = (
        "https://ad-api.adn-plus.com.cn/mb/sdk1/json2?x=1",
        "https://ssp.iytcdn.com/reward/token",
        "https://pre-ssp.iytcdn.com/reward/valid",
        "https://sdk.beizi.biz/v2/api/sdk/log/p/f",
        "https://acs.m.goofish.com/gw/mtop.taobao.idlehome.home.nextfresh/",
    )
    for url in must_hit:
        assert any(hit(rule, url) for rule in rs), f"漏广告端点: {url}"
    for url in must_pass:
        assert not any(hit(rule, url) for rule in rs), f"误拦保留接口: {url}"

    lpx = PLUGIN.read_text(encoding="utf-8")
    loon = loon_rules()
    assert len(loon) == len(rs), f"Stash {len(rs)} 条 vs Loon {len(loon)} 条"
    expected_loon = [r.replace(",no-track", "").replace("/", "\\/") for r in rs]
    assert loon == expected_loon, f"规则双端不一致:\nStash={rs}\nLoon={loon}"
    for host in ("ad-api.adn-plus.com.cn", "sdk-adx.voiceads.cn", "msdk.voiceads.cn",
                 "pre-ssp.iytcdn.com", "ssp.iytcdn.com"):
        assert host in stash_text and host in lpx, f"MitM 缺少 {host}"

    rws = rewrites()
    assert len(rws) == 14, f"期望 14 条 body-rewrite，实际 {len(rws)}"
    for _, p in rws:
        run(p, {})

    # 1. 开屏：两个接口都清空 data
    for needle in ["idlecommerce\\.splash\\.ads", "idle\\.ad\\.expose"]:
        got = run(prog_for(rws, needle), {"data": {"ads": [{"img": "x"}], "interval": 3}})
        assert got["data"] == {}, got
    # async.ads 异步预取开屏同样清空 data
    got = run(prog_for(rws, "splash.async.ads"), {"data": {"ads": [{"img": "x"}], "interval": 3}})
    assert got["data"] == {}, got

    # 2. 策略位：只留发布球与闲鱼币入口氛围（2026-12-20 抓包），悬浮球等其它策略剔掉
    got = run(prog_for(rws, "user\\.strategy\\.list"),
              {"data": {"strategies": [{"type": "BIZ_PUBLISH_BALL", "id": 1},
                                       {"type": "BIZ_IDLE_COIN_ENTRANCE_2"},
                                       {"type": "BIZ_FLOAT_BALL"}, {"id": 2}],
                        "serverTime": 123}})
    assert [s.get("type") for s in got["data"]["strategies"]] == ["BIZ_PUBLISH_BALL", "BIZ_IDLE_COIN_ENTRANCE_2"]
    assert got["data"]["serverTime"] == 123

    # 3. 首页 nextfresh：轮播与 mamaAD 卡剔掉，普通商品卡留
    nextfresh = {"data": {"sections": [
        {"data": {"clickParam": {"args": {"cardType": "homeMultiBanner"}}}},
        {"data": {"clickParam": {"args": {"cardType": "mamaAD"}}}},
        {"data": {"clickParam": {"args": {"cardType": "item"}}}},
        {"data": {}},
        {"data": {"clickParam": {}}},
    ]}}
    got = run(prog_for(rws, "nextfresh"), nextfresh)
    secs = got["data"]["sections"]
    assert len(secs) == 3, secs  # item + 两个缺字段的
    assert secs[0]["data"]["clickParam"]["args"]["cardType"] == "item"

    # 4. widget.refresh.get：只留金刚区
    got = run(prog_for(rws, "widget\\.refresh\\.get"),
              {"data": {"homeTopList": [{"sectionType": "kingkongDo"},
                                        {"sectionType": "marketingBar"}]}})
    assert [x["sectionType"] for x in got["data"]["homeTopList"]] == ["kingkongDo"]

    # 5. community：只留两种正常卡
    got = run(prog_for(rws, "home\\.community"),
              {"data": {"feedsList": [
                  {"template": {"name": "idlefish_home_new_commodity_card"}},
                  {"template": {"name": "idlefish_home_new_content_card"}},
                  {"template": {"name": "idlefish_home_local_ad_banner_d3"}},
                  {"template": {}}]}})
    names = [x["template"]["name"] for x in got["data"]["feedsList"]]
    assert names == ["idlefish_home_new_commodity_card", "idlefish_home_new_content_card"]

    # 6. newitem.page：banner 与 mamaAD 剔掉
    got = run(prog_for(rws, "newitem\\.page"), {"data": {"sections": [
        {"data": {"clickParam": {"args": {"cardType": "banner"}}}},
        {"data": {"clickParam": {"args": {"cardType": "mamaAD"}}}},
        {"data": {"clickParam": {"args": {"cardType": "item"}}}}]}})
    assert len(got["data"]["sections"]) == 1

    # 7. 本地频道：只留 common 且非 ads
    got = run(prog_for(rws, "idle\\.local\\.home/"), {"data": {"sections": [
        {"template": {"cardEnum": ""}, "cardType": "common"},
        {"template": {"cardEnum": "ads"}, "cardType": "common"},
        {"template": {"cardEnum": ""}, "cardType": "special"}]}})
    assert len(got["data"]["sections"]) == 1

    # 8. 关注流：只留 cardType 2001 的正常动态卡
    got = run(prog_for(rws, "fun\\.follow\\.feed\\.list"), {"data": {"sections": [
        {"cardType": 2001}, {"cardType": 3002}, {}]}})
    assert [x.get("cardType") for x in got["data"]["sections"]] == [2001]

    # 9. 搜索：bizType=ad 剔掉，resultPrefixBar 删掉，正常商品留
    got = run(prog_for(rws, "idlemtopsearch\\.search/"), {"data": {
        "resultPrefixBar": {"x": 1},
        "resultList": [
            {"data": {"item": {"main": {"exContent": {
                "dislikeFeedback": {"clickParam": {"args": {"bizType": "ad"}}}}}}}},
            {"data": {"item": {"main": {"exContent": {
                "dislikeFeedback": {"clickParam": {"args": {"bizType": "item"}}}}}}}},
            {"data": {"item": {"main": {"exContent": {}}}}},
        ]}})
    assert len(got["data"]["resultList"]) == 2, got["data"]["resultList"]
    assert "resultPrefixBar" not in got["data"]

    # 10. 搜索发现：MarketHotSpot 剔掉
    got = run(prog_for(rws, "search\\.discover"), {"data": {"resultList": [
        {"type": "MarketHotSpot"}, {"type": "Item"}]}})
    assert [x["type"] for x in got["data"]["resultList"]] == ["Item"]

    # 11. 搜索激活态：只删 hotwords，卡片保留
    got = run(prog_for(rws, "item\\.search\\.activate"), {"data": {"cardList": [
        {"cardData": {"hotwords": ["a"], "items": [1]}},
        {"cardData": {"items": [2]}},
        {"title": "无 cardData"}]}})
    cl = got["data"]["cardList"]
    assert cl[0]["cardData"] == {"items": [1]}
    assert cl[1]["cardData"] == {"items": [2]}
    assert cl[2] == {"title": "无 cardData"}

    # 12. 首页顶部 Tab：只清 titleImage 的配图字段，Tab 本身与其余字段保留
    got = run(prog_for(rws, "home\\.circle\\.list"), {"data": {"circleList": [
        {"tabId": "a", "title": "推荐",
         "showInfo": {"titleImage": {"url": "https://x/1.png", "lightUrl": "https://x/2.png",
                                     "width": 60, "height": 30}}},
        {"tabId": "b", "title": "文玩", "showInfo": {"titleImage": {"url": "", "darkUrl": "keep"}}},
        {"tabId": "c", "title": "无图"}]}})
    cl = got["data"]["circleList"]
    assert len(cl) == 3, cl
    assert cl[0]["showInfo"]["titleImage"] == {}          # 配图字段全清
    assert cl[0]["tabId"] == "a" and cl[0]["title"] == "推荐"  # Tab 本身留着
    assert cl[1]["showInfo"]["titleImage"] == {"darkUrl": "keep"}  # 非配图字段不碰
    assert cl[2] == {"tabId": "c", "title": "无图"}

    # 13. 缺字段 / 非预期类型：原样返回或安全跳过，绝不抛错
    for _, p in rws:
        for payload in ({}, {"data": []}, {"data": None}, {"data": {"x": 1}},
                        {"data": {"sections": None, "resultList": "x"}}):
            run(p, payload)

    # 13. Loon 插件与 Stash 版逐字节一致
    check_loon_parity(rws)

    print("xianyu overrides ok (6 ad routes, 14 body-rewrites, parity)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
