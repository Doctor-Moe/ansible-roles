# pve_truenas_plugin

Installs the TrueNAS storage plugin (`truenas-proxmox-plugin`) on Proxmox VE hosts from its signed
package repository, and declares the TrueNAS storages (iSCSI or NVMe/TCP zvols driven through the
TrueNAS API) in the PVE storage configuration.

What it does not do: anything on the TrueNAS side. The dataset, the API key, the iSCSI or NVMe
service, the portal, the target and its extent are made on TrueNAS first, as the plugin's own
documentation describes.

## Requirements

- Proxmox VE 8 (Debian bookworm) or 9 (Debian trixie); the repository suite follows the Debian release.
- TrueNAS SCALE 25.10 or later (the plugin's requirement), reachable from every host on the API port
  and on 3260 (iSCSI) or 4420 (NVMe/TCP).
- The plugin is young: read its release notes before a production use.

## Variables

See `defaults/main.yml`. The ones to know:

| Variable | Default | Meaning |
|---|---|---|
| `pve_truenas_plugin_install` | `true` | Install the package. |
| `pve_truenas_plugin_version` | `""` | Hold a version; empty takes the latest stable release. |
| `pve_truenas_plugin_storages` | `[]` | The storages: `id`, `api_host`, `api_key`, `dataset`, `discovery_portal`, `target_iqn` (iSCSI) or `subsystem_nqn` (NVMe/TCP), and optional keys listed in the defaults. |
| `pve_truenas_plugin_set_secrets` | `false` | Rewrite the API key and CHAP password on every run: the plugin never returns them, so a changed secret cannot be detected. |
| `pve_truenas_plugin_upgrade` | `false` | Move an installed package to the newest release; false only reports that a newer one exists. Ignored while a version is held. |
| `pve_truenas_plugin_restart_services` | `true` | Restart `pvedaemon`, `pveproxy` and `pvestatd` after the package changed: they keep the old module in memory until then, and their running tasks end. |

The API key is a secret: keep it in an encrypted variable file. `pvesm` receives it as an argument,
visible in the process list of the host for the length of the command, and PVE keeps it in
`/etc/pve/storage.cfg`, which only root and the PVE web group read. Tasks that hold it do not log.

## Behaviour

- Every run reports the installed and the repository version of the package.
- Run one host at a time (`serial: 1`) so that the daemons of a cluster restart in turn; a storage of a cluster is declared once, by the first node, and the others find it.
- Idempotent: an absent storage is added; an existing one is changed only on the settings that differ.
- `--check` reads the host and reports what would be added or changed; it installs and writes nothing.
  Before the package exists, the storage type is unknown to the host: the report is still exact, the
  addition itself only works after the install.

## Dependencies

None.

## Entry points

- `tasks/main.yml` (default): installs the plugin and declares the storages.
- `tasks_from: initiator`: reads `/etc/iscsi/initiatorname.iscsi` and sets the fact
  `pve_truenas_plugin_iscsi_initiator` (the `InitiatorName` of the host). No variables. A play on the TrueNAS side
  reads it from the hosts' `hostvars` to build the access list of the target. Run it on the hosts before that play.

## Example

```yaml
- hosts: pve_truenas_plugin_hosts
  roles:
    - role: pve_truenas_plugin
      vars:
        pve_truenas_plugin_storages:
          - id: truenas
            api_host: truenas.example.org
            api_key: "{{ vault_truenas_api_key }}"
            api_insecure: true
            dataset: tank/proxmox
            discovery_portal: truenas.example.org:3260
            target_iqn: iqn.2005-10.org.freenas.ctl:proxmox
            content: images,rootdir
```

## iSCSI login at boot

Where a storage uses iSCSI, the role writes a drop-in `open-iscsi.service.d/retry.conf` (`Restart=on-failure`, every
`pve_truenas_plugin_iscsi_retry_seconds`, 30 by default). A target that is a guest of the host itself is not up when
`open-iscsi` runs at boot: the login times out and the unit stays failed, which a reboot check reads as a failed unit.
`pve_truenas_plugin_iscsi_retry: false` leaves the unit as the package ships it.

## Tested

Proxmox VE 9.2 (Debian 13), plugin 2.1.23:

- Check mode: runs, reports the repository and the storage to be added; the package install is not simulated
  (a check run writes neither the repository nor the package index).
- Installation: ran for real once. The repository, the package and its dependencies (`open-iscsi`,
  `multipath-tools`) were installed; the running guests, the ZFS pool and the PVE services were unaffected, and
  `multipathd` created no map over the local disks.
- Not exercised yet: adding the storage (`pvesm add truenasplugin`), changing an existing one, and any disk
  allocation. They need a TrueNAS SCALE 25.10 or later with the iSCSI service running, a dataset, a target and
  an API key.

## Design notes

Item defaults: `transport_mode` is `iscsi`; `api_insecure` is `false`; `content` is `images,rootdir`; `shared` is `false`; `nodes` is every node. `target_iqn` is required for iSCSI and `subsystem_nqn` for `nvme-tcp`. `api_port`, `api_scheme`, `chap_user` and `chap_password` are optional and work as the plugin documents them. An API key belongs in an encrypted variable file.

## License

MIT. See `LICENSE`.
