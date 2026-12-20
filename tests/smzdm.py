#!/usr/bin/env python3
"""什么值得买规则：每条 jq 都能编译，且在真实/构造响应上只删广告、不删正常内容。

真实响应来自 2026-12-08 本机请求（haojia.m.smzdm.com 两个模块无需签名）；
其余接口需签名，用与上游规则一致的字段构造，只验证 jq 逻辑。
python3 tests/smzdm.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
OVERRIDE = ROOT / "Stash" / "SMZDM.stoverride"
PLUGIN = ROOT / "plugins" / "SMZDM.lpx"

# 聚合 SDK 的取广域不许拦：实测拦掉后首页与好价整片空白。
# 这两套 SDK（CSJAdSDK.bundle / GDTMobSDK.framework）在启动主链路上。
# 开屏出口已定位（2026-12-20 抓包）= app-api.smzdm.com/util/loading，由 mock 置空。
MUST_NOT_BLOCK = ("api-access.pangolin-sdk-toutiao.com",
                  "gromore.pangolin-sdk-toutiao.com",
                  "win.gdt.qq.com", "mi.gdt.qq.com")


def rewrites() -> list[tuple[str, str]]:
    """从覆写里取 (url 正则, jq 程序)。"""
    out = []
    for line in OVERRIDE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        m = re.match(r"^-\s*'(\^https[^ ]+) response-jq (.+)'\s*$", s)
        if m:
            out.append((m.group(1), m.group(2).replace("''", "'")))
    return out


def run(prog: str, payload: Any) -> Any:
    r = subprocess.run(["jq", "-c", prog], input=json.dumps(payload),
                       capture_output=True, text=True)
    assert r.returncode == 0, f"jq 编译失败: {r.stderr}\nprog={prog[:120]}"
    return json.loads(r.stdout)


def prog_for(rws, needle: str) -> str:
    hits = [p for u, p in rws if needle in u.replace("\\", "")]
    assert len(hits) == 1, f"{needle}: 命中 {len(hits)} 条规则"
    return hits[0]


PLUGIN = ROOT / "plugins" / "SMZDM.lpx"


def loon_rewrites() -> list[tuple[str, str]]:
    """从 Loon 插件取 (url 正则, jq 程序)。jq 在反引号里，不转义。"""
    out = []
    for line in PLUGIN.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        m = re.match(r"^response if \$\{url\} ~= /(.+?)/ then response\.json\.jq\(`(.+)`\)$", s)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def check_loon_parity(rws) -> None:
    """Loon 版每条 jq 必须与 Stash 版逐字节相同，URL 正则语义等价。"""
    loon = loon_rewrites()
    assert len(loon) == len(rws), f"Stash {len(rws)} 条 vs Loon {len(loon)} 条"
    stash_progs = {p for _, p in rws}
    for u, p in loon:
        assert p in stash_progs, f"Loon 有 Stash 没有的 jq:\n{p[:100]}"
    # 顺序与配对：每条 Stash 规则都能在 Loon 找到同一 jq
    for u, p in rws:
        hits = [lu for lu, lp in loon if lp == p]
        assert len(hits) == 1, f"jq 重复或缺失: {p[:60]}"
        # URL 正则：Stash 用 \? 结尾，Loon 末尾可能有 $ 或无结尾，要求前缀一致
        su = re.sub(r"\$$", "", u).replace("\\/", "/")
        assert any(su == h.rstrip("$").replace("\\/", "/") for h in hits), \
            f"URL 正则不匹配: Stash={u} Loon={hits[0]}"


def domain_rules() -> list[str]:
    body = OVERRIDE.read_text(encoding="utf-8").split("rules:", 1)[1].split("http:", 1)[0]
    return [r for r in re.findall(r"^\s*- '([^']+)'\s*$", body, re.M)]


CAPTURE_HITS = (
    "https://adx.roiplusad.com/ad/sdk_ad_fetch",
    "https://ad-files.roiplusad.com/ad_client_file/ad_badge.png",
    "https://s5.zdmimg.com/api/v1/ssp/auction",
    "https://sdk.adhuanxiao.com/sdk/v1/getAd?slot=fixture",
)
CAPTURE_PASSES = (
    "https://sdk.adhuanxiao.com/sdk/v1/init",
    "https://s5.zdmimg.com/202612/19/content-image.webp",
)


def route_rules(text: str, *, loon: bool = False) -> list[str]:
    if loon:
        m = re.search(r"(?ms)^\[Rule\]\n(.*?)(?=^\[|\Z)", text)
        return [line.strip() for line in (m.group(1) if m else "").splitlines()
                if line.strip() and not line.lstrip().startswith("#")]
    return domain_rules()


def route_match(rule: str, url: str) -> bool:
    kind, pattern, _ = rule.split(",", 2)
    host = (urlsplit(url).hostname or "").lower()
    if kind == "DOMAIN":
        return host == pattern
    if kind == "DOMAIN-SUFFIX":
        return host == pattern or host.endswith("." + pattern)
    if kind == "URL-REGEX":
        pattern = pattern.replace("\\\\", "\\").replace("\\/", "/")
        return re.search(pattern, url) is not None
    return False


def is_rejected(rules: list[str], url: str) -> bool:
    return any(route_match(rule, url) and
               rule.split(",", 2)[2].split(",", 1)[0] == "REJECT"
               for rule in rules)


def main() -> int:
    # 0. 域名层：广告交易网关 + 两家聚合 SDK 的取广域必须在，且都是 REJECT
    drs = domain_rules()
    for h in MUST_NOT_BLOCK:
        hit = [r for r in drs if r.startswith("DOMAIN,") and r.split(",")[1] == h]
        assert not hit, f"拦了会让首页白屏的 SDK 域: {h}"
    assert any(r.split(",")[1] == "adx-api.zdmimg.com" for r in drs if r.startswith("DOMAIN,")), "缺广告网关"
    stash_routes = route_rules(OVERRIDE.read_text(encoding="utf-8"))
    loon_routes = route_rules(PLUGIN.read_text(encoding="utf-8"), loon=True)
    for rules in (stash_routes, loon_routes):
        for url in CAPTURE_HITS:
            assert is_rejected(rules, url), f"冷启动实测广告端点未拦: {url}"
        for url in CAPTURE_PASSES:
            assert not is_rejected(rules, url), f"误拦 SDK 初始化/内容图片: {url}"
    for host in ("s5.zdmimg.com", "sdk.adhuanxiao.com"):
        assert host in OVERRIDE.read_text(encoding="utf-8"), f"Stash MitM 缺少 {host}"
        assert host in PLUGIN.read_text(encoding="utf-8"), f"Loon MitM 缺少 {host}"
    # 不许拦业务主接口 —— smzdm 所有功能接口都在这几个域下
    for r in drs:
        parts = r.split(",")
        for biz in ("app-api.smzdm.com", "homepage-api.smzdm.com", "haojia-api.smzdm.com",
                    "user-api.smzdm.com", "s-api.smzdm.com", "article-api.smzdm.com",
                    "post.m.smzdm.com", "zdmimg.com"):
            assert parts[1] != biz, f"误拦业务域: {r}"
    lp = PLUGIN.read_text(encoding="utf-8")
    for h in MUST_NOT_BLOCK:
        assert f"DOMAIN,{h},REJECT" not in lp, f"Loon 也拦了: {h}"

    rws = rewrites()
    # util/loading 改走 mock（整条替换），所以 body-rewrite 少一条
    assert len(rws) == 10, f"期望 10 条 body-rewrite，实际 {len(rws)}"
    stub = OVERRIDE.read_text(encoding="utf-8")
    assert "match: '^https://app-api\\.smzdm\\.com/util/loading'" in stub, "util/loading 的 mock 丢了"
    assert '"data":{}' in stub, "mock 返回体缺空 data"

    # 全部 jq 先各自编译一遍（拿空对象喂）
    for u, p in rws:
        run(p, {})

    # 1. 首页：广告卡被剔，正常卡保留；活动皮肤被删
    home = {"error_code": 0, "data": {
        "theme": {"color": "#f00"},
        "component": [
            {"zz_type": "list", "zz_content": [
                {"article_id": "1", "article_title": "正常好价"},
                {"article_id": "2", "ad_campaign_id": "999", "article_title": "广告卡"},
                {"article_id": "3", "tag": "推广", "article_title": "标签广告"},
                {"article_id": "4", "model_type": "ads", "article_title": "竞价卡"},
            ]},
            {"zz_type": "circular_banner", "zz_content": {"circular_banner_option": {"x": 1}, "list": []}},
        ]}}
    got = run(prog_for(rws, "/v3/home"), home)
    items = got["data"]["component"][0]["zz_content"]
    assert [i["article_id"] for i in items] == ["1"], items
    assert "theme" not in got["data"], got["data"].keys()
    assert "circular_banner_option" not in got["data"]["component"][1]["zz_content"]

    # 2. 开屏：util/loading 走 mock 整条替换，这里只校验 mock 体结构是对的
    body = re.search(r"util/loading'+\n\s+status-code: 200\n\s+text: '(\{[^']+\})'",
                     OVERRIDE.read_text(encoding="utf-8"))
    assert body, "util/loading mock 体解析失败"
    stub = json.loads(body.group(1))
    assert stub["data"] == {} and stub["error_code"] == 0, stub

    # 3. 启动配置：运营字段被删，功能字段留着
    got = run(prog_for(rws, "/util/update"), {"data": {
        "widget": 1, "haojia_widget": 1, "operation_float": [["a"]],
        "silence_local_push_msg": "x", "video_cache_num_configs": {"n": 2},
        "min_version": "11.0.0", "force_update": 0}})
    assert got["data"] == {"min_version": "11.0.0", "force_update": 0}, got

    # 4. 好价频道（2026-12-20 抓包结构）：按广告字段剔，正常 banner/文章/好券保留；皮肤删掉
    got = run(prog_for(rws, "/home/list"), {"data": {
        "theme": "red", "header_operation": {"theme": "t"},
        "rows": [
            {"cell_type": "39001", "id": 1},
            {"cell_type": "23002", "id": 2, "tag": "广告", "ad_campaign_id": "29242"},
            {"cell_type": "23002", "id": 3, "tag": "", "ad_campaign_id": "", "article_title": "正常文章"},
            {"cell_type": "10001", "id": 4, "adx_template": "ssp_iphone_jingxuan_0_feed_15"},
            {"cell_type": "21005", "id": 5, "ad_campaign_id": "0", "article_title": "今日好券"},
        ],
        "banner_v2": [
            {"cell_type": "35006", "id": 6}, {"cell_type": "35007", "id": 7},
            {"cell_type": "23003", "id": 8}, {"cell_type": "23021", "id": 9},
            {"cell_type": "21028", "id": 10, "ad_campaign_id": "777"}]}})
    assert [r["id"] for r in got["data"]["rows"]] == [1, 3, 5], got["data"]["rows"]
    assert [b["id"] for b in got["data"]["banner_v2"]] == [6, 7, 8, 9]
    assert "theme" not in got["data"]["header_operation"]
    assert "theme" not in got["data"]

    # 5. 好价详情：quan_log 删掉，其它保留
    got = run(prog_for(rws, "/detail/"), {"data": {"quan_log": {"a": 1}, "title": "好价"}})
    assert got["data"] == {"title": "好价"}, got

    # 6. 真实响应回放：user_related_modul（本机实测结构）
    real = {"error_code": 0, "data": {
        "super_coupon": {"title": "红包小助手", "coupon_list": [], "waist_coupon_list": []},
        "comments": {"history_comments": []},
        "detail_float": [], "user_subsidy": {"list": []}, "vip_lijin": [],
        "interest_tag": ["实时好价"]}}
    got = run(prog_for(rws, "user_related_modul"), real)
    assert "super_coupon" not in got["data"] and "detail_float" not in got["data"]
    assert got["data"]["comments"] == {"history_comments": []}
    assert got["data"]["interest_tag"] == ["实时好价"]

    # 7. 真实响应回放：other_modul（横幅删掉，server_time 保留）
    got = run(prog_for(rws, "other_modul"),
              {"error_code": 0, "data": {"banner": {"banner": []}, "life_hongbao": [],
                                         "server_time": "2026-12-08 21:23:10"}})
    assert "banner" not in got["data"] and got["data"]["server_time"].startswith("2026")

    # 8. 搜索：ads 行被剔，正常行保留；顶栏带 ad 字段的被剔
    got = run(prog_for(rws, "/sou/list_v10"), {"data": {
        "rows": [{"id": 1, "model_type": "article"}, {"id": 2, "model_type": "ads"}],
        "top_aladdin": [{"id": 3, "ad": {"x": 1}}, {"id": 4, "title": "正常"}]}})
    assert [r["id"] for r in got["data"]["rows"]] == [1]
    assert [r["id"] for r in got["data"]["top_aladdin"]] == [4]

    # 9. 热搜：三个广告位删掉，「广告」条目剔掉，正常热搜留
    got = run(prog_for(rws, "hot_tags"), {"data": {
        "search_faxian": {}, "tonglan": {}, "hongbao": {},
        "search_hot": {"home": [
            {"article_tag": {"article_title": "广告"}, "pos": 1},
            {"article_tag": {"article_title": "耳机"}, "pos": 2},
            {"article_tag": {"article_title": "无 pos"}}]}}})
    assert set(got["data"]) == {"search_hot"}, got["data"].keys()
    assert [i["pos"] for i in got["data"]["search_hot"]["home"]] == [2]

    # 10. 文章底部：两个推广位删掉
    got = run(prog_for(rws, "ajax_get_footer_list"), {"data": {
        "tuiguang_ad": {}, "activity_banner": {}, "comments": []}})
    assert got["data"] == {"comments": []}, got

    # 11. 会员页：横幅与活动入口删掉，功能字段留
    got = run(prog_for(rws, "/vip"), {"data": {
        "activity_entrance_info": {}, "big_banner": {}, "top_banner": {},
        "yaoqingshaiwu": [], "is_vip": 1, "expire": "2027-01-01"}})
    assert got["data"] == {"is_vip": 1, "expire": "2027-01-01"}, got

    # 12. 缺字段 / 非预期类型时原样返回，不抛错、不改坏
    for u, p in rws:
        for payload in ({}, {"data": []}, {"data": None}, {"data": {"x": 1}}):
            run(p, payload)

    # 13. Loon 插件与 Stash 版逐字节一致
    check_loon_parity(rws)

    print("smzdm overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
