# When a correctly routed app still stalls

Separate route from application health. Look for new errors and timestamps in app logs, and compare them with the client's live connection records. Classify DNS, connect, TLS, authentication, or service errors. A public URL returning HTTP 200 by itself proves reachability of that endpoint, with the app's actual successful sync, heartbeat or feature call providing stronger evidence.

## Targeted fake-IP handling

An address in the client's fake-IP range, commonly `198.18.0.0/16`, can be expected with TUN. Change DNS only when failures consistently involve particular mapped addresses and a hostname-level test supports the diagnosis. Identify the exact hostnames from the app logs or a DNS query against the current local resolver. Under NinjaDesktop, the actual DNS address is visible through `Get-DnsClientServerAddress`; don't assume that a specific address or port is universal.

For a Mihomo client, add only the affected hostnames to the fake-IP filter through the supported configuration editor. Preserve other existing entries. In blacklist mode, append exact hostnames; in rule mode, insert `DOMAIN,<host>,real-ip` before broad matches. If the client uses whitelist mode, consult that client's merge/override behavior before editing. Keep a copy of the previous setting and verify the change does not affect unrelated DNS. [Mihomo DNS configuration](https://wiki.metacubex.one/en/config/dns/)

For NinjaDesktop builds with **Overrides → Script**, a small JavaScript transform can append to the existing filter instead of replacing it. Use the app's test and save workflow. If a script already exists, preserve it and inspect how it composes with this edit.

```javascript
function main(config) {
  const hosts = ["service.example.com"]; // Replace with observed exact hostnames.
  const dns = config.dns || {};
  const mode = dns["fake-ip-filter-mode"] || "blacklist";
  const existing = dns["fake-ip-filter"] || [];
  if (mode === "rule") {
    const exceptions = hosts.map((host) => "DOMAIN," + host + ",real-ip");
    dns["fake-ip-filter"] = exceptions.concat(existing);
  } else if (mode === "blacklist") {
    dns["fake-ip-filter"] = existing.concat(hosts.filter((host) => !existing.includes(host)));
  } else {
    throw new Error("Inspect the current DNS filter mode before applying.");
  }
  config.dns = dns;
  return config;
}
```

After reload, verify that the two queries you care about behave as expected: the affected hostname resolves to a real address, and an unrelated control hostname retains the previous DNS behavior. Allow for cached answers or refresh the app's connection when needed. Verify the actual app resumes activity and still uses its requested route. Revert the DNS edit if it fails to improve the measured issue.
