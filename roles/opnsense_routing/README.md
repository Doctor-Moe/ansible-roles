# opnsense_routing

Declares the gateways of an OPNsense firewall, their monitoring, the
default gateway of each IP family and its static routes, through its REST API.

## What it does

- Creates the gateways that are missing and corrects those whose declared
  fields differ. A gateway is identified by its name, and its interface is
  the description of an assigned interface.
- A gateway without an address is the dynamic gateway of an interface that
  takes its address by DHCP.
- A gateway with `nosync: true` is left out of the configuration a
  high-availability primary pushes to its peer, so it exists on one node only.
- Applies a change of gateways with `opnsense_routing_gateway_apply` (default
  `routing/settings/reconfigure`, which restarts the gateway monitors and
  reloads the filter). An empty value writes the configuration only, which
  is enough for a field with no effect at run time such as `nosync`.
- Applies the change once. Nothing is deleted. Without
  `opnsense_api_manage` the role reads and reports.

- Creates and corrects static routes, identified by their network, each
  through a named gateway.

- Creates and corrects router advertisements, one entry per interface
  (`opnsense_routing_advertisements`): a network whose router sends none
  gives its hosts no IPv6 default route once the lifetime of the last
  advertisement ends. The advertisement mode, the resolver advertisement and
  the NAT64 prefix are declared per interface.

Gateway groups are not handled.

## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit routing.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_routing_gateways`,
`opnsense_routing_routes`, `opnsense_routing_advertisements`.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_routing
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_routing_gateways:
          - {name: uplink4, interface: WAN, ipprotocol: inet,
             monitor: 9.9.9.9, default: true}
          - {name: uplink6, interface: WAN, ipprotocol: inet6,
             monitor: 2620:fe::9, default: true}
```

## What was checked

The gateway actions and the field names come from the OPNsense core
sources. The router advertisement fields and the key of its body (`entries`)
come from a read of the running API; no entry was written before the first
real run. The gateway part was not run against a firewall. To check on a real run: how
the dynamic gateway of a DHCP interface is read back (an empty address, or
a keyword), and whether the monitoring fields declared here are returned
under the names used.

## License

MIT. See `LICENSE`.
