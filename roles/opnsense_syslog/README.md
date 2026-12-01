# opnsense_syslog

Declares the remote syslog destinations of an OPNsense firewall through its REST API.

## Requirements

A reachable OPNsense REST API and an API key allowed to manage the syslog service; the endpoint and the credentials are those of the `opnsense_api` role.

## What it does

- Creates or corrects each destination of `opnsense_syslog_destinations`, matched on its description, then applies the syslog service.
- Nothing is deleted. Without `opnsense_api_manage` the role reads and reports.

## Variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `opnsense_syslog_destinations` | `[]` | List of `{description, hostname, port, transport, facility, level, program}`; `transport` is `udp4`, `udp6`, `tcp4` or `tcp6`, so a dual-stack target needs one entry per family. |

| `opnsense_syslog_reconfigure` | `false` | Reconfigures the syslog service even when nothing changed. A node of a pair that received its destinations through configuration sync keeps an empty destination file until then, so it sends nothing; set it for that node, once, and not for the node that writes the destinations. |

## Dependencies

`opnsense_api`.

## Example

```yaml
opnsense_syslog_destinations:
  - {description: "Log collector IPv4", hostname: collector.example.org, port: 514, transport: udp4}
  - {description: "Log collector IPv6", hostname: collector.example.org, port: 514, transport: udp6}
```

## Tested

Run for real on a pair of OPNsense firewalls: both destinations were created, read back on both nodes, and the node that wrote them sends messages in both address families. The other node held the destinations but sent nothing until its service was reconfigured with `opnsense_syslog_reconfigure`.

## License

MIT. See `LICENSE`.
