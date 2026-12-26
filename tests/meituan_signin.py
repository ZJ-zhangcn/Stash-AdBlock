#!/usr/bin/env python3
"""美团每日签到：Loon 插件 ↔ Stash 覆写 parity（cron 表达式、脚本、MitM 一致）。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LPX = ROOT / "plugins" / "MeituanSignin.lpx"
LCK = ROOT / "plugins" / "MeituanSigninCookie.lpx"
STO = ROOT / "Stash" / "MeituanSignin.stoverride"
SCK = ROOT / "Stash" / "MeituanSigninCookie.stoverride"


def norm(s: str) -> str:
    return s.replace("\\/", "/").replace("\\.", ".")


def main() -> int:
    lpx, lck = LPX.read_text(encoding="utf-8"), LCK.read_text(encoding="utf-8")
    sto, sck = STO.read_text(encoding="utf-8"), SCK.read_text(encoding="utf-8")

    # 同一 cron 表达式、同一个脚本文件
    assert re.search(r'^cron "10 8 \* \* \*"', lpx, re.M)
    assert re.search(r"^      cron: '10 8 \* \* \*'$", sto, re.M)
    assert "scripts/meituan-checkin.js" in lpx and "scripts/meituan-checkin.js" in sto
    assert "scripts/meituan-cookie.js" in lck and "scripts/meituan-cookie.js" in sck

    # 捕获侧：同一个 URL 匹配、同一 MitM 主机、都带 require-body
    match = r"^https://cube\.meituan\.com/topcube/api/toc/taskCenter/"
    assert norm(match) in norm(lck)
    assert re.search(r"match: '\^https://cube\\\.meituan\\\.com/topcube/api/toc/taskCenter/'", sck)
    assert "hostname = cube.meituan.com" in lck
    assert "- 'cube.meituan.com'" in sck
    assert "requires-body=true" in lck and "require-body: true" in sck

    # 脚本里用到的 store key 两侧一致
    js = (ROOT / "scripts" / "meituan-checkin.js").read_text(encoding="utf-8")
    cjs = (ROOT / "scripts" / "meituan-cookie.js").read_text(encoding="utf-8")
    for k in ("mt_checkin", "mt_checkin_notify_at"):
        assert k in js or k in cjs

    sys.path.insert(0, str(ROOT))
    from check import check_file, check_plugin
    for f, fn in ((STO, check_file), (SCK, check_file), (LPX, check_plugin), (LCK, check_plugin)):
        errors = fn(f)
        assert not errors, f"{f.name}: " + "\n".join(errors)
    print("meituan-signin overrides ok (cron + mitm parity)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
