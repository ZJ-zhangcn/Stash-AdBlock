#!/usr/bin/env python3
"""网易云音乐：Cookie 捕获插件 + 每日打卡定时脚本的基本一致性。"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIP = ROOT / "plugins" / "NeteaseVip.lpx"
CK = ROOT / "plugins" / "NeteaseCookie.lpx"
VIP_JS = ROOT / "scripts" / "netease-vip.js"
CK_JS = ROOT / "scripts" / "netease-cookie.js"


def main() -> int:
    vip, ck = VIP.read_text(encoding="utf-8"), CK.read_text(encoding="utf-8")
    vjs, cjs = VIP_JS.read_text(encoding="utf-8"), CK_JS.read_text(encoding="utf-8")

    # 打卡：cron 行必须指向本仓库的 scripts/netease-vip.js（Loon 合法写法：then script-path=）
    assert re.search(r'^cron "30 7 \* \* \*" then script-path="[^"]+scripts/netease-vip\.js"', vip, re.M), "cron 行不对"
    assert "netease-vip.js" in vjs or "vip-center-bff/task/sign" in vjs
    assert "vip-center-bff/task/sign" in vjs and "vipnewcenter/app/level/task/reward/getall" in vjs, "打卡/领取接口没打进去"
    assert "netease_cookie" in vjs, "脚本没读 netease_cookie"
    assert "require(" not in vjs and "node:" not in vjs, "打包产物混进了 Node 依赖"

    # Cookie 捕获：只在含 MUSIC_U 时写 netease_cookie，且 MitM 覆盖该 host
    assert "netease_cookie" in cjs and "MUSIC_U=" in cjs
    assert "interface3\\.music\\.163\\.com" in ck and "hostname = interface3.music.163.com" in ck
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
