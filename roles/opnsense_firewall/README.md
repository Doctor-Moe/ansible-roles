# opnsense_firewall

Reads, and manages declared aliases of, an OPNsense firewall through its
REST API.

The role runs on the control node and only talks to the API. By default it
reads: it lists the aliases and, if asked, keeps a copy of them. With
`opnsense_firewall_manage: true` it creates the declared aliases that are
missing and corrects those whose content or description differs. It never
deletes an alias, never touches one that is not declared, and never changes
the type of an existing one (a mismatch stops the run). With `--check` it
lists what it would do and sends nothing.

## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit firewall aliases.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`. The essential ones:

| Variable | Meaning |
|---|---|
| `opnsense_firewall_api_host`, `_api_port` | Where the API answers. |
| `opnsense_firewall_api_key`, `_api_secret` | API credentials. |
| `opnsense_firewall_validate_certs` | Check the certificate (default `true`). |
| `opnsense_firewall_manage` | Write what is declared (default `false`). |
| `opnsense_firewall_remove_legacy_rules` | With `opnsense_firewall_manage`, delete the old-type filter rules (factory "allow LAN to any" rules) so the migration assistant disappears; nothing is converted (default `false`). Outbound NAT rules of the old type are not touched. |
| `opnsense_firewall_rules_absent` | Descriptions of rules deleted when present, after the declared rules are written (with `opnsense_firewall_manage`): factory rules that pass a whole interface ahead of every declared rule. Default `[]`. |
| `opnsense_firewall_snapshot_file` | Where to keep a copy of the aliases read. |
| `opnsense_firewall_aliases` | The declared aliases. |

An alias is `{name, type, content: [], descr, update_freq, opnsense: {}}`,
declared without reference to a particular firewall:

| `type` | OPNsense alias type |
|---|---|
| `host` | Host(s) |
| `network` | Network(s) |
| `port` | Port(s) |
| `url` | URL Table (IPs) |
| `url_json` | URL Table in JSON format (IPs) |
| `mac` | MAC address(es), resolved to the addresses seen in the ARP and NDP tables (OPNsense only) |

`content` entries may name other aliases. `opnsense` holds fields of the
OPNsense alias object that have no neutral equivalent, merged into the
object sent (for example `path_expression` for `url_json`).

## Filter rules

`opnsense_firewall_rules` declares filter rules in the shape shared with
other firewalls: `{descr, interface, type, ipprotocol, protocol, source,
source_port, destination, destination_port, direction, gateway, quick, log,
disabled}`. A rule is identified by its description, the order of the list
is the order of the rules, and an interface is the description of an
assigned interface (or a list of them, for a rule on several interfaces).
Rules are created and corrected like aliases, by the shared API tasks of
`opnsense_api`, with the connection and the write switch of this role;
nothing is deleted or moved by hand. Not checked against a running
firewall: how the interface list and the network fields of a rule are read
back.

### Duplicate rules

Before anything is written, the role reads the rules the firewall holds. A
declared rule whose description is not on the firewall, but whose enabled
existing rule has the same action, interface list, direction, IP protocol,
protocol, source and destination networks and ports under another
description, stops the run: the message asks to give the declared rule the
description of the existing one. Disabled rules are not compared, and
automatic rules, which return no fields, are not compared either.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_firewall
      vars:
        opnsense_firewall_api_host: fw.example.org
        opnsense_firewall_api_key: "{{ api_key }}"
        opnsense_firewall_api_secret: "{{ api_secret }}"
        opnsense_firewall_manage: true
        opnsense_firewall_aliases:
          - {name: web_ports, type: port, content: ['80', '443']}
          - {name: web_servers, type: host, content: [192.0.2.10, 192.0.2.11]}
```

## Design notes

Field defaults of a filter rule: `ipprotocol` is `inet46` (IPv4 and IPv6), `protocol` and `source` and `destination` are `any`, `direction` is `in`, and `quick` is `true`. `type` is `pass`, `block` or `reject`. `interface` is the description of an assigned interface, a list of them, or a group name, which is sent as it is.

A rule is matched on `descr` alone. Rules declared here are never moved after their creation, except by changing the order of the list.

## License

MIT. See `LICENSE`.
