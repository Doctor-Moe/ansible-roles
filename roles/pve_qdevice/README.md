# pve_qdevice

Gives a two-node Proxmox VE cluster a third vote: a `corosync-qnetd` arbitrator on a separate host and the QDevice registered on the cluster.

## What it does

- `pve_qdevice_role: netd` installs and starts `corosync-qnetd` and installs the root public keys of the cluster nodes (`pve_qdevice_client_keys`) so that `pvecm qdevice setup` can copy the certificates.
- `pve_qdevice_role: client`, run on ONE cluster node, registers the arbitrator with `pvecm qdevice setup` unless the cluster already shows a quorum device.

The cluster-side setup creates the arbitrator's certificate database as root, but the daemon runs as `coroqnetd` and cannot open it. Run the `netd` side again after `client`: it hands the database to the daemon account and restarts the service.

## Variables

| Variable | Meaning |
|---|---|
| `pve_qdevice_role` | `netd` or `client`, required. |
| `pve_qdevice_netd_host` | Address of the arbitrator, used by `client`. |
| `pve_qdevice_client_keys` | Public keys allowed to log in as root on the arbitrator, used by `netd`. |
| `pve_qdevice_algorithm` | Voting algorithm, `ffsplit` by default. |

## Requirements

Supported platform: Debian, on the nodes and on the arbitrator host. The arbitrator runs outside the cluster it serves and is reachable from the nodes on TCP 22 (setup) and TCP 5403 (operation). The nodes must be clustered before `client` runs.

## Dependencies

None.

## Example

```yaml
- hosts: arbitrator
  roles:
    - role: pve_qdevice
      vars: {pve_qdevice_role: netd, pve_qdevice_client_keys: ["ssh-ed25519 AAAA... root@node1"]}
- hosts: node1
  roles:
    - role: pve_qdevice
      vars: {pve_qdevice_role: client, pve_qdevice_netd_host: 192.0.2.30}
```

## License

MIT. See `LICENSE`.
