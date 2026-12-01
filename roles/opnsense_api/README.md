# opnsense_api

Task files that read and write the objects of an OPNsense firewall through
its REST API, for roles that declare them (VLANs, virtual addresses,
gateways, NAT and filter rules, Unbound overrides, DHCP reservations...).
The role has no tasks of its own to run: a role calls one of its task files
with `include_role` and `tasks_from`.

## What it does

- `plugin.yml` installs the plugins named in `opnsense_api_plugins` (package
  names such as `os-tayga`) through the firmware API, one after the other,
  and reads the installed packages back (`opnsense_api_plugins_missing` lists
  what was missing). A pending firmware update refuses installs, so it fails there.
- `grid.yml` keeps a collection of objects (the "grid" of one screen of the
  web interface) in line with a declared list. An object is identified by
  the dotted field names given in `opnsense_api_match`. A declared object
  that does not exist is created; one whose declared fields differ from the
  object read is corrected. Nothing is deleted and objects that are not
  declared are left alone. Fields that are not declared are never sent a
  second time with another value: the object is written with the declared
  fields only, and the firewall keeps the others at their defaults (create)
  or as they are (correct).
- `setting.yml` does the same for one settings object (the settings of a
  service).
- `interfaces.yml` sets `opnsense_api_interfaces`, the identifier (`lan`,
  `opt1`...) of each assigned interface by its description, for the
  callers that declare interfaces by description.
- `uuids.yml` sets `opnsense_api_uuids`, the uuid of each object of a
  collection by one of its fields (`opnsense_api_uuid_key`, `name` by
  default), for the callers that link objects to each other.
- `identity.yml`, run once by `check.yml` when `opnsense_api_identity_addresses`
  is set, reads the interface addresses of the firewall that answers and stops
  unless it holds one of them.
- `grid.yml` and `setting.yml` read the objects in full (`get`), compare field by field after
  turning the answer into plain strings (a choice field is read as the
  keys that are selected, a list as a comma-separated string compared
  without regard to order), write with `add` or `set`, and call the
  `apply` path once when something was written.
- Without `opnsense_api_manage` the role only reads and shows what it would
  do. With `--check` it never writes.

Limit: a declared field that the firewall does not return under the same
name is reported as different at every run; name the fields as the API does.

## HTTP calls

Every call goes through the module `opnsense_uri` (`library/opnsense_uri.py`). It takes the parameters of
`ansible.builtin.uri` that the task files use (`url`, `method`, `headers`, `validate_certs`, `body_format`,
`body`, `timeout`, `return_content`, `status_code`) and returns `status`, `content` and `json`, but runs
`curl`: the Python of a macOS control node is refused connections to the local subnet, while a child
process is not. Headers travel on the standard input of curl, never on its command line, and a body goes
through a temporary file readable by its owner only. Like `uri`, the module does nothing in check mode.

## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit what is declared.
- Ansible 2.15 or later. The role ships the filter plugin
  `filter_plugins/opnsense_api.py`.

## Variables

See `defaults/main.yml`. The call of a task file sets:

