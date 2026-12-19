#!/usr/bin/env python3
"""淘宝：连接层广告域 + 固定版本响应脚本，Stash/Loon 对齐。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Stash" / "Taobao.stoverride"
PLUGIN = ROOT / "plugins" / "Taobao.lpx"
SCRIPT_URL = "https://raw.githubusercontent.com/xingjiu29/Taobao/2dde0f6134c8297ae993a98f5c02de2b4c678d47/Taobao.js"
MUST_HIT = {"h-adashx.ut.taobao.com", "click.mz.simba.taobao.com", "ulk.alimama.com", "tfc.alimama.com"}


def main() -> int:
    stash = SRC.read_text(encoding="utf-8")
    loon = PLUGIN.read_text(encoding="utf-8")
    rules = re.findall(r"^\s*- '([^']+)'\s*$", stash.split("rules:", 1)[1].split("script-providers:", 1)[0], re.M)
    assert len(rules) == 4
    assert all(r.endswith(",REJECT,no-track") for r in rules)
    assert all(any(h in r for r in rules) for h in MUST_HIT)
    assert SCRIPT_URL in stash and SCRIPT_URL in loon
    assert "script-providers:" in stash and "type: request" in stash and "type: response" in stash
    assert "[Script]" in loon and "http-request" in loon and "http-response" in loon
    assert "acs.m.taobao.com" in stash and "acs.m.taobao.com" in loon
    assert "[MitM]" in loon and "requires-body=true" in loon
    assert "no-track" not in loon
    print("taobao overrides ok (4 domain rules + pinned response script)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
