#!/usr/bin/env python3
"""回放 B 站 feed / splash 的响应形状，确认两条 response-jq 只删广告、其他字段不动。

python3 tests/bilibili.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Bilibili.stoverride"

REAL_ITEM = {
    "card_type": "small_cover_v2", "card_goto": "av", "goto": "av",
    "param": "117724097284642", "title": "新三国up锐评老三国31：我就说老罗数学不好吧",
    "cover": "http://i1.hdslb.com/bfs/archive/3bae3969f5ba18dc98db84430f4b6e7c005f887e.jpg",
    "args": {"up_id": 8878219, "up_name": "吃蛋挞的折棒", "tid": 7781, "aid": 117724097284642},
    "idx": 1,
}
AD_ITEMS = [
    {"card_type": "cm_v2", "card_goto": "ad_web_s", "goto": "ad", "idx": 2,
     "args": {"ad_info": {"creative_id": 1, "card_type": 1}}},
    {"card_type": "small_cover_v2", "card_goto": "ad_av", "goto": "ad", "idx": 3,
     "args": {"cm_info": {"ad_id": 2}}},
]

# 2026-12-08 登录态实测 /x/resource/show/tab/v2 的 data.bottom 原样（只保留判断所需字段）
REAL_BOTTOM = [
    {"id": 177, "name": "首页", "uri": "bilibili://pegasus/home", "pos": 1},
    {"id": 179, "name": "关注", "uri": "bilibili://pgc/follow", "pos": 2},
    {"id": 670, "name": "发布", "tab_id": "publish", "pos": 3,
     "dialog_items": [{"id": 617, "name": "开直播"}]},
    {"id": 3609, "name": "会员购", "uri": "bilibili://mall/home", "pos": 4},
    {"id": 181, "name": "我的", "uri": "bilibili://root?bottom_tab_id=我的Bottom", "pos": 5},
]

# 2026-12-08 登录态实测 /x/v2/feed/index/story 的 items[0] 原样（只保留判断所需字段）
REAL_STORY = {
    "goto": "vertical_av", "card_goto": "vertical_av",
    "bvid": "BV14WpF6TEDA", "param": "117392982283670",
    "title": "突然想起来自己还有个B站◉‿◉", "idx": 1,
    "uri": "bilibili://story/117392982283670?cid=42508552250",
    "cover": "http://i2.hdslb.com/bfs/archive/7ce8c8ae802199c542fd11a75f643df72c516075.jpg",
}

# 两条规则必须互不串扰：story 的正则不能命中 feed，feed 的正则也不能命中 story
def url_matches(pattern: str, url: str) -> bool:
    return re.search(pattern, url) is not None


def programs() -> dict[str, str]:
    """从覆写文件里取出每条 body-rewrite 的 pattern 和 jq 程序，测试跟着文件走。"""
    out = {}
    for line in OVERRIDE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("- '"):
            continue
        m = re.match(r"^- '(.*?) response-jq (.+)'$", s)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def run(prog: str, payload: dict) -> dict:
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def main() -> int:
    if not shutil.which("jq"):
        print("jq not installed, skipped")
        return 0
    progs = programs()

    def pick(*needles: str) -> tuple[str, str]:
        """按 URL 片段找 (pattern, jq 程序)；story 必须先于 feed 判断，否则会被子串吃掉。"""
        for pat, prog in progs.items():
            if all(n in pat for n in needles):
                return pat, prog
        raise AssertionError(f"missing body-rewrite {needles} in {OVERRIDE.name}: {list(progs)}")

    feed_pat, feed = pick("/feed/index", )
    story_pat, story = pick("/feed/index/story")
    splash = pick("/splash/")[1]
    tab = pick("/show/tab")[1]
    tab_pat = pick("/show/tab")[0]
    assert url_matches(feed_pat, "https://app.bilibili.com/x/v2/feed/index?build=1")
    assert not url_matches(feed_pat, "https://app.bilibili.com/x/v2/feed/index/story?build=1")
    assert url_matches(story_pat, "https://app.bilibili.com/x/v2/feed/index/story?build=1")
    assert not url_matches(story_pat, "https://app.bilibili.com/x/v2/feed/index?build=1")

    # 1. 真实响应形状：没有广告卡时逐字节不变
    real = {"code": 0, "data": {"config": {"column": 2}, "items": [REAL_ITEM, dict(REAL_ITEM, idx=2)]}}
    assert run(feed, real) == real

    # 2. 混入广告卡：只掉广告，正常卡顺序不变
    mixed = {"code": 0, "data": {"config": {"column": 2},
                                "items": [REAL_ITEM, AD_ITEMS[0], AD_ITEMS[1], dict(REAL_ITEM, idx=4)]}}
    out = run(feed, mixed)["data"]["items"]
    assert [i["goto"] for i in out] == ["av", "av"], out
    assert [i["idx"] for i in out] == [1, 4]

    # 3. 没有 items / data 的响应原样返回
    for payload in ({"code": 0, "data": {"config": {}}}, {"code": -404, "message": "啥都木有"}):
        assert run(feed, payload) == payload

    # 4. 开屏下发列表被清空，其余字段保留
    splash_list = {"code": 0, "data": {"max_time": 0, "min_interval": 0, "keep_ids": None,
                                       "list": [{"id": 1, "card_type": "splash"}]}}
    out = run(splash, splash_list)
    assert out["data"]["list"] == [] and out["data"]["max_time"] == 0

    splash_show = {"code": 0, "data": {"show": [{"id": 1}], "splash_request_id": "abc"}}
    out = run(splash, splash_show)
    assert out["data"]["show"] == [] and out["data"]["splash_request_id"] == "abc"

    # 5. 空响应不炸
    assert run(splash, {"code": 0, "data": {}}) == {"code": 0, "data": {}}

    # 6. 大屏：items 清空，config 等其余字段原样保留
    story_real = {"code": 0, "data": {"items": [REAL_STORY, dict(REAL_STORY, idx=2)],
                                      "config": {"enable_rerank": True, "feed_weaken": 0}}}
    out = run(story, story_real)["data"]
    assert out["items"] == [], out["items"]
    assert out["config"] == story_real["data"]["config"]
    # 缺 items / 错误响应原样返回
    for payload in ({"code": 0, "data": {"config": {}}}, {"code": -400, "message": "请求错误"}):
        assert run(story, payload) == payload

    # 7. 底栏：发布(670) 与 会员购(3609) 被摘掉，其余三项顺序不变
    tab_real = {"code": 0, "data": {"tab": [{"id": 40, "name": "推荐"}],
                                    "top": [{"id": 3500, "name": "游戏中心"}],
                                    "bottom": REAL_BOTTOM}}
    out = run(tab, tab_real)["data"]
    assert [t["id"] for t in out["bottom"]] == [177, 179, 181], out["bottom"]
    assert [t["name"] for t in out["bottom"]] == ["首页", "关注", "我的"]
    assert out["top"] == tab_real["data"]["top"] and out["tab"] == tab_real["data"]["tab"]

    # 8. 底栏缺 bottom / 非数组时原样返回
    for payload in ({"code": 0, "data": {"tab": []}}, {"code": -400, "message": "请求错误"}):
        assert run(tab, payload) == payload

    print("bilibili overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
