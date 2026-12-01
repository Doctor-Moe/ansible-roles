# pve_firewall

Manages the firewall rules and options of one Proxmox VE guest (LXC
container or QEMU VM), of one PVE node or of the cluster, through `pvesh` run on a node of
the cluster. A guest is never contacted, so this works for guests with no
firewall of their own.

The role owns the rules whose comment starts with
`pve_firewall_comment_prefix` (`ansible:`): they are replaced when
they differ from the declaration, and rules created by hand are left
alone. Rules are written first and the firewall switch last.

## Requirements

- Debian-based Proxmox VE nodes, the supported platform.
- `pvesh` on the host that serves the API (`pve_firewall_api_host`).

## Variables

| Variable | Default | Meaning |
|---|---|---|
| `pve_firewall_scope` | `guest` | `guest`, `node` or `cluster` (options only: `enable` and the policies) |
| `pve_firewall_api_host` | `""` (mandatory) | Inventory host with `pvesh` (any cluster node) |
| `pve_firewall_name` | `inventory_hostname_short` | Guest name, looked up in the cluster |
| `pve_firewall_vmid` | `""` | VMID; overrides the name lookup |
| `pve_firewall_node` | `inventory_hostname_short` | Scope `node`: the node's name |
| `pve_firewall_node_builtin_ports` | PVE's own list | Scope `node`: ports PVE already accepts from the local network, not repeated as rules |
| `pve_firewall_ports` | `[]` | Inbound `port/proto` strings; ranges as `6800:7300/tcp` |
| `pve_firewall_ssh_ports` | `[22/tcp]` | Always accepted |
| `pve_firewall_source_rules` | `[]` | Guests and nodes: `[{sources: [...], ports: [...]}]`, ports open to those sources only (IPv4 and IPv6 in the same list: one PVE rule per family) |
| `pve_firewall_ssh_sources` | `[]` | Guests: SSH limited to these sources instead of anywhere |
| `pve_firewall_ping` | `true` | Guests and nodes: accept ICMP and ICMPv6 echo requests |
| `pve_firewall_node_open_ports` | `[]` | Scope `node`: ports accepted from anywhere even when PVE accepts them from the local network, so a node managed from other networks keeps SSH and the web UI |
| `pve_firewall_dhcp` | `false` | Guests: option `dhcp` |
| `pve_firewall_ndp` | `true` | Option `ndp` |
| `pve_firewall_policy_in` / `_out` | `DROP` / `ACCEPT` | Guests: default policies |
| `pve_firewall_enable` | `true` | Switch the firewall of the guest, node or cluster on |
| `pve_firewall_nic_flag` | `false` | Guests: set `firewall=1` on the NICs lacking it |

Guest rules count only once the cluster firewall is on (scope `cluster`).
The firewall of a node is switched on by default once the cluster firewall
is: set `pve_firewall_enable: false` to keep it off while its rules are
written.

Without `pve_firewall_nic_flag`, the role only warns about NICs
without `firewall=1`: their rules do not apply. It also warns when the
cluster firewall is off, since guest rules are ignored then.

## Dependencies

None. The API host needs `pvesh` and the privilege to run it (root, or
`become`).

## Example

```yaml
- hosts: guests
  gather_facts: false
  tasks:
    - ansible.builtin.include_role:
        name: pve_firewall
      vars:
        pve_firewall_api_host: host01
        pve_firewall_ports: [2379/tcp, 2380/tcp]
```

## License

MIT. See `LICENSE`.
