#!/usr/bin/env python3
"""菜鸟覆写：广告路径/字段命中，业务域不做整域拦截，双端脚本齐全。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STASH = ROOT / "Stash" / "CaiNiao.stoverride"
PLUGIN = ROOT / "plugins" / "CaiNiao.lpx"
SCRIPT = ROOT / "scripts" / "CaiNiao-response.js"

HOSTS = {
    "netflow-mtop.cainiao.com",
    "nbcps-mtop.cainiao.com",
    "cn-acs.m.cainiao.com",
    "e2e-mtop.cainiao.com",
    "longquan-mtop.cainiao.com",
    "guide-acs.m.taobao.com",
}

# 杏九上游的 nbnetflow.ads.show 广告 pit 黑名单，合并时原样带过来。
PIT_COUNT = 86


def main() -> int:
    stash = STASH.read_text(encoding="utf-8")
    loon = PLUGIN.read_text(encoding="utf-8")
    script = SCRIPT.read_text(encoding="utf-8")

    for host in HOSTS:
        assert host in stash and host in loon, f"缺少 MitM 主机: {host}"
    assert "DOMAIN-SUFFIX,cainiao.com,REJECT" not in stash
    assert "DOMAIN-SUFFIX,cainiao.com,REJECT" not in loon
    assert "Cainiao4iPhone*" in stash and "Cainiao4iPhone*" in loon
    for marker in (
        "nbcps\\.presentation\\.fetch",
        "nbnetflow\\.ads\\.index",
        "adkeyword\\.get",
        "app\\.e2e\\.engine\\.page\\.fetch",
    ):
        assert marker in stash, marker
    assert 'placeContentMap["780001"].contentList' in stash
    assert "searchContents" in script
    assert "operationList" in script
    assert '"780001"' in script
    assert 'materialId) === "39017"' in script

    # 纯运营接口走 mock 空壳，不再整条 reject。
    assert " - reject'" not in stash and " - reject" not in loon
    assert len(re.findall(r"^\s*- match:", stash, re.M)) == 4
    assert loon.count("response.body.mock") == 4

    # pit 黑名单两端都带全 86 个。
    for text in (stash, loon):
        m = re.search(r"pit.*?\(\?:(\d+(?:\|\d+)+)\)", text)
        assert m, "缺少 pit 黑名单"
        assert len(m.group(1).split("|")) == PIT_COUNT, len(m.group(1).split("|"))

    # 每条 mock 的正则都要能编译。
    for m in re.finditer(r"- match: '([^']+)'", stash):
        re.compile(m.group(1))
    for m in re.finditer(r"~= /(.+?)/ then response\.body\.mock", loon):
        re.compile(m.group(1))

    # Loon 侧：头部降级 + QUIC 阻断。
    assert "header-replace Accept-Encoding gzip" in loon
    assert "header-del available-dictionary" in loon
    assert loon.count("(PROTOCOL,QUIC)),REJECT") == len(HOSTS)

    # Stash 与 Loon 都必须包含五个响应处理入口。
    assert stash.count("page\\.fetch") >= 2
    assert len(re.findall(r"http-response", loon)) == 5
    print("CaiNiao overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
