#!/usr/bin/env python3
"""Validate every Stash override in Stash/: structure, rule types, regexes.

Stdlib only. Stash is the authority on full YAML — this catches the parts that
fail silently (unknown rule type, uncompilable regex, bad rewrite action).
"""
import json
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

PLUGINS = ROOT / "plugins"
SCRIPTS = ROOT / "scripts"

# https://loon0x00.github.io/docs/Rule/ —— Loon 没有 DOMAIN-REGEX，域名正则只能逐条列成 DOMAIN。
LOON_RULE_TYPES = {
    "DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD",
    "IP-CIDR", "IP-CIDR6", "GEOIP", "IP-ASN", "RULE-SET",
    "URL-REGEX", "USER-AGENT", "PORT", "DEST-PORT", "PROTOCOL", "PROCESS-NAME",
    "AND", "OR", "NOT", "FINAL",
}
LOON_SECTIONS = {"General", "Rule", "Rewrite", "Script", "MitM", "Host", "Argument", "Plugin"}

# 本地脚本 / CDN 脚本的引用前缀，命中时按仓库相对路径检查文件是否存在。
OWN_SCRIPT_PREFIXES = (
    "https://zj-zhangcn.github.io/Stash-AdBlock/",
    "https://cdn.jsdelivr.net/gh/ZJ-zhangcn/Stash-AdBlock@main/",
    "https://raw.githubusercontent.com/ZJ-zhangcn/Stash-AdBlock/main/",
)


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
        if not re.search(rf"^  '?{re.escape(prov)}'?:\s*$", text, re.M):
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
        if action in ("request-replace-regex", "response-replace-regex"):
            # 替换参数按空格两两配对；CSS/HTML 里的空格会把一条规则切成奇数段，
            # Stash 导入时直接报语法错误（或静默配错替换对）。
            toks = program.split(" ")
            if len(toks) % 2:
                errors.append(
                    f"body-rewrite 替换参数为奇数({len(toks)})，空格会破坏配对: {br[:90]}"
                )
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


def parse_lpx(text: str):
    """Split a .lpx into #! headers and [Section] line lists."""
    headers, sections, cur = {}, {}, None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"^\[(.+)\]$", s)
        if m:
            cur = m.group(1).strip()
            sections.setdefault(cur, [])
            continue
        if cur:
            sections[cur].append(s)
    for m in re.finditer(r"^#!([\w-]+)\s*=\s*(.+)$", text, re.M):
        headers[m.group(1)] = m.group(2).strip()
    return headers, sections


def mitm_hosts(sections: dict) -> list[str]:
    hosts = []
    for line in sections.get("MitM", []):
        if line.lower().startswith("hostname"):
            hosts += [h.strip() for h in line.partition("=")[2].split(",") if h.strip()]
    return hosts


def mitm_covers(host: str, hosts: list[str]) -> bool:
    for h in hosts:
        if h == host:
            return True
        if h.startswith("*.") and host.endswith(h[1:]):
            return True
    return False


def pattern_host(pattern: str):
    """Literal host from `^https://host/path`, or None when it is not a literal.

    可选的子域组（`([a-z]?[a-z]?[a-z]?\.)?`）先剥掉再取主机名，
    否则会把整段正则当成主机，导致 MitM 覆盖检查误报。
    """
    m = re.match(r"\^?https?://([^/]+)", pattern.replace("\\/", "/"))
    if not m:
        return None
    host = re.sub(r"\([^)]*\)\??", "", m.group(1))
    host = host.replace("\\.", ".").strip(".")
    if re.search(r"[\\^$*+?\[\]{}|()]", host):
        return None
    return host


