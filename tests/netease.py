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

    # 不靠 [Argument] 开关（Loon 不给 http-request 脚本传 $argument）：Cookie 变了就自动写并通知
    assert "[Argument]" not in p
    assert "netease_cookie" in cjs and "MUSIC_U=" in cjs and "netease_cookie_key" in cjs and "MUSIC_U=([^;]+)" in cjs

    # 打卡脚本内容
    assert "vip-center-bff/task/sign" in vjs and "vipnewcenter/app/level/task/reward/getall" in vjs
    assert "netease_cookie" in vjs and "require(" not in vjs and "node:" not in vjs
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
