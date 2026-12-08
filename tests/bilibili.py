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

# feed 的正则不能命中 story 接口（子串问题），story 接口不允许任何规则命中
def url_matches(pattern: str, url: str) -> bool:
    return re.search(pattern, url) is not None


# 底栏开关的默认值（与覆写里 arguments 的 default 保持一致），
# 代入 ${args.xxx} 后跑 jq，验证的就是用户装完看到的默认行为。
ARGS = {"hide_home": "false", "hide_follow": "false", "hide_publish": "true",
        "hide_mall": "true", "hide_mine": "false"}


def render(prog: str, args: dict[str, str]) -> str:
    return re.sub(r"\$\{args\.(\w+)\}", lambda m: args[m.group(1)], prog)


def programs(args: dict[str, str] | None = None) -> dict[str, str]:
    """从覆写文件里取出每条 body-rewrite 的 pattern 和 jq 程序，测试跟着文件走。"""
    a = ARGS if args is None else args
    out = {}
    for line in OVERRIDE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("- '"):
            continue
        m = re.match(r"^- '(.*?) response-jq (.+)'$", s)
        if m:
            out[m.group(1)] = render(m.group(2), a)
    return out


def declared_args() -> dict[str, str]:
    """解析覆写 arguments: 段里的 default，确认代码里引用的参数都声明过。"""
    text = OVERRIDE.read_text(encoding="utf-8")
    return dict(re.findall(r"^  (\w+):\n    type: switch.*?default: (\w+)$", text, re.M | re.S))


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

    feed_pat, feed = pick("/feed/index")
    splash = pick("/splash/")[1]
    tab = pick("/show/tab")[1]
    tab_pat = pick("/show/tab")[0]
    story_pat = None  # 已回退：story 接口不允许有任何规则命中
    assert url_matches(feed_pat, "https://app.bilibili.com/x/v2/feed/index?build=1")
    assert not url_matches(feed_pat, "https://app.bilibili.com/x/v2/feed/index/story?build=1")
    # 回归：story 接口不能被任何规则命中，否则竖屏播放器取不到流（黑屏有声）
    for pat in progs:
        assert not url_matches(pat, "https://app.bilibili.com/x/v2/feed/index/story?build=1"), \
            f"story 接口被规则命中（会导致竖屏黑屏）: {pat}"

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

    # 6. 底栏开关：默认只摘 发布(670) 与 会员购(3609)，其余三项顺序不变
    tab_real = {"code": 0, "data": {"tab": [{"id": 40, "name": "推荐"}],
                                    "top": [{"id": 3500, "name": "游戏中心"}],
                                    "bottom": REAL_BOTTOM}}
    out = run(tab, tab_real)["data"]
    assert [t["id"] for t in out["bottom"]] == [177, 179, 181], out["bottom"]
    assert out["top"] == tab_real["data"]["top"] and out["tab"] == tab_real["data"]["tab"]

    # 7. 每个开关单独生效：一次只翻一个，只影响它自己那个 id
    by_id = {"hide_home": 177, "hide_follow": 179, "hide_publish": 670,
             "hide_mall": 3609, "hide_mine": 181}
    all_ids = [t["id"] for t in REAL_BOTTOM]
    for name, tid in by_id.items():
        args = {k: "false" for k in by_id} | {name: "true"}
        prog = programs(args)[tab_pat]
        got = [t["id"] for t in run(prog, tab_real)["data"]["bottom"]]
        expect = [i for i in all_ids if i != tid]
        assert got == expect, f"{name} -> {got}, want {expect}"

    # 全开：底栏清空（用户自己开的，允许）
    all_on = {k: "true" for k in by_id}
    assert run(programs(all_on)[pick("/show/tab")[0]], tab_real)["data"]["bottom"] == []
    # 全关：五项一个不动，等价于没装
    all_off = {k: "false" for k in by_id}
    assert [t["id"] for t in run(programs(all_off)[pick("/show/tab")[0]], tab_real)["data"]["bottom"]] == all_ids

    # 8. 底栏缺 bottom / 非数组时原样返回
    for payload in ({"code": 0, "data": {"tab": []}}, {"code": -400, "message": "请求错误"}):
        assert run(tab, payload) == payload

    # 9. 参数声明与代码引用对得上：引用了没声明的参数，装完就是死规则
    declared = declared_args()
    used = set(re.findall(r"\$\{args\.(\w+)\}", OVERRIDE.read_text(encoding="utf-8")))
    assert used == set(declared), f"used={sorted(used)} declared={sorted(declared)}"
    assert declared == ARGS, f"defaults drifted: {declared} != {ARGS}"

    print("bilibili overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