def check_plugin(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    headers, sections = parse_lpx(text)
    errors = []

    for key in ("name", "desc", "author"):
        if not headers.get(key):
            errors.append(f"missing #!{key}")
    # openUrl/category 是 Stash 的字段，Loon 用 #!tag
    for m in re.finditer(r"^#!(openUrl|category)\s*=", text, re.M):
        errors.append(f"Stash-only header #!{m.group(1)}")
    for name in sections:
        if name not in LOON_SECTIONS:
            errors.append(f"unknown section [{name}]")
    # 只查规则行，注释里提到 "no-track" 是在解释为什么不带，不该误判
    if any("no-track" in l for l in sections.get("Rule", []) if not l.strip().startswith("#")):
        errors.append("no-track is Stash-only: Loon 会把整条规则判为非法")

    hosts = mitm_hosts(sections)
    seen = set()
    for line in sections.get("Rule", []):
        # 逻辑规则含逗号嵌套，不能按逗号切：取末段为策略，子规则类型用正则逐个校验。
        if line.split(",", 1)[0].strip() in ("AND", "OR", "NOT"):
            if not line.rsplit(",", 1)[-1].strip():
                errors.append(f"rule missing policy: {line}")
            for sub in re.findall(r"\(([A-Z][A-Z0-9-]*),", line):
                if sub not in LOON_RULE_TYPES:
                    errors.append(f"unsupported Loon rule type: {sub} in {line}")
            if line in seen:
                errors.append(f"duplicate rule: {line}")
            seen.add(line)
            continue
        parts = [p.strip() for p in line.split(",")]
        rtype = parts[0]
        if rtype not in LOON_RULE_TYPES:
            errors.append(f"unsupported Loon rule type: {line}")
            continue
        if len(parts) < 3:
            errors.append(f"rule missing policy: {line}")
            continue
        if line in seen:
            errors.append(f"duplicate rule: {line}")
        seen.add(line)
        if rtype == "URL-REGEX":
            try:
                re.compile(parts[1])
            except re.error as e:
                errors.append(f"bad URL-REGEX {parts[1]}: {e}")
            host = pattern_host(parts[1])
            scheme = parts[1].replace("\\/", "/").lstrip("^").lower()
            if host and scheme.startswith("https://") and not mitm_covers(host, hosts):
                errors.append(f"URL-REGEX 需要解密 {host}，但 [MitM] 里没有")
        if len(parts) > 3 and parts[3] not in ("no-resolve",):
            errors.append(f"unknown rule option: {parts[3]}")

    for line in sections.get("Script", []):
        # 新版 Script 语法（Loon 3.5.1/983+）：`<req|res> if … then script("…") with …`
        if re.match(r"^(request|response|generic|network-changed)\s+if\s", line) or line.startswith("cron "):
            # cron 的合法写法是 `cron "..." then script-path="...", tag=...`（loon_script_validate 实测）；
            # 请求类脚本仍是 `script("...")`。
            m = re.search(r'script\(\s*"([^"]+)"', line) or re.search(r'script-path="?([^,"]+)', line)
            if not m:
                errors.append(f"script() 缺路径: {line[:60]}")
                continue
            guard = line.partition(" then ")[0]
            if line.startswith("response if ") and "${url}" not in guard:
                errors.append(f"response script 缺 URL Guard: {line[:60]}")
            gm = re.search(r"\$\{url\}\s*~=\s*/(.+?)/", guard)
            host = pattern_host(gm.group(1)) if gm else None
            if host and not mitm_covers(host, hosts):
                errors.append(f"脚本匹配 {host}，但 [MitM] 里没有")
            url = m.group(1)
        elif "script-path" in line:
            m = re.match(r"^(http-response|http-request)\s+(\S+)", line)
            if m:
                host = pattern_host(m.group(2))
                if host and not mitm_covers(host, hosts):
                    errors.append(f"脚本匹配 {host}，但 [MitM] 里没有")
            sm = re.search(r'script-path="?([^,"]+)', line)
            url = (sm.group(1) if sm else "").strip()
        else:
            errors.append(f"unrecognised script line: {line[:60]}")
            continue
        local = None
        for pre in OWN_SCRIPT_PREFIXES:
            if url.startswith(pre):
                local = url[len(pre):].split("?", 1)[0]  # 允许 ?v=N 破 Loon 脚本缓存
                break
        if local is None and "://" not in url:
            local = url
        if local and not (ROOT / local).exists():
            errors.append(f"script not found: {local}")

    return errors


def check_js() -> list[str]:
    """Run the repo's node self-checks (scripts/test_*.js)."""
    tests = sorted(SCRIPTS.glob("test_*.js"))
    if not tests or not shutil.which("node"):
        return []
    errors = []
    for t in tests:
        r = subprocess.run(["node", str(t)], capture_output=True, text=True)
        if r.returncode != 0:
            tail = (r.stderr.strip() or r.stdout.strip()).splitlines()
            errors.append(f"{t.name} failed: {tail[-1][:160] if tail else 'no output'}")
    return errors


def check_py_tests() -> list[str]:
    """Run tests/*.py (响应回放这类语义检查，jq 能编译不代表改对了)。"""
    tests = sorted((ROOT / "tests").glob("*.py"))
    errors = []
    for t in tests:
        r = subprocess.run([sys.executable, str(t)], capture_output=True, text=True)
        if r.returncode != 0:
            tail = (r.stderr.strip() or r.stdout.strip()).splitlines()
            errors.append(f"tests/{t.name} failed: {tail[-1][:160] if tail else 'no output'}")
    return errors


def check_site() -> list[str]:
    """site/plugins.json 必须与覆写/插件元数据一致，否则页面会显示过期信息。"""
    out = ROOT / "site" / "plugins.json"
    if not out.exists():
        return ["site/plugins.json missing: run python3 gen_site.py"]
    sys.path.insert(0, str(ROOT))
    import gen_site  # noqa: E402  (本地脚本，依赖仓库路径)
    if json.loads(out.read_text(encoding="utf-8")) != gen_site.build():
        return ["site/plugins.json is stale: run python3 gen_site.py"]
    return []


def report(label: str, errors: list[str]) -> bool:
    if errors:
        print(f"FAIL {label}")
        for e in errors:
            print(f"  - {e}")
        return True
    print(f"ok   {label}")
    return False


def main() -> int:
    files = sorted(STASH.glob("*.stoverride"))
    if not files:
        print("no overrides found in Stash/")
        return 1

    failed = False
    for f in files:
        failed |= report(f.name, check_file(f))

    plugins = sorted(PLUGINS.glob("*.lpx"))
    for p in plugins:
        failed |= report(f"plugins/{p.name}", check_plugin(p))

    failed |= report("scripts", check_js())
    failed |= report("tests", check_py_tests())
    failed |= report("site", check_site())

    # 单个 App 可以先只写 Stash 版，Loon 版跟进前只提示，不判失败
    for f in files:
        if not (PLUGINS / f"{f.stem}.lpx").exists():
            print(f"warn parity {f.stem}: no plugins/{f.stem}.lpx")

    print(f"\n{len(files)} override(s), {len(plugins)} plugin(s) checked")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
