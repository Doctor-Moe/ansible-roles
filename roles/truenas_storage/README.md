# truenas_storage

Prepares a TrueNAS SCALE server to serve Proxmox VE disks over iSCSI, for the storage plugin installed by the
`pve_truenas_plugin` role. It talks to the API of the server (JSON-RPC 2.0 over WebSocket, through the module `truenas_api` of the role) from the control
node, the server not being logged in to, so the play runs on the TrueNAS host with its connection set to `local`. The control
node needs the Python package `websocket-client`.

What it sets, each step idempotent:

- the iSCSI service starts with the server (`truenas_storage_iscsi_enable`) and is started now if it is not running;
- a least-privilege account (`truenas_storage_account_name`): a group, a privilege holding the roles of the plugin's
  documentation, and a user without password, shell or SMB access, which exists only to own API keys;
- the API keys of that account named in `truenas_storage_api_key_names` that do not exist yet;
- an iSCSI portal on the addresses of `truenas_storage_portal_listen` (both families by default), an initiator group
  holding the initiator names of `truenas_storage_initiators`, and the target `truenas_storage_target_name`.

- the pools of `truenas_storage_pools`, made or extended from disks named by serial number (a mirror per vdev by default).
- the datasets of `truenas_storage_datasets`, each with a space reservation.

Datasets and zvols are not created here: the plugin creates a zvol and an extent per disk under the dataset named in the
storage definition.

## Requirements

- TrueNAS SCALE with the WebSocket API (25.10 or later; the REST API is removed in 26.04).
- An API key of a full administrator, for the setup only (`truenas_storage_admin_api_key`).
- On the control node, the Python package `websocket-client` and the collection `community.general`.

## Variables

| Variable | Default | Description |
|---|---|---|
| `truenas_storage_admin_api_key` | none, required | An API key of a full administrator, for the setup only. Pass it with `-e @file` from a file that is deleted afterwards; revoke it when the setup is done. |
| `truenas_storage_validate_certs` | `false` | The default certificate is self-signed. |
| `truenas_storage_account_name` | `pve-storage` | The account that owns the keys. |
| `truenas_storage_roles` | the plugin's iSCSI set | `POOL_READ`, `DATASET_WRITE`, `DATASET_DELETE`, `SNAPSHOT_WRITE`, `SNAPSHOT_DELETE`, `SERVICE_READ`, `SHARING_ISCSI_GLOBAL_READ`, `SHARING_ISCSI_TARGET_READ`, `SHARING_ISCSI_EXTENT_WRITE`, `SHARING_ISCSI_TARGETEXTENT_WRITE`. Roles apply to the whole server. |
| `truenas_storage_api_key_names` | `[]` | One key per Proxmox host, so each can be revoked alone. |
| `truenas_storage_portal_listen` | `["0.0.0.0", "::"]` | Addresses the portal listens on; an existing portal is brought to this list. Listing only the addresses the initiators can reach keeps discovery from returning (and the initiators from waiting on) the others. |
| `truenas_storage_initiators` | `[]` | The initiator names allowed to log in. |
| `truenas_storage_pools` | `[]` | `[{name, vdevs: [{type, serials}]}]`: a missing pool is created, a missing vdev is added to an existing one; a disk already in a pool, an unknown serial or an unhealthy pool stops the run. |
| `truenas_storage_datasets` | `[]` | `[{name, reservation, comment}]`: a missing dataset is created and its reservation (`200G` form) is kept; the reservation guarantees the space to one consumer's zvols. |
| `truenas_storage_job_timeout` | `900` | Seconds to wait for a pool job. |
| `truenas_storage_no_log` | `true` | Keep the calls that carry keys or change pools out of the output. |
| `truenas_storage_target_name` | `proxmox` | The target; the plugin addresses it as `<base name>:<name>`. |

The role returns `truenas_storage_created_keys` (a list of `{host, key}`; a key is named `<account>-<host>`, names being unique on the whole server): a key is shown once, so the playbook
stores it where it keeps secrets, and nothing prints it (`truenas_storage_no_log`).

## Entry points

- `tasks/main.yml` (default): prepares the server, the account, the portal, the target and the pools.
- `tasks_from: network`: sets the static addresses of the interfaces from `truenas_storage_network_interfaces`
  (and `truenas_storage_network_keep`), through the middleware's commit with a rollback timer.
- `tasks_from: syslog`: sets the remote syslog servers from `truenas_storage_syslog_servers` (items of `host` and `transport`),
  through `system.advanced.update`, and writes only when the server's list differs.
- `tasks_from: ntp`: makes the NTP servers equal to `truenas_storage_ntp_servers` (names or addresses): extra servers are deleted, missing ones created with `truenas_storage_ntp_poll`; an empty list leaves them alone.
- `tasks_from: store-keys` (optional, for inventories that keep secrets in SOPS files; needs the `sops` command on the control node): writes each key of `truenas_storage_created_keys` into the SOPS file
  `truenas_storage_secrets_file`, as `<host><truenas_storage_secret_suffix>`. The key goes to `sops set` on stdin
  (`--value-stdin`) and the task keeps `no_log`. Call it after the default entry point, from the controller.

| Variable | Default | Description |
|---|---|---|
| `truenas_storage_secrets_file` | `<inventory_dir>/host_vars/<host>.sops.yml` | The SOPS file that receives the new keys. |
| `truenas_storage_secret_suffix` | `_api_secret` | Ends in `secret`, so the SOPS rule encrypts the value. |

## Example

```yaml
- name: Prepare iSCSI storage for Proxmox VE
  hosts: storage01
  connection: local
  gather_facts: false
  roles:
    - truenas_storage
  vars:
    truenas_storage_initiators:
      - iqn.1993-08.org.debian:01:host01
      - iqn.1993-08.org.debian:01:host02
    truenas_storage_api_key_names: [pve-storage]
    truenas_storage_datasets:
      - {name: tank/proxmox, reservation: 200 GiB}
```

## Limits

TrueNAS removes its REST API in 26.04 (it warns of every use): the role uses the WebSocket API only. A key is never read back: an
existing key name is left alone, and a lost key is replaced by deleting it on the server and running the role again. Nothing in the
role deletes a key, a user or a portal.

## Tested

Against TrueNAS SCALE 25.10.7: the service, the group, the account, its privilege, one API key, the portal (both families), the
initiator group and the target were created in one run (through REST first, then every call moved to the WebSocket module);
a later run through the WebSocket module brought the portal from the wildcards to two addresses and, in check mode, reported every
object present. Over the WebSocket API the plugin's key logs in, reads pools, datasets, the service and the iSCSI target, and is
refused users, portals and the network configuration. Not tested: a fresh server (the creation calls were last run through REST).

## Dependencies

No other role. Collection: `community.general`. The `truenas_api` module the tasks call ships in the role's `library/` directory.

## License

MIT. See `LICENSE`.
