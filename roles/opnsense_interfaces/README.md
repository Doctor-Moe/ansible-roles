# opnsense_interfaces

Declares the VLAN devices, the assigned interfaces with their addresses and
the virtual addresses (CARP, IP aliases, proxy ARP) of an OPNsense firewall
through its REST API.

## What it does

- Creates the VLAN devices that are missing and corrects those whose
  priority differs; a VLAN is identified by its parent device and its tag.
- Assigns the declared interfaces and sets their IPv4 and IPv6 configuration
  (static, DHCP, SLAAC, tracked prefix). An interface is identified by its
  description. The VLAN of an interface is given as parent and tag; the
  role looks the device name up once the VLANs exist.
- Creates the virtual addresses and corrects them. An address is identified
  by its interface and its subnet. The interface of an address is the
  description of an assigned interface.
- Nothing is deleted, and what is not declared is left alone. Without
  `opnsense_api_manage` the role reads and reports; with `--check` it never
  writes.

## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit interfaces.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_interfaces_vlans`,
`opnsense_interfaces_assignments`, `opnsense_interfaces_vips`,
`opnsense_interfaces_hasync` (pfsync of a CARP pair). The
connection variables and the write switch are those of `opnsense_api`.

An `ipalias` address with a `vhid` follows that CARP group and is active on its master only; without one it is active on every node.

`opnsense_interfaces_carp_state` (`MASTER` or `BACKUP`, empty by default) makes the role fail when a CARP address is not held in that state after the addresses are reloaded: a node that advertises nothing for an address leaves its peer master of it.

A CARP address needs a password; pass it from a secret store. The requests
that carry it are kept out of the log.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_interfaces
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_interfaces_vlans:
          - {parent: igb1, tag: 6, descr: DEV}
        opnsense_interfaces_assignments:
          - descr: 03_DEV
            device: {parent: igb1, tag: 6}
            ipv4: 192.0.2.2/24
            ipv6: 2001:db8:6::2/64
        opnsense_interfaces_vips:
          - interface: 03_DEV
            mode: carp
            network: 192.0.2.1/24
            vhid: 7
            password: "{{ carp_password }}"
            descr: DEV gateway
```

## Configuration synchronisation

`opnsense_interfaces_hasync` also takes `synchronizetoip`, `username`, `password`, `verifypeer` and `syncitems` (a list of the items the firewall offers). They belong on
the primary of the pair only: the documentation says a backup never carries them. The primary carries the account's password in `password`; `opnsense_interfaces_hasync_account` creates the account on the backup.

## Identifiers of a pair

The firewall names an interface (`lan`, `opt1`...) when it is added: the first free `optN`. Two nodes of a high-availability pair must give the same
identifier to the same interface, and the order of creation decides it. `opnsense_interfaces_identifiers` maps a description to its identifier, the same
map for both nodes. Interfaces are written in the order of their identifiers, and a run stops before writing when a new interface would get another
identifier than the declared one, or when an existing one already has another. An interface that must be held without being used is declared without
addresses and disabled, on an idle NIC if its device does not exist yet; the device is corrected when it appears.
A new interface without a declared identifier stops the run too: it is declared on both nodes, in the map, before it is created.

Loopback devices (`opnsense_interfaces_loopbacks`) are created before the assignments; the router names them `lo1`, `lo2`... in creation order, and an assignment refers to the device by that name.

## What was checked

The controllers (`vlan_settings`, `assignment`, `vip_settings`) and the
field names come from the OPNsense core sources. Nothing was run against a
firewall. To check on a real run: that the search of the interface
assignments returns the interface identifier in the row's `uuid`, which the
role uses to name an interface; that the interface and address of a CARP
address are read back in the form sent; and the order in which the firewall
accepts a VLAN device and the interface that uses it in one run.

## Design notes

`device` is a device name such as `igb1`, or `{parent: igb1, tag: 6}` for a VLAN. `ipv4` takes a CIDR, `dhcp`, or is empty. `ipv6` takes a CIDR, `dhcp6`, `slaac`, `track6`, or is empty; `track6` is `{interface: <descr>, prefix_id: 0}` and goes with `ipv6: track6`. Any other field of the interface object is sent as it is, for example `dhcp6-ia-pd-len: '8'`.

## License

MIT. See `LICENSE`.