| Variable | Meaning |
|---|---|
| `opnsense_api_host`, `_port`, `_key`, `_secret`, `_validate_certs` | Where the API answers and who asks. |
| `opnsense_api_manage` | Write what is declared (default `false`). |
| `opnsense_api_module` | Controller path, for example `interfaces/vlan_settings`. |
| `opnsense_api_root` | Key of one object in requests and answers (`vlan`). |
| `opnsense_api_actions` | Names of the controller actions (`search`, `get`, `add`, `set`). |
| `opnsense_api_wanted` | The declared objects, nested like the request body. |
| `opnsense_api_match` | Dotted field names that identify an object. |
| `opnsense_api_label` | Field shown in the summary (`descr`). |
| `opnsense_api_apply` | Path called after a change; empty for none. |
| `opnsense_api_create_only` | Fields sent when an object is created but not returned by the firewall (a certificate to import): neither compared nor sent again. |
| `opnsense_api_no_log` | Keep requests and answers out of the log. |
| `opnsense_api_reboot`, `_reboot_standalone`, `_reboot_failover` | `reboot.yml` only: reboot when true, accept a firewall without CARP addresses, and accept a MASTER (proves the peer's automatic takeover). |
| `opnsense_api_reboot_down_tries`, `_up_tries` | `reboot.yml` only: tries to see the firewall go down (one per second) and answer again (about every 5 s). |
| `opnsense_api_identity_addresses` | IPv4 addresses of the firewall meant; one of them must be held by the firewall that answers, or the run stops. Empty: no check. |

After `grid.yml` the facts `opnsense_api_created`, `opnsense_api_updated`
(labels of the objects) and `opnsense_api_found` (the uuid and the flat
fields of the objects read, before the change) are set.

## Dependencies

A role that lists this one in its `meta/main.yml` gets its filter plugins and nothing else: `tasks/main.yml` runs no
task, so the dependency needs no parameters, and each task file checks its own endpoint values when it is called.

None for the task files that write objects. `reboot.yml` also opens the
control node's SSH tunnel again after the reboot (macOS only), through the
endpoint task file of the `rest_endpoint` role, which opens that tunnel in the first place:
that role must be in the roles path, and the caller must have run its
endpoint task file before this one.

## Example

```yaml
- name: Declare the VLANs
  ansible.builtin.include_role:
    name: opnsense_api
    tasks_from: grid
  vars:
    opnsense_api_module: interfaces/vlan_settings
    opnsense_api_root: vlan
    opnsense_api_match: [if, tag]
    opnsense_api_apply: interfaces/vlan_settings/reconfigure
    opnsense_api_wanted:
      - {if: igb1, tag: 6, descr: DEV}
```

## What was checked

The controller actions and the field names the roles that use these task
files send come from the OPNsense core sources (the controllers and the
models of the API). Nothing was run against a firewall: the answer shapes
the filters expect (`{key: {value, selected}}` for choice fields, `result:
saved` after a write) are those of the base classes of the API, not yet
observed on a running firewall. The firmware shapes (`core/firmware/info`,
`install/<package>`, `upgradestatus`) were observed on a running firewall.

## Applying once

With `opnsense_api_defer_apply: true` a call that changes something only records its `apply` endpoint; the caller ends with `include_role: opnsense_api, tasks_from: apply`, which posts each recorded endpoint once. Several calls of one service (Unbound has four) then restart it once, not four times in a row.

## Reboot

`reboot.yml` reboots one firewall through its API, in this order: read the
CARP states; refuse unless the firewall is BACKUP on every address (or has
none and `opnsense_api_reboot_standalone` is true); prove the API answers;
reboot (the firewall never powers off); wait until the API stops answering
(`curl` through the API endpoint, so no other host sharing the firewall's
address can answer in its place; the run stops if it never stops answering)
and answers again (the tunnel is opened again on each try); prove which
firewall answers; read the CARP states and check they are the ones read
before. The seconds from the order to the first silence and to the first
answer are printed.
Only the reads run without `opnsense_api_reboot: true`. With `--check` the
reboot is skipped, as the API module skips a POST in check mode.

```yaml
- name: Reboot the firewall
  ansible.builtin.include_role:
    name: opnsense_api
    tasks_from: reboot
  vars:
    opnsense_api_host: 127.0.0.1
    opnsense_api_port: 8444
    opnsense_api_key: "{{ firewall_api_key }}"
    opnsense_api_secret: "{{ firewall_api_secret }}"
    opnsense_api_validate_certs: false
    opnsense_api_identity_addresses: [192.0.2.1]
    opnsense_api_reboot: "{{ reboot_firewall | d(false) }}"
```

The variables are the ones of the table above. Tags: `check` on the reads and
the refusal, so a preview is `--tags check`; the caller includes the task file
with `tags: always` so that the tags of the tasks inside decide what runs.

## Design notes

### Objects linked by a field other than their uuid

`uuids.yml` maps each object of a collection to its uuid by one field (`opnsense_api_uuid_key`, `name` by default), so that other objects can refer to it. An object that another controller links by a different field, such as the `refid` of an authority, is mapped by `opnsense_api_uuid_field`.

### Reboot

The firewall never powers off: its ACL has no finer privilege than the firmware update page, so a reboot is the only way the role can restart it.

## License

MIT. See `LICENSE`.
