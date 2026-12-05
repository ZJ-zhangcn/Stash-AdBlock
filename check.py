#!/usr/bin/env python3
"""Validate every Stash override in Stash/: structure, rule types, regexes.

Stdlib only. Stash is the authority on full YAML — this catches the parts that
fail silently (unknown rule type, uncompilable regex, bad rewrite action).
"""
import re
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

ITEM = re.compile(r"^\s*-\s*'(?P<v>[^']+)'\s*$")


def block(text: str, key: str) -> list[str]:
    """Collect the quoted list items under a top-level `key:` section."""
    out, inside = [], False
    for line in text.splitlines():
        stripped = line.rstrip()
        if stripped == f"{key}:":
            inside = True
            continue
        if inside:
            m = ITEM.match(line)
            if m:
                out.append(m.group("v"))
            elif stripped and not line.lstrip().startswith("#") and not line.startswith(" "):
                break
    return out


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    errors = []

    if not re.search(r"^name:", text, re.M):
        errors.append("missing name:")
    if not re.search(r"^desc:", text, re.M):
        errors.append("missing desc:")

    rules = block(text, "rules")
    for rule in rules:
        parts = rule.split(",")
        if parts[0] not in RULE_TYPES:
            errors.append(f"unsupported rule type: {rule}")
            continue
        if len(parts) < 3:
            errors.append(f"rule missing policy: {rule}")
            continue
        if parts[0] == "DOMAIN-REGEX":
            try:
                re.compile(parts[1])
            except re.error as e:
                errors.append(f"bad DOMAIN-REGEX {parts[1]}: {e}")

    for d in sorted({r for r in rules if rules.count(r) > 1}):
        errors.append(f"duplicate rule: {d}")

    for rw in block(text, "url-rewrite"):
        if rw.split(" ")[-1] not in URL_ACTIONS:
            errors.append(f"unknown url-rewrite action: {rw}")

    return errors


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
