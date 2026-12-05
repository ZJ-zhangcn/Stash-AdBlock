#!/usr/bin/env python3
"""Validate every Stash override in Stash/: structure, rule types, regexes.

Stdlib only. Stash is the authority on full YAML — this catches the parts that
fail silently (unknown rule type, uncompilable regex, bad rewrite action).
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
STASH = ROOT / "Stash"

# https://stash.wiki/en/rules/rule-types
RULE_TYPES = {
    "DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD", "DOMAIN-REGEX",
    "GEOIP", "IP-ASN", "IP-CIDR", "IP-CIDR6", "NETWORK", "PROTOCOL", "DST-PORT",
    "SRC-IP", "SRC-PORT", "RULE-SET", "GEOSITE", "PROCESS-NAME", "PROCESS-PATH",
    "SCRIPT", "AND", "OR", "NOT", "USER-AGENT", "URL-REGEX", "MATCH",
}

# https://stash.wiki/en/http-engine/rewrite
URL_ACTIONS = {"transparent", "302", "307", "reject", "reject-200", "reject-img",
               "reject-dict", "reject-array"}

# Metadata every override must carry, so it renders completely in the Stash list.
REQUIRED_FIELDS = ("name", "desc", "author", "homepage", "icon", "openUrl",
                   "category", "date", "version")

ITEM = re.compile(r"^\s*-\s*'(?P<v>[^']+)'\s*$")


def block(text: str, key: str) -> list[str]:
    """Collect the quoted list items under a `key:` section, at any indent."""
    out, inside, indent = [], False, 0
    for line in text.splitlines():
        s = line.strip()
        if s == f"{key}:":
            inside, indent = True, len(line) - len(line.lstrip())
            continue
        if not inside:
            continue
        m = ITEM.match(line)
        if m:
            out.append(m.group("v"))
        elif s and not s.startswith("#"):
            if len(line) - len(line.lstrip()) <= indent:
                break
    return out


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    errors = []

    if not re.search(r"^name:", text, re.M):
        errors.append("missing name:")
    if not re.search(r"^desc:", text, re.M):
        errors.append("missing desc:")

    for field in REQUIRED_FIELDS:
        if not re.search(rf"^{field}:\s*\S", text, re.M):
            errors.append(f"missing metadata: {field}")

    # Icons are self-hosted; the referenced file must exist in the repo.
    for m in re.finditer(r"^icon:\s*'?([^'\n]+)'?", text, re.M):
        name = m.group(1).rsplit("/", 1)[-1]
        if not (ROOT / "icons" / name).exists():
            errors.append(f"icon file not found in icons/: {name}")

    rules = block(text, "rules")
    for rule in rules:
        parts = rule.split(",")
        if parts[0] not in RULE_TYPES:
            errors.append(f"unsupported rule type: {rule}")
            continue
        if len(parts) < 3:
            errors.append(f"rule missing policy: {rule}")
            continue
        if parts[0] in ("DOMAIN-REGEX", "URL-REGEX"):
            try:
                re.compile(parts[1])
            except re.error as e:
                errors.append(f"bad {parts[0]} {parts[1]}: {e}")

    # http: script entries must reference a provider defined in script-providers.
    for m in re.finditer(r"-\s*name:\s*'?([\w.-]+)'?", text):
        prov = m.group(1)
        if not re.search(rf"^  {re.escape(prov)}:\s*$", text, re.M):
            errors.append(f"script not defined in script-providers: {prov}")

    for d in sorted({r for r in rules if rules.count(r) > 1}):
        errors.append(f"duplicate rule: {d}")

    for rw in block(text, "url-rewrite"):
        if rw.split(" ")[-1] not in URL_ACTIONS:
            errors.append(f"unknown url-rewrite action: {rw}")

    for br in block(text, "body-rewrite"):
        pattern, _, rest = br.partition(" ")
        try:
            re.compile(pattern)
        except re.error as e:
            errors.append(f"bad body-rewrite pattern {pattern}: {e}")
            continue
        action, _, program = rest.partition(" ")
        if action in ("request-jq", "response-jq"):
            errors.extend(compile_jq(program, br))

    return errors


def compile_jq(program: str, rule: str) -> list[str]:
    """Compile a jq program with the real binary — the only reliable check."""
    if not shutil.which("jq"):
        return []  # no jq on this machine, skip rather than false-fail
    r = subprocess.run(["jq", "-n", f"def _t: ({program}); 0"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return [f"jq compile failed for {rule[:60]}: {r.stderr.strip()[:120]}"]
    return []


def main() -> int:
    files = sorted(STASH.glob("*.stoverride"))
    if not files:
        print("no overrides found in Stash/")
        return 1

    failed = False
    for f in files:
        errors = check_file(f)
        if errors:
            failed = True
            print(f"FAIL {f.name}")
            for e in errors:
                print(f"  - {e}")
        else:
            print(f"ok   {f.name}")

    print(f"\n{len(files)} override(s) checked")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
