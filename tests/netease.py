#!/usr/bin/env python3
"""网易云音乐插件：单插件（定时打卡 + Cookie 捕获开关 + 图标）一致性。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "Netease.lpx"
VIP_JS = ROOT / "scripts" / "netease-vip.js"
CK_JS = ROOT / "scripts" / "netease-cookie.js"


def main() -> int:
    p = PLUGIN.read_text(encoding="utf-8")
    vjs, cjs = VIP_JS.read_text(encoding="utf-8"), CK_JS.read_text(encoding="utf-8")

    # 只有一个插件文件，带图标，且同时含 cron 打卡与 Cookie 捕获脚本
    assert not (ROOT / "plugins" / "NeteaseVip.lpx").exists()
    assert not (ROOT / "plugins" / "NeteaseCookie.lpx").exists()
    assert "#!icon=https://zj-zhangcn.github.io/Stash-AdBlock/icons/Netease.jpg" in p
    assert (ROOT / "icons" / "Netease.jpg").exists()
    assert re.search(r'^cron "30 7 \* \* \*" then script-path="[^"]+scripts/netease-vip\.js"', p, re.M)
    assert re.search(r"^http-request \^https:.*scripts/netease-cookie\.js", p, re.M)
    assert "hostname = interface3.music.163.com" in p

    # 开关：默认关，脚本读 $argument.cookie_capture
    assert re.search(r"^cookie_capture = switch,false,type=boolean", p, re.M)
    assert "cookie_capture" in cjs and "netease_cookie" in cjs and "MUSIC_U=" in cjs

    # 打卡脚本内容
    assert "vip-center-bff/task/sign" in vjs and "vipnewcenter/app/level/task/reward/getall" in vjs
    assert "netease_cookie" in vjs and "require(" not in vjs and "node:" not in vjs
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
