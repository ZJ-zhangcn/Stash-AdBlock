#!/usr/bin/env python3
"""下厨房规则：6 条 jq 两侧逐字节一致，且只清广告、不误删业务内容。

样本按 2026-12-26 本机抓包（captureId 645）的真实响应裁剪。
python3 tests/xiachufang.py
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "Xiachufang.stoverride"
PLUGIN = ROOT / "plugins" / "Xiachufang.lpx"


def rewrites() -> list[tuple[str, str]]:
    out = []
    for line in OVERRIDE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^-\s*'(\^https[^ ]+) response-jq (.+)'\s*$", line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def loon_rewrites() -> list[tuple[str, str]]:
    out = []
    for line in PLUGIN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$",
                     line.strip())
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def run(prog: str, payload) -> dict:
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload),
                       capture_output=True, text=True)
    assert r.returncode == 0, f"jq 失败: {r.stderr}\nprog={prog[:140]}"
    return json.loads(r.stdout)


def prog_for(rws, needle: str) -> str:
    hits = [p for u, p in rws if needle in u]
    assert len(hits) == 1, f"{needle}: 命中 {len(hits)} 条"
    return hits[0]


def main() -> int:
    rws = rewrites()
    assert len(rws) == 6, f"期望 6 条 body-rewrite，实际 {len(rws)}"

    # 两侧逐字节一致（URL 只差 / 的转义）
    loon = loon_rewrites()
    assert len(loon) == len(rws), f"Stash {len(rws)} 条 vs Loon {len(loon)} 条"
    for (su, sp), (lu, lp) in zip(rws, loon):
        assert sp == lp, f"jq 不一致:\nStash={sp[:120]}\nLoon ={lp[:120]}"
        assert lu.replace("\\/", "/") == su, f"URL 正则不匹配:\nStash={su}\nLoon={lu}"

    # MitM 两侧都要覆盖两个主机
    st_text, lp_text = OVERRIDE.read_text(encoding="utf-8"), PLUGIN.read_text(encoding="utf-8")
    for host in ("api.xiachufang.com", "www.xiachufang.com"):
        assert f"'{host}'" in st_text and host in lp_text, f"MitM 缺少 {host}"

    # 每条 jq 对空对象/缺字段都不报错、原样返回
    for _, p in rws:
        assert run(p, {}) == {}
        assert run(p, {"status": "ok"}) == {"status": "ok"}

    # 1. 开屏 + 详情底部调度：ads 清空，竞价池 parallel_ads 清空，其余字段保留
    got = run(prog_for(rws, "lookup_hybrid_ad_by_slot_name"),
              {"ads": [{"parallel_ads": [{"sdk_schedule": {"provider": "gdt"}}]}],
               "bidding_ads": {"parallel_ads": [{"sdk_schedule": {"provider": "adcombo"}}]},
               "timeout_ms": 4000, "extra": "x"})
    assert got["ads"] == [] and got["bidding_ads"]["parallel_ads"] == []
    assert got["timeout_ms"] == 4000 and got["extra"] == "x"

    # 2. 首页配置：横幅/活动卡/早餐入口/插屏清空，业务字段保留
    init_page = {"status": "ok", "content": {
        "chustory_tab": {"banners": [{"object": {"slot_name": "chustory_ad"}}], "interval": 10},
        "explore_tabs": [], "interstitial_ad_info": {"id": 1},
        "popular_search_terms": [], "activity_cards": [{"id": "breakfast_marathon"}],
        "breakfast_marathon_entrance": {"image_1st": {"ident": "x"}},
        "gray_switch": False, "recipe_category_cells": [{"id": 1}]}}
    got = run(prog_for(rws, "init_page"), init_page)["content"]
    assert got["chustory_tab"]["banners"] == [] and got["chustory_tab"]["interval"] == 10
    assert got["activity_cards"] == [] and got["breakfast_marathon_entrance"] is None
    assert got["interstitial_ad_info"] == {} and got["recipe_category_cells"] == [{"id": 1}]

    # 3. 首页信息流：只剔 label=="广告" 的卡，正常菜谱卡保留
    waterfall = {"multiplex_cells": [
        {"recommendation_cell": {"label": "", "title_1st": "农家一碗香"}},
        {"recommendation_cell": {"label": "广告", "title_1st": "参与葱伴侣作品征集活动赢大奖"}},
        {"recommendation_cell": {"title_1st": "缺 label 的卡"}},
    ], "cursor": {"next": "x"}}
    got = run(prog_for(rws, "paged_waterfall_recommendations"), waterfall)
    titles = [c["recommendation_cell"]["title_1st"] for c in got["multiplex_cells"]]
    assert titles == ["农家一碗香", "缺 label 的卡"], titles
    assert got["cursor"] == {"next": "x"}

    # 4. 详情底部列表：ad cell 剔掉，dish/questionnaire/question 保留
    bottom = {"cells": [
        {"ad": {"slot_name": "recipe_detail_bottom_ad"},
         "RecipeDetailBottomListHybridCell_cell_OneOfCase": "ad"},
        {"dish": {"title": "大家常做"}},
        {"questionnaire": {"id": 1}},
        {"question": {"id": 2}},
    ]}
    got = run(prog_for(rws, "recipe/bottom_list"), bottom)
    assert len(got["cells"]) == 3 and all("ad" not in c for c in got["cells"])

    # 5. 课堂插屏：deliveries 清空
    got = run(prog_for(rws, "query_list_v3"),
              {"status": "ok", "content": {"slot_deliveries": [
                  {"slot": "classroom_interstitial_ad_01",
                   "current_deliveries": [{"id": 1}], "future_deliveries": [{"id": 2}]}]}})
    sd = got["content"]["slot_deliveries"][0]
    assert sd["slot"] == "classroom_interstitial_ad_01"
    assert sd["current_deliveries"] == [] and sd["future_deliveries"] == []

    # 6. 广告位查询：id 归 0、ad_info 置 null，键名保留
    got = run(prog_for(rws, "ad/lookup\\.json"),
              {"status": "ok", "content": {
                  "homepage_banner_ad1": {"id": 88, "ad_info": {"name": "x"}, "weight": "1"},
                  "universal_search_suggestion_ad": {"id": 0, "ad_info": None}}})
    assert got["content"]["homepage_banner_ad1"] == {"id": 0, "ad_info": None, "weight": "1"}
    assert set(got["content"]) == {"homepage_banner_ad1", "universal_search_suggestion_ad"}

    print("ok xiachufang: 6 rewrites, parity + replay")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
