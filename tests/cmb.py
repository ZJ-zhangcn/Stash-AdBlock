from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parents[1]
OVERRIDE = ROOT / "Stash" / "CMB.stoverride"
PLUGIN = ROOT / "plugins" / "CMB.lpx"
SCRIPT = ROOT / "scripts" / "cmb-getmarketconfig.js"


def run_script(body: str) -> dict:
    harness = """
const script = process.argv[1];
const body = process.argv[2];
global.$response = {body};
global.$done = (value) => process.stdout.write(JSON.stringify(value));
require(script);
"""
    result = subprocess.run(
        ["node", "-e", harness, str(SCRIPT), body],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def main() -> int:
    stash = OVERRIDE.read_text(encoding="utf-8")
    plugin = PLUGIN.read_text(encoding="utf-8")
    script = SCRIPT.read_text(encoding="utf-8")
    assert "mbappinitads" in stash and "mbappinitads" in plugin
    assert "getmarketconfig" in stash and "getmarketconfig" in plugin
    assert "RcmCommonLog.MarketingPage=[]" in stash
    assert "RcmCommonLog" in script
    assert "webappcfg.paas.cmbchina.com" in stash and "webappcfg.paas.cmbchina.com" in plugin

    pattern = re.search(r"URL-REGEX,([^,]+),REJECT", stash)
    assert pattern, "missing CMB asset rule"
    assert re.search(pattern.group(1), "https://s3gw.cmbimg.cn/lr4504-mbappinitads-prd-1255000108/a.png")
    assert not re.search(pattern.group(1), "https://s3gw.cmbimg.cn/lr4504-home-prd/banner.png")

    payload = {
        "MarketingPage": {"Enable": True, "ImageInfo": [{"url": "ad"}]},
        "RcmCommonLog": {"MarketingPage": ["impression"], "Other": [1]},
        "FloatWindow": {"Enable": True},
    }
    raw = json.dumps(payload, separators=(",", ":"))
    out = json.loads(run_script(raw)["body"])
    assert out["MarketingPage"] == {"Enable": False, "ImageInfo": []}
    assert out["RcmCommonLog"] == {"MarketingPage": [], "Other": [1]}
    assert out["FloatWindow"] == {"Enable": True}

    encoded = quote(raw, safe="")
    encoded_out = run_script(encoded)["body"]
    assert json.loads(unquote(encoded_out)) == out
    assert run_script(json.dumps({"FloatWindow": {"Enable": True}})) == {}
    assert run_script("not-json") == {}

    print("cmb overrides ok (asset rule, JSON/encoded response parity)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
