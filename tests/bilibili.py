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
# 白名单规则下这些卡片都会被滤掉：广告卡、带 banner_item 的卡、直播卡、番剧卡
DROP_ITEMS = [
    {"card_type": "cm_v2", "card_goto": "ad_web_s", "goto": "ad", "idx": 2,
     "ad_info": {"creative_id": 1, "card_type": 1}},
    {"card_type": "small_cover_v2", "card_goto": "av", "goto": "av", "idx": 3,
     "banner_item": {"type": "activity"}},
    {"card_type": "small_cover_v2", "card_goto": "live", "goto": "live", "idx": 4},
    {"card_type": "large_cover_v1", "card_goto": "bangumi", "goto": "bangumi", "idx": 5},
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


LOON = ROOT / "plugins" / "Bilibili.lpx"


def loon_rewrites() -> list[tuple[str, str, dict[str, bool]]]:
    """取 Loon 插件的每条 rewrite：(url 正则, jq 程序, 条件里用到的开关取值)。

    Loon 没有 args 对象，开关写成 `if ${hide_publish} == true && ${url} ~= /.../`，
    所以这里把条件解析成「满足条件时该开关为 true」，用来回放同样的行为。
    """
    out = []
    for line in LOON.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        m = re.match(r"^response if (.+?) then response\.json\.jq\(\"(.*)\"\)$", s)
        if not m:
            continue
        cond, prog = m.group(1), m.group(2).replace('\\"', '"')
        um = re.search(r"\$\{url\} ~= /(.+?)/$", cond)
        url_re = um.group(1) if um else None
        # 条件里的开关：`${x} == true`（正向）或 `!${x}`（反向，本插件不用）
        flags = {n: True for n in re.findall(r"\$\{(\w+)\} == true", cond)}
        out.append((url_re, prog, flags))
    return out


def check_loon_parity(tab_real: dict, bottom: list[dict]) -> None:
    """Loon 插件的每条 rewrite 在同名开关组合下，结果必须和 Stash 版逐字节一致。"""
    rws = loon_rewrites()
    assert rws, "no rewrite found in Bilibili.lpx"
    tab_url = "https://app.bilibili.com/x/resource/show/tab/v2?build=1"

    # 底栏五条：单个开关打开时只摘对应 id
    by_id = {"hide_home": 177, "hide_follow": 179, "hide_publish": 670,
             "hide_mall": 3609, "hide_mine": 181}
    for name, tid in by_id.items():
        hits = [(u, p, f) for u, p, f in rws if f.get(name)]
        assert len(hits) == 1, f"{name}: {{'loon 里找到 %d 条' % len(hits)}}"
        url_re, prog, _ = hits[0]
        assert re.search(url_re, tab_url), f"{name} 的正则不匹配 tab 接口"
        got = [t["id"] for t in run(prog, tab_real)["data"]["bottom"]]
        assert tid not in got, f"{name} 没摘掉 {tid}: {got}"
        assert len(got) == len(bottom) - 1, f"{name} 多摘了: {got}"

    # 默认组合（发布 + 会员购）与 Stash 默认一致
    default_on = {"hide_publish", "hide_mall"}
    payload = json.loads(json.dumps(tab_real))
    for pat, prog, flags in rws:
        if re.search(pat, tab_url) and (set(flags) & default_on):
            payload = run(prog, payload)
    assert [t["id"] for t in payload["data"]["bottom"]] == [177, 179, 181], payload

    # 非底栏三条（feed / splash / story）不能带任何开关条件
    for pat, prog, flags in rws:
        if "/show/tab/" in pat.replace("\\/", "/"):
            continue
        assert not flags, f"非底栏规则不该带开关条件: {pat}"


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

    feed_pat, feed = pick("/feed/index\\?")
    story = pick("/feed/index/story")[1]
    splash = pick("/splash/")[1]
    tab = pick("/show/tab")[1]
    tab_pat = pick("/show/tab")[0]
    # feed 与 story 是并列接口，两条正则不能互相命中
    assert url_matches(feed_pat, "https://app.bilibili.com/x/v2/feed/index?build=1")
    alias_url = "https://app.biliapi.net/x/v2/feed/index?build=1"
    assert url_matches(feed_pat, alias_url), "feed rewrite misses IPA-listed app.biliapi.net alias"
    assert not url_matches(feed_pat, "https://app.bilibili.com/x/v2/feed/index/story?build=1")
    assert not url_matches(feed_pat, "https://app.biliapi.net/x/v2/feed/index/story?build=1")
    loon_feed_patterns = [pat for pat, _, _ in loon_rewrites()
                          if pat and "/feed/index" in pat.replace(r"\/", "/")
                          and "/story" not in pat.replace(r"\/", "/")]
    assert len(loon_feed_patterns) == 1, loon_feed_patterns
    assert url_matches(loon_feed_patterns[0], alias_url), "Loon feed rewrite misses app.biliapi.net alias"
    stash_mitm_match = re.search(r"(?ms)^  mitm:\n(.*?)^  body-rewrite:", OVERRIDE.read_text())
    assert stash_mitm_match and "app.biliapi.net" in stash_mitm_match.group(1), "Stash MitM misses app.biliapi.net"
    loon_text = LOON.read_text(encoding="utf-8")
    loon_mitm = loon_text.split("[MitM]", 1)[1]
    assert "app.biliapi.net" in loon_mitm, "Loon MitM misses app.biliapi.net"
    assert "cm.bilibili.com" in stash_mitm_match.group(1), "Stash MitM misses cm.bilibili.com"
    assert "cm.bilibili.com" in loon_mitm, "Loon MitM misses cm.bilibili.com"
    stash_cm_line = next(line.strip() for line in OVERRIDE.read_text().splitlines()
                         if "URL-REGEX" in line and "conversion" in line)
    stash_cm_rule = stash_cm_line[3:-1]
    loon_cm_rule = next(line.strip() for line in loon_text.splitlines()
                        if line.strip().startswith("URL-REGEX,") and "conversion" in line)
    assert stash_cm_rule.startswith("URL-REGEX,") and loon_cm_rule.startswith("URL-REGEX,")
    stash_cm_pattern = stash_cm_rule.split(",", 2)[1]
    loon_cm_pattern = loon_cm_rule.split(",", 2)[1]
    for path in ("/cm/api/conversion/mobile/v2", "/cm/api/fees/wise"):
        url = f"https://cm.bilibili.com{path}?build=1"
        assert re.search(stash_cm_pattern, url) and re.search(loon_cm_pattern, url), url

    # 9.24.0 解密 IPA 的独立广告/品牌开屏接口，两侧规则都要覆盖。
    stash_patterns = [line.strip()[3:-1].split(",", 2)[1]
                      for line in OVERRIDE.read_text().splitlines()
                      if line.strip().startswith("- 'URL-REGEX,")]
    loon_patterns = [line.split(",", 2)[1] for line in loon_text.splitlines()
                     if line.startswith("URL-REGEX,")]
    for path in ("/advertise/home", "/advertising_position",
                 "/v2/splash/brand/config", "/v2/splash/brand/config/page"):
        for host in ("app.bilibili.com", "app.biliapi.net"):
            url = f"https://{host}{path}?build=1"
            assert any(re.search(p, url) for p in stash_patterns), url
            assert any(re.search(p, url) for p in loon_patterns), url
    for path in ("/app/redirect", "/goods-plugin/mobile", "/bce/sunspot/facade/public/api"):
        url = f"https://cm.bilibili.com{path}"
        assert not re.search(stash_cm_pattern, url) and not re.search(loon_cm_pattern, url), url
    story_pat = pick("/feed/index/story")[0]
    assert url_matches(story_pat, "https://app.bilibili.com/x/v2/feed/index/story?build=1")
    assert not url_matches(story_pat, "https://app.bilibili.com/x/v2/feed/index?build=1")

    # 1. 真实响应形状：没有广告卡时逐字节不变
    real = {"code": 0, "data": {"config": {"column": 2}, "items": [REAL_ITEM, dict(REAL_ITEM, idx=2)]}}
    assert run(feed, real) == real

    # 2. 白名单：广告卡、banner 卡、直播卡、番剧卡全被滤掉，只有 av 卡留下
    mixed = {"code": 0, "data": {"config": {"column": 2},
                                "items": [REAL_ITEM] + DROP_ITEMS + [dict(REAL_ITEM, idx=9)]}}
    out = run(feed, mixed)["data"]["items"]
    assert [i["idx"] for i in out] == [1, 9], out
    assert all(i["card_goto"] == "av" for i in out)

    # 2b. 三种正常封面卡型都放行
    for ct in ("small_cover_v2", "large_cover_single_v9", "large_cover_v1"):
        keep = {"code": 0, "data": {"items": [dict(REAL_ITEM, card_type=ct)]}}
        assert len(run(feed, keep)["data"]["items"]) == 1, ct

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

    # 5b. story：只剔广告项，vertical_av 保留且 uri/player_args 原样
    #     （清空 items 会让竖屏播放器黑屏，这里必须保住正常项）
    story_ok = {"card_goto": "vertical_av", "goto": "vertical_av", "idx": 1,
                "uri": "bilibili://story/117392982283670?cid=42508552250",
                "player_args": {"aid": 117392982283670, "cid": 42508552250},
                "story_cart_icon": {"url": "x"}, "game_info": {"id": 1}}
    story_ad = [
        {"card_goto": "vertical_ad_av", "goto": "vertical_ad_av", "idx": 2},
        {"card_goto": "vertical_av", "goto": "vertical_av", "idx": 3, "ad_info": {"a": 1}},
    ]
    payload = {"code": 0, "data": {"config": {"enable_rerank": True},
                                   "items": [story_ok] + story_ad}}
    out = run(story, payload)["data"]
    assert len(out["items"]) == 1, out["items"]
    kept = out["items"][0]
    assert kept["uri"] == story_ok["uri"], kept
    assert kept["player_args"] == story_ok["player_args"], kept
    assert "story_cart_icon" not in kept and "game_info" not in kept, kept
    assert out["config"] == {"enable_rerank": True}
    # 全是正常项时不该被改动（除推广字段外）
    only_ok = {"code": 0, "data": {"items": [dict(story_ok, story_cart_icon=None)]}}
    assert len(run(story, only_ok)["data"]["items"]) == 1
    # 缺 items 时原样返回
    for p in ({"code": 0, "data": {"config": {}}}, {"code": -400, "message": "请求错误"}):
        assert run(story, p) == p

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

    # 10. Loon 版与 Stash 版行为一致（Loon 无 args 对象，改成每条规则带 == true 条件）
    check_loon_parity(tab_real, REAL_BOTTOM)

    print("bilibili overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
