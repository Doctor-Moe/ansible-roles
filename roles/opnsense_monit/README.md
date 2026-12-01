# opnsense_monit

Declares the settings, the mail alert, the tests and the monitored services of the Monit plugin of an OPNsense firewall through its REST API.

## What it does

- Creates or corrects the tests (`opnsense_monit_tests`), the services (`opnsense_monit_services`, linked to their tests and to the services they depend on by name), the alert that mails failures and recoveries, and the general settings (interval, start delay, mail server), then reconfigures the plugin.
- The daemon is enabled last, so that it starts with the whole configuration and does not alert on tests that do not exist yet.
- Deletes only the services named in `opnsense_monit_services_absent`, and reloads Monit afterwards. Name the single system check `$HOST`: Monit
  expands it to the host name and uses it as the sender name in every alert mail, so a second system check under another name hides the host.
- Without `opnsense_api_manage` the role reads and reports.

The alert mail format has one option per line (`from:` when `opnsense_monit_alert_from` is set, then `subject: [$HOST] $SERVICE $EVENT`). It is the same text on every firewall: Monit expands `$HOST` on the node that sends, so a mail names its sender even when a pair synchronises the alert from one node to the other.

Monit mails a service when its state changes and again when it recovers, never while the state stays the same: a success is not mailed. The tests declared by default do not restart anything (`action: alert`); give a test `restart` only for a service whose restart is harmless.

Telegram: including `tasks_from: telegram` with `opnsense_monit_telegram_token` and `_chat_id` set, from a play that targets the firewall itself, installs a script run by Monit as a service of type `custom` (declare it in `opnsense_monit_services` with `path: /usr/local/bin/monit-telegram` and a `ProgramStatus` test). Each cycle it posts the failure and the recovery of every other service, keeping its last seen state in a local file; the first run only records the state. The token sits in a `0600` file on the firewall and reaches `curl` through stdin; the firewall needs no Python, the files are installed by a generated script. The alert mail subject is `[<inventory name>] $SERVICE $EVENT`, so a mail names the firewall that sent it. A send that fails (no Internet link on a secondary) is logged and retried at the next cycle, it never fails the check.

Kea HA: including `tasks_from: kea_ha` from a play that targets the firewall itself installs `/usr/local/bin/kea-ha-check`. It asks the local Kea control agent (`127.0.0.1:8000`) for the state of both families and exits 1 unless each is `hot-standby` with the peer in contact. Declare it as a `custom` service with `path: /usr/local/bin/kea-ha-check` and a `ProgramStatus` test (`status != 0`). A server that left that state (`terminated`, `partner-down`) otherwise stays silent while the pair has no redundancy.

Gateway checks: including `tasks_from: gateway` with `opnsense_monit_gateway_checks` (`gateway`, `weekdays_only`, `optional`) installs `/usr/local/bin/gateway-check-<gateway in lower case>` for each entry. With `optional: true`, a gateway that the node does not carry at all is no failure, so the node without it runs the same synchronised service: Monit refuses to start when the script of a service is missing. The script exits 1 while that gateway is down or missing from the firewall's status, which Monit reports as a failed status; a degraded gateway (delay, loss) is no failure. With `weekdays_only` it exits 0 on Saturday and Sunday, so a gateway that is down when the weekend starts is reported as recovered then. Declare a service of type `custom` on that path with a `ProgramStatus` test such as `status != 0 for 2 cycles`: a gateway group is not needed, whereas the factory gateway alert only covers members of one.

VPN server watch: including `tasks_from: server` with `opnsense_monit_server_checks` (`name`, `interface` of the tunnel, optional `interval` in seconds, default 2) installs `/usr/local/bin/vpn-server-watch-<name in lower case>` and a boot hook in `/usr/local/etc/rc.syshook.d/start/`, and starts it. The loop reads the server the OpenVPN client is connected to, compares it with the one in `/var/db/vpn-server-<name in lower case>` and, on a change, mails `opnsense_monit_alert_to` through `opnsense_monit_mailserver` and posts to Telegram when the relay above is configured, within `interval` seconds. Only an established tunnel counts (the tunnel interface must hold an address), so a failing connection attempt is no change. The script reads the first OpenVPN connection of the firewall, so it serves one client. Declare a Monit `process` service on `/var/run/vpn-server-watch-<name in lower case>.pid` with the `running` test to be alerted if the loop dies. Polling is used because the script OPNsense runs when a tunnel comes up belongs to the system and is rewritten by updates.

Not handled: other push channels, and checks that need a script on the firewall other than the Kea HA, gateway and VPN server checks (CARP state).

## Requirements

- OPNsense with the Monit plugin installed, the API enabled and an API key and secret of a user allowed to edit it.
- A mail server that accepts mail from the firewall's address.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_monit_enabled`, `_interval`, `_startdelay`, `_mailserver`, `_mailserver_port`, `_alert_to`, `_alert_from`, `_telegram_token`, `_telegram_chat_id`, `_push_host`, `_telegram_script`, `_alert_events`, `_tests`, `_services`, `_gateway_checks`, `_server_checks`.

A service name holds letters, digits, underscore, minus and dot: the plugin refuses a space. A service of type `process` is found by `pidfile` or by `match` (a pattern on the command line). The condition of a test is Monit's own syntax, written after `if` (`space usage > 90%`, `failed ping`, `not exist`).

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_monit
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_monit_mailserver: smtp.example.org
        opnsense_monit_alert_to: ops@example.org
        opnsense_monit_tests:
          - {name: rootspace, type: SpaceUsage, condition: space usage > 90%, action: alert}
          - {name: running, type: Existence, condition: not exist, action: alert}
        opnsense_monit_services:
          - {name: Root, type: filesystem, path: /, tests: [rootspace]}
          - {name: Unbound, type: process, match: unbound, tests: [running]}
```

## What was checked

The field names, the choice values and the action names come from the model and the controllers of the plugin as installed on a firewall (version 1.0.14 of the model). Nothing was written to a firewall yet. To check on a real run: that the general settings are read and written through `get` and `set` with the root `monit`, that a service accepts its tests as a comma-separated list of uuids, that the conditions above pass `monit -t`, and that a mail is sent on a state change.

## License

MIT. See `LICENSE`.
