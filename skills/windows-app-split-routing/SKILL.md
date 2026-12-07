---
name: windows-app-split-routing
description: Configure and verify Windows per-app proxy and VPN split routing. Use when asked to make an app bypass a proxy and use the local Wi-Fi, route a specific app through a proxy, or proxy only selected apps. Also troubleshoot apps that still time out after routing changes.
---

# Windows app split routing

Use the installed client and the active Windows network. Identify the actual executable and its network helpers, change the requested route, and verify new traffic. “Direct” means the local uplink without a remote proxy node. In a TUN-based client, direct traffic can still appear in the client’s connection table.

1. **Determine the requested policy.** An app set to *direct* or *proxy* is an exception to the current policy for other apps. *Only these apps use the proxy* changes the default for other apps to direct. Preserve the active node unless the request changes it. The router’s default direct path follows the available local uplink. Claim Wi-Fi only after confirming WLAN is the intended uplink.
2. **Identify the real process.** Inspect shortcut targets and running processes. Use connection metadata to find helpers that make connections. Use a verified app-specific path or directory for a bundled generic helper such as `node.exe`. Shared runtime executable names can route unrelated programs.
3. **Choose the client workflow.** For NinjaDesktop on Windows with its local control API available, read [NinjaDesktop](references/ninjadesktop.md). Otherwise read [Other clients](references/other-clients.md). Prefer the installed client's documented controls. Windows system proxy and a VPN/TUN route are separate layers.
4. **Apply and verify.** Check rule precedence and the behavior of unmatched traffic. Observe new app connections and confirm the egress route and successful application activity separately. If old connections are still using their old route, reconnect only the identified app connections, or restart the app when that will preserve the user's work. An idle app or a router without process telemetry limits what can be verified.
5. **Follow through on failures.** When the route is right but the app still times out, inspect its recent network errors. Read [Connectivity checks](references/connectivity.md) for DNS and virtual-address cases. Keep the requested route in place while diagnosing and keep any fix scoped to the affected app or destinations.

Report the programs or helpers covered, the resulting default route when it matters, what live traffic or app behavior was verified, and any verification gaps. Keep account details, credentials, browsing destinations and log contents out of normal reports.
