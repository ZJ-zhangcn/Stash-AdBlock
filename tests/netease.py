#!/usr/bin/env python3
"""网易云音乐：打卡插件 + Cookie 捕获开关插件（拆两个插件，开关=插件启停）。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIP = ROOT / "plugins" / "Netease.lpx"
CK = ROOT / "plugins" / "NeteaseCookie.lpx"
VIP_JS = ROOT / "scripts" / "netease-vip.js"
CK_JS = ROOT / "scripts" / "netease-cookie.js"


def main() -> int:
    vip, ck = VIP.read_text(encoding="utf-8"), CK.read_text(encoding="utf-8")
    vjs, cjs = VIP_JS.read_text(encoding="utf-8"), CK_JS.read_text(encoding="utf-8")

    # 两个插件都带图标；打卡只有 cron，不含 MITM
    assert "#!icon=https://zj-zhangcn.github.io/Stash-AdBlock/icons/Netease.jpg" in vip
    assert "#!icon=https://zj-zhangcn.github.io/Stash-AdBlock/icons/Netease.jpg" in ck
    assert (ROOT / "icons" / "Netease.jpg").exists()
    assert re.search(r'^cron "30 7 \* \* \*" then script-path="[^"]+scripts/netease-vip\.js', vip, re.M)
    assert "[MITM]" not in vip and "interface3" not in vip

    # Cookie 捕获插件：http-request + MitM，无 [Argument]
    assert "\n[Argument]" not in ck
    assert re.search(r"^http-request \^https:.*scripts/netease-cookie\.js", ck, re.M)
    assert "hostname = interface3.music.163.com" in ck

    # 脚本内容
    assert "vip-center-bff/task/sign" in vjs and "vipnewcenter/app/level/task/reward/getall" in vjs
    assert "netease_cookie" in vjs and "require(" not in vjs and "node:" not in vjs
    assert "netease_cookie_key" in cjs and "MUSIC_U=([^;]+)" in cjs and "netease_cookie_notify_at" in cjs

    # Stash 侧 parity：同一 cron 表达式、同一脚本、同一 MitM 主机
    sto = (ROOT / "Stash" / "Netease.stoverride").read_text(encoding="utf-8")
    sck = (ROOT / "Stash" / "NeteaseCookie.stoverride").read_text(encoding="utf-8")
    assert re.search(r"^      cron: '30 7 \* \* \*'$", sto, re.M)
    assert "scripts/netease-vip.js" in sto and "scripts/netease-cookie.js" in sck
    assert "- 'interface3.music.163.com'" in sck
    sys.path.insert(0, str(ROOT))
    from check import check_file
    for f in (ROOT / "Stash" / "Netease.stoverride", ROOT / "Stash" / "NeteaseCookie.stoverride"):
        errors = check_file(f)
        assert not errors, f"{f.name}: " + "\n".join(errors)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
