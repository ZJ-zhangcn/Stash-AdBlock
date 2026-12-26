#!/usr/bin/env python3
"""起点读书：只拦截 IPA 中明确标识的开屏/广告接口路径。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "Qidian.stoverride"
PLUGIN = ROOT / "plugins" / "Qidian.lpx"
HOST = "magev6.if.qidian.com"
ADS = (
    "/argus/api/v4/client/getsplashscreen",
    "/argus/api/v1/adv/getadvlistbatch",
    "/argus/api/v2/adv/getadvlistbatch",
    "/argus/api/v1/bookshelf/getHoverAdv",
    "/argus/api/v1/client/iosad",
    # 2026-12-26 抓包 612：弹窗广告 / 书架广告位 / 书架顶部运营位
    "/argus/api/v1/popup/batchget",
    "/argus/api/v1/bookshelf/getad",
    "/argus/api/v1/bookshelf/getTopOperation",
)
PANGLE_URL = "https://sf3-fe-tos.pglstatp-toutiao.com/obj/ad-pattern/tetris/app.b771bd852dab97ce12dc.bundle.js"
PASS = (
    "https://magev6.if.qidian.com/argus/api/v3/bookdetail/get?bookId=1",
    "https://magev6.if.qidian.com/argus/api/v1/checkin/adreport?type=1",
    "https://magev6.if.qidian.com/argus/api/v4/client/getsplashscreen_extra",
    "https://other.if.qidian.com/argus/api/v4/client/getsplashscreen",
    "https://sf3-fe-tos.pglstatp-toutiao.com/obj/csj-sdk-static/asset.js",
)


def blocks(rule, url):
    kind, pattern, action = rule.split(",", 2)
    return kind == "URL-REGEX" and action.startswith("REJECT") and re.search(pattern, url)


def main():
    assert STASH.is_file(), f"missing {STASH}"
    assert PLUGIN.is_file(), f"missing {PLUGIN}"
    stash_text = STASH.read_text(encoding="utf-8")
    plugin_text = PLUGIN.read_text(encoding="utf-8")
    stash_rules = re.findall(r"(?m)^\s*- '([^']+)'$", stash_text.split("rules:", 1)[1].split("\nhttp:", 1)[0])
    loon_rules = re.findall(r"(?m)^URL-REGEX,.+$", plugin_text.split("[Rule]", 1)[1].split("[MitM]", 1)[0])
    assert len(stash_rules) == len(loon_rules) == len(ADS) + 1
    target_urls = [f"https://{HOST}{path}?source=app" for path in ADS] + [PANGLE_URL]
    probes = target_urls + list(PASS)
    for url in probes:
        stash_hits = any(blocks(rule, url) for rule in stash_rules)
        loon_hits = any(blocks(rule, url) for rule in loon_rules)
        assert stash_hits == loon_hits, f"Stash/Loon mismatch: {url}"
        assert stash_hits == (url in target_urls), f"unexpected match: {url}"
    assert f"'{HOST}'" in stash_text.split("mitm:", 1)[1]
    assert "'sf3-fe-tos.pglstatp-toutiao.com'" in stash_text.split("mitm:", 1)[1]
    assert f"hostname = {HOST},sf3-fe-tos.pglstatp-toutiao.com" in plugin_text
    sys.path.insert(0, str(ROOT))
    from check import check_plugin
    errors = check_plugin(PLUGIN)
    assert not errors, "\n".join(errors)
    # 612 新增 3 条 body-rewrite（发现页活动入口/广播、书架按钮福利提示、福利模块），两端逐条对应
    st_jq = re.findall(r"^    - '([^']+) response-jq (.+)'$", stash_text, re.M)
    ln_jq = re.findall(r"^response if \$\{url\} ~= /(.+)/ then response\.json\.jq\(`(.+)`\)$", plugin_text, re.M)
    assert len(st_jq) == len(ln_jq) == 3, (len(st_jq), len(ln_jq))
    for (spat, sexpr), (lpat, lexpr) in zip(st_jq, ln_jq):
        assert sexpr == lexpr, (sexpr, lexpr)
        assert re.search(lpat.replace("\\/", "/"), "https://magev6.if.qidian.com/argus/api/v1/discovery/getdiscoverpagefeeds?x=1") is not None or "getdiscoverpagefeeds" not in lpat
    for pat in ("discovery/getdiscoverpagefeeds", "freshman/bookshelfbtn", "adv/getadvlist"):
        assert pat in plugin_text.replace(chr(92)+"/", "/") and pat in stash_text, pat
    print(f"qidian overrides ok ({len(ADS)} static API paths + 1 captured Pangle asset, Stash/Loon parity)")


if __name__ == "__main__":
    main()
