"""Inspect and change per-app rules through NinjaDesktop's local UI API."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import ntpath
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Api:
    def __init__(self, port):
        self.port = port
        self.base = f"http://127.0.0.1:{port}"
        self.opener = build_opener(ProxyHandler({}), NoRedirects())

    def call(self, route, method="GET", body=None):
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        request = Request(
            self.base + route,
            method=method,
            data=data,
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        try:
            with self.opener.open(request, timeout=15) as response:
                value = json.load(response)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            raise RuntimeError(f"NinjaDesktop {method} {route}: {exc}") from exc
        if not isinstance(value, dict):
            raise RuntimeError(f"Unexpected NinjaDesktop response at {route}")
        if value.get("error") or value.get("reload_error"):
            raise RuntimeError(f"NinjaDesktop rejected {method} {route}")
        return value

    def state(self):
        mode = self.call("/api/mode").get("mode")
        rules = self.call("/api/overrides/rules").get("rules")
        if mode not in {"global", "direct", "rule"} or not isinstance(rules, list):
            raise RuntimeError("This control port does not expose the expected mode and rules")
        return {"mode": mode, "rules": rules}

    def rules(self, rules):
        result = self.call("/api/overrides/rules", "PUT", {"rules": rules})
        if result.get("applied") is not True:
            raise RuntimeError("The rule update did not report a successful hot reload")

    def mode(self, mode):
        self.call("/api/mode", "PUT", {"mode": mode})


def output(data):
    print(json.dumps(data, ensure_ascii=True, indent=2))


def rule(kind, value, target):
    return {"type": kind, "payload": value, "proxy": target, "enabled": True}


def rule_signature(value):
    return (
        value["type"].upper(),
        value.get("payload") or "",
        value["proxy"],
        value.get("enabled", True),
    )


def signatures(rules):
    return [rule_signature(value) for value in rules]


def states_match(first, second):
    return first["mode"] == second["mode"] and signatures(first["rules"]) == signatures(second["rules"])


def exe_name(name):
    if not re.fullmatch(r'[^\\/:,*?"<>|\x00-\x1f]+\.exe', name, re.I):
        raise argparse.ArgumentTypeError("Use a confirmed .exe basename, without its path")
    return name


def path_root(value):
    root = ntpath.normpath(value)
    drive, tail = ntpath.splitdrive(root)
    if (
        not re.fullmatch("[A-Za-z]:", drive)
        or not tail.startswith("\\")
        or tail == "\\"
        or re.search(r'[,;"*?<>|\x00-\x1f]', tail)
    ):
        raise argparse.ArgumentTypeError("Use a dedicated absolute Windows application directory")
    return root


def path_pattern(root):
    components = root.split("\\")
    return "(?i)^" + r"[\\/]".join(map(re.escape, components)) + r"[\\/]"


def owned(meta, names, roots):
    name = ntpath.basename(meta.get("process") or "").casefold()
    path = ntpath.normcase(meta.get("processPath") or "")
    return name in names or any(path.startswith(ntpath.normcase(root) + "\\") for root in roots)


def desired_rules(current, names, roots, action, target):
    app_rules = [rule("PROCESS-NAME", name, target) for name in names]
    app_rules.extend(rule("PROCESS-PATH-REGEX", path_pattern(root), target) for root in roots)
    replaced = {(value["type"], value["payload"].casefold()) for value in app_rules}
    old = [
        value for value in current["rules"]
        if (value["type"].upper(), (value.get("payload") or "").casefold()) not in replaced
    ]
    if action == "proxy-only" or current["mode"] == "direct":
        fallback = [rule("MATCH", "", "DIRECT")]
    elif current["mode"] == "global":
        fallback = [rule("MATCH", "", "GLOBAL")]
    else:
        fallback = []
    if fallback and old and rule_signature(old[0]) == rule_signature(fallback[0]):
        old = old[1:]
    return app_rules + fallback + old, len(app_rules + fallback)


def make_plan(api, args):
    if args.action == "direct" and args.target is not None:
        raise RuntimeError("--target only applies to proxy actions")
    target = "DIRECT" if args.action == "direct" else args.target or "GLOBAL"
    if args.action != "direct":
        proxies = api.call("/api/nodes").get("proxies", {})
        if target not in proxies:
            raise RuntimeError("Select a proxy or strategy group present in the current node list")
        selected = target
        visited = set()
        while selected in proxies and selected not in visited:
            visited.add(selected)
            item = proxies[selected]
            if selected.upper() in {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"} or (
                str(item.get("type", "")).lower() in {"direct", "reject", "pass"}
            ):
                raise RuntimeError("The selected proxy currently resolves to a direct or blocking route")
            if not item.get("now"):
                break
            selected = item["now"]
    current = api.state()
    rules, prefix_length = desired_rules(current, args.exe, args.path_root, args.action, target)
    return current, {"mode": "rule", "rules": rules}, prefix_length


def save_backup(api, before, after):
    base = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "AppSplitRouting" / "backups"
    base.mkdir(parents=True, exist_ok=True)
    name = datetime.now(timezone.utc).strftime("ninja-%Y%m%dT%H%M%S")
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", prefix=name + "-", suffix=".json", dir=base, delete=False
    ) as file:
        json.dump({"schema": 1, "port": api.port, "before": before, "after": after}, file, indent=2)
        return Path(file.name)


def effective_prefix(api, expected, count):
    effective = api.call("/api/rules").get("rules")
    if not isinstance(effective, list) or len(effective) < count:
        raise RuntimeError("The running core does not show the requested rule prefix")
    for actual, planned in zip(effective[:count], expected[:count]):
        expected_line = ",".join(filter(None, (planned["type"], planned["payload"], planned["proxy"])))
        if actual.get("line") != expected_line:
            raise RuntimeError("The running core reports a different rule order or target")


def replace_state(api, before, after, prefix_length=0):
    if not states_match(api.state(), before):
        raise RuntimeError("Routing changed during inspection. Run a new plan")
    changed_rules = signatures(before["rules"]) != signatures(after["rules"])
    changed_mode = before["mode"] != after["mode"]
    try:
        if changed_rules:
            api.rules(after["rules"])
        if prefix_length:
            effective_prefix(api, after["rules"], prefix_length)
        if changed_mode:
            api.mode(after["mode"])
        if not states_match(api.state(), after):
            raise RuntimeError("Saved routing did not match the planned state")
    except (RuntimeError, KeyError, TypeError) as original:
        observed = api.state()
        known_rules = (signatures(before["rules"]), signatures(after["rules"]))
        if signatures(observed["rules"]) not in known_rules or observed["mode"] not in {
            before["mode"], after["mode"]
        }:
            raise RuntimeError("Routing changed independently. Inspect current state and the backup") from original
        if signatures(observed["rules"]) != signatures(before["rules"]):
            api.rules(before["rules"])
        if observed["mode"] != before["mode"]:
            api.mode(before["mode"])
        if not states_match(api.state(), before):
            raise RuntimeError("Rollback verification failed. Inspect current state and the backup") from original
        raise RuntimeError(f"{original}. Prior routing restored") from original


def status(api, args):
    current = api.state()
    config = api.call("/api/config")
    matches = Counter()
    for item in api.call("/api/connections").get("connections") or []:
        meta = item.get("metadata") or {}
        if owned(meta, {name.casefold() for name in args.exe}, args.path_root):
            chain = item.get("chains") or []
            matches[(meta.get("process") or "(path match)", item.get("rule") or "", " > ".join(chain))] += 1
    output({
        "mode": current["mode"],
        "system_proxy": config.get("system_proxy"),
        "tun": config.get("tun_mode"),
        "matching_overrides": [
            value for value in current["rules"] if value["type"].upper() == "MATCH"
            or owned({"process": value.get("payload")}, {name.casefold() for name in args.exe}, [])
            or value.get("payload") in [path_pattern(root) for root in args.path_root]
        ],
        "connections": [
            {"process": process, "rule": matched, "chain": chain, "count": count}
            for (process, matched, chain), count in sorted(matches.items())
        ],
    })


def reconnect(api, args):
    names = {name.casefold() for name in args.exe}
    targets = []
    for item in api.call("/api/connections").get("connections") or []:
        if not owned(item.get("metadata") or {}, names, args.path_root):
            continue
        chain = {part.upper() for part in item.get("chains") or []}
        if not chain or not item.get("id"):
            continue
        wrong_route = ("DIRECT" not in chain) if args.expected == "direct" else ("DIRECT" in chain)
        if wrong_route:
            targets.append(item["id"])
    for connection in targets:
        api.call("/api/connections/close", "POST", {"id": connection})
    remaining = {item.get("id") for item in api.call("/api/connections").get("connections") or []}
    output({"close_requests": len(targets), "still_listed": len(set(targets) & remaining)})


def add_targets(parser):
    parser.add_argument("--exe", type=exe_name, action="append", default=[])
    parser.add_argument("--path-root", type=path_root, action="append", default=[])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=9190, help="NinjaDesktop's confirmed loopback UI port")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "apply"):
        cmd = commands.add_parser(name)
        cmd.add_argument("action", choices=("direct", "proxy", "proxy-only"))
        cmd.add_argument("--target", help="Existing proxy or group; defaults to GLOBAL")
        add_targets(cmd)
    add_targets(commands.add_parser("status"))
    cmd = commands.add_parser("reconnect")
    cmd.add_argument("expected", choices=("direct", "proxy"))
    add_targets(cmd)
    commands.add_parser("restore").add_argument("backup", type=Path)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("The port must be between 1 and 65535")
    if args.command in {"plan", "apply", "reconnect"} and not (args.exe or args.path_root):
        parser.error("Supply at least one verified --exe or --path-root")
    api = Api(args.port)
    try:
        if args.command == "status":
            status(api, args)
        elif args.command == "restore":
            saved = json.loads(args.backup.read_text(encoding="utf-8"))
            if saved.get("schema") != 1 or saved.get("port") != args.port:
                raise RuntimeError("The backup does not match this local NinjaDesktop endpoint")
            replace_state(api, saved["after"], saved["before"])
            output({"restored_mode": api.state()["mode"]})
        elif args.command == "reconnect":
            reconnect(api, args)
        else:
            before, after, count = make_plan(api, args)
            output({"previous_mode": before["mode"], "new_mode": after["mode"], "priority_rules": after["rules"][:count]})
            if args.command == "apply" and not states_match(before, after):
                backup = save_backup(api, before, after)
                output({"backup": str(backup)})
                replace_state(api, before, after, count)
                output({"applied": True})
            elif args.command == "apply":
                effective_prefix(api, after["rules"], count)
                output({"applied": False, "already_configured": True})
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Routing operation stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
