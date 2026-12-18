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
}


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

    # Stash 与 Loon 都必须包含五个响应处理入口。
    assert len(re.findall(r"page\\.fetch", stash)) >= 2
    assert len(re.findall(r"http-response", loon)) == 5
    print("CaiNiao overrides ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())