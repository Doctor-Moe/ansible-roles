# opnsense_nat

Declares the outbound NAT, the IPv6 prefix translation (NPTv6) and the port
forwards of an OPNsense firewall through its REST API.

## What it does

- Sets the mode of outbound NAT (automatic, hybrid, advanced, disabled).
- Creates and corrects outbound rules, prefix translation rules and port
  forwards. A rule is identified by its description and the order of the
  list is the order of the rules. An interface is the description of an
  assigned interface.
- Installs the NAT64 translator plugin (`os-tayga`) and enables it when
  `opnsense_nat_nat64` is not empty (`tasks/nat64.yml`); its IPv4 pool needs
  an outbound rule, declared in `opnsense_nat_outbound`.
- Applies each change once. Nothing is deleted. Without
  `opnsense_api_manage` the role reads and reports.

Not handled: one-to-one NAT.

## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit the firewall.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_nat_mode`, `opnsense_nat_outbound`,
`opnsense_nat_prefix`, `opnsense_nat_forwards`, `opnsense_nat_nat64`
(`enabled`, plus any field of the translator's `general` settings).

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_nat
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_nat_mode: hybrid
        opnsense_nat_outbound:
          - {interface: WAN, source: 192.0.2.0/24, descr: LAN to WAN}
        opnsense_nat_prefix:
          - {interface: WAN, source: 'fd00:1::/64',
             destination: '2001:db8:1::/64', descr: LAN prefix}
        opnsense_nat_forwards:
          - {interface: WAN, protocol: TCP/UDP, destination: '(self)',
             destination_port: 51416, target: seedbox, descr: Torrents}
```

## What was checked

The controllers (`source_nat`, `npt`, `d_nat`) and the field names come from
the OPNsense core sources. Nothing was run against a firewall. To check on a
real run: the form in which the source and destination networks of a rule
are read back, the name of the field for the redirect port, and whether the
mode of outbound NAT is read and written under `filter.settings.nat`.
The translator settings (`tayga/general`: `enabled`, `v4pool`, `v6prefix`) were read
from a running firewall after the plugin install.

## License

MIT. See `LICENSE`.
