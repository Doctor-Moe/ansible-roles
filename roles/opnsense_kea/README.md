# opnsense_kea

Reads, and manages the declared DHCPv4 subnets of, the Kea service of an
OPNsense firewall through its REST API.

The role runs on the control node and only talks to the API. By default it
reads: it lists the subnets and, if asked, keeps a copy of the service
settings, subnets and reservations. With `opnsense_kea_manage: true` it
creates the declared subnets that are missing, corrects those whose pools or
options differ, turns the service on when asked to and adds the declared
interfaces to the ones it listens on. It never deletes anything and never
touches a subnet that is not declared. Reservations and DHCPv6 are described below.
With `--check` it lists what it would do and sends nothing.

## Requirements

- OPNsense with the Kea DHCPv4 service available and the API enabled, and an
  API key and secret of a user allowed to edit it.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`. The essential ones:

| Variable | Meaning |
|---|---|
| `opnsense_kea_api_host`, `_api_port` | Where the API answers. |
| `opnsense_kea_api_key`, `_api_secret` | API credentials. |
| `opnsense_kea_validate_certs` | Check the certificate (default `true`). |
| `opnsense_kea_manage` | Write what is declared (default `false`). |
| `opnsense_kea_snapshot_file` | Where to keep a copy of what was read. |
| `opnsense_kea_enabled` | Turn the service on or off; `null` leaves it. |
| `opnsense_kea_interfaces` | OPNsense interfaces to listen on, added to the selected ones. |
| `opnsense_kea_subnets` | The declared subnets. |

A subnet is `{subnet, pools: [{first, last}], routers: [], dns: [],
domain_name, domain_search: [], ntp: []}`. Its options are given
explicitly: OPNsense's own collection of them from the interface is turned
off for a declared subnet.

## Reservations, boot options and DHCPv6

- A subnet may carry `next_server`, `boot_file` and `lifetime`. Only one
  boot file is possible: clients that need another by architecture are not
  handled.
- `opnsense_kea_reservations` declares DHCPv4 reservations (`subnet`, `ip`,
  `mac`, `hostname`, `descr`), identified by their subnet and MAC address.
- `opnsense_kea_subnets6` and `opnsense_kea_reservations6` declare DHCPv6
  subnets (pools, DNS servers, search domains, interface) and reservations
  (by address, with a DUID or a MAC address). Kea does not send router
  advertisements.
- `opnsense_kea_enabled6` (true, false, or none to leave it) and `opnsense_kea_interfaces6` (identifiers to add to
  the ones the DHCPv6 service listens on; none is removed) set the DHCPv6 service, as `opnsense_kea_enabled` and
  `opnsense_kea_interfaces` do for DHCPv4. A read-only run shows the change it would make.
- When the service state or its interfaces change, the role also reloads the firewall rules
  (`firewall/filter/apply`): OPNsense writes the automatic DHCP pass rules of an interface only
  at a filter reload, and until then pf drops the clients' requests on it. The API user needs
  the privilege of that endpoint.
- `opnsense_kea_ha` declares the hot-standby high availability of the two servers (`ha.yml`): the control agent
  (`agent.host`, `agent.port`), the HA section (`enabled`, `this_server_name`, `max_unacked_clients`) and the peers of each
  family (`peers: {'4': [{name, role, url}], '6': [...]}`, role `primary` or `standby`). The lease database is replicated;
  subnets, options and reservations are not, so both servers must be given the same declared configuration. The peer URLs use
  plain HTTP on a port other than the agent's. A read-only run shows the control-agent and HA changes it would make.
- These are written by the shared API tasks of `opnsense_api`, with the
  connection and the write switch of this role. Nothing is deleted. Not
  checked against a running firewall: the format of the DHCPv6 pools, and
  how a reservation names its subnet when read back.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_kea
      vars:
        opnsense_kea_api_host: fw.example.org
        opnsense_kea_api_key: "{{ api_key }}"
        opnsense_kea_api_secret: "{{ api_secret }}"
        opnsense_kea_manage: true
        opnsense_kea_enabled: true
        opnsense_kea_interfaces: [opt1]
        opnsense_kea_subnets:
          - subnet: 192.0.2.0/24
            pools: [{first: 192.0.2.100, last: 192.0.2.199}]
            routers: [192.0.2.1]
            dns: [192.0.2.1]
```

## License

MIT. See `LICENSE`.
