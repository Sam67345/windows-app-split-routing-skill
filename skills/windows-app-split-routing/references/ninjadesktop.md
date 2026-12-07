# NinjaDesktop on Windows

This workflow uses the local WebUI API exposed by the running NinjaDesktop client. It was checked against a client with separate system-proxy and TUN switches, rule overrides, and the connection list. Local UI schema and port can differ by version. Use the app UI if the helper reports an incompatible or unavailable endpoint.

## Read the current state

Use PowerShell and Python 3.9+ from the skill folder. Confirm the loopback UI port in the app; the helper uses 9190 by default. Place `--port` before the subcommand when needed. The helper uses only loopback requests and skips ambient HTTP proxy settings.

```powershell
Get-NetIPConfiguration | Where-Object IPv4DefaultGateway | Select-Object InterfaceAlias
Get-CimInstance Win32_Process -Filter "Name='ExampleApp.exe'" |
  Select-Object Name, ExecutablePath, ParentProcessId
python scripts/ninja_routing.py status --exe ExampleApp.exe
```

Read connection records alongside process paths. If matching is unavailable, verify the correct executable and that process matching is enabled before changing more settings. For unlabeled older TCP connections, look for a unique match between the record's source IP and source port and a Windows socket's local IP and local port. Use `Get-NetTCPConnection -State Established` and map the owning PID back to the app. Leave ambiguous sockets alone.

## Plan, apply, and verify

Replace `ExampleApp.exe` with the actual name. Repeat `--exe` for additional app executables. Use `--path-root "C:\Path\To\AppRuntime"` only for a directory dedicated to the selected app. The helper can match all executables under that root.

```powershell
python scripts/ninja_routing.py plan direct --exe ExampleApp.exe
python scripts/ninja_routing.py apply direct --exe ExampleApp.exe
python scripts/ninja_routing.py status --exe ExampleApp.exe
```

The action can be `direct`, `proxy` or `proxy-only`. For proxy actions, the default target is the client's current `GLOBAL` selection. To choose another existing group or node, add `--target "Group or node name"` to the plan and apply commands. Ensure the selection actually resolves to a remote node.

The helper adds app rules above any catch-all and switches to Rule mode if needed. For a single-app exception starting in Global or Direct mode, an explicit catch-all preserves the formerly active default. In Rule mode, ordinary exceptions preserve existing rules. A `proxy-only` policy puts a direct catch-all immediately after the selected app rules so prior rules below it are inactive. System proxy and TUN settings stay as configured.

Use the app normally or trigger a harmless request. Check `status` for a named process or app-specific path and its final chain. A rule alone proves configuration. New application traffic proves routing. Check successful responses, too. If a prior socket is still open on the wrong route, use the app's normal reconnect or, after verifying the rule, target only the app's existing wrong-route connections:

```powershell
python scripts/ninja_routing.py reconnect direct --exe ExampleApp.exe
```

Use `reconnect proxy` for a proxy action. This can briefly interrupt in-flight app requests. For a connection that can only be attributed by a unique Windows socket match, use the NinjaDesktop connection list to close that exact connection. A successful close is followed by fresh traffic and another `status` check.

## Undo

The helper prints the path to a local JSON backup before changing rules. Keep it local. Restore takes the exact path and refuses to overwrite routing that has changed since the recorded operation:

```powershell
python scripts/ninja_routing.py restore "C:\Path\To\ninja-...json"
```

In the app UI, use **Rules** or **Overrides → Rules** to place the specific process rules first, then set **Rule** mode. For a policy affecting all other apps, configure the intended default explicitly. Returning to **Global** or **Direct** mode bypasses process rules.
