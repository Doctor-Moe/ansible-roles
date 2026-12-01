# opnsense_haproxy

Declares load-balanced TCP services (a virtual address and a port, members,
a health check) as objects of the HAProxy plugin of an OPNsense firewall
through its REST API.

## What it does

For each service and each address family it writes, in this order, and
links them by their identifiers:

1. a health check, `<service>-check`, shared by both families;
2. a server per member, `<service>-<member>` (with `-ipv6` for the IPv6
   ones);
3. a backend, `<service>-backend`, with its servers and the health check;
4. a frontend, `<service>-frontend`, listening on the virtual address and
   the port, with that backend by default.

Objects are identified by their names. A missing object is created and one
whose declared fields differ is corrected; nothing is deleted. The change is
applied once at the end. Without `opnsense_api_manage` the role reads and
reports.

The virtual address itself must exist on the firewall (a CARP or an IP
alias). The DNS records of a service are not handled here.

## Requirements

- OPNsense with the HAProxy plugin, the API enabled and an API key and
  secret of a user allowed to edit it.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_haproxy_services` and
`opnsense_haproxy_families`. A service is `{name, port, member_port, vip4,
vip6, members: [{name, addr4, addr6}], balance, health, idle_timeout}`;
resolve the members to addresses before the call. `idle_timeout` sets the
client and server timeouts of the frontend and backend of one service; it
defaults to `opnsense_haproxy_idle_timeout` (`1h`). HAProxy's own default of
30 s closes the idle connections of clients that wait on a notification.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_haproxy
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_haproxy_services:
          - name: web
            port: 443
            member_port: 8443
            vip4: 192.0.2.40
            vip6: 2001:db8::40
            members:
              - {name: web01, addr4: 192.0.2.41, addr6: '2001:db8::41'}
              - {name: web02, addr4: 192.0.2.42, addr6: '2001:db8::42'}
            balance: leastconn
            health: {type: http, port: 9000, tls: true, path: /ready, expect: 200}
```

## What was checked

The actions of the plugin's API, the names of the fields of its health
checks, servers, backends and frontends, and the way objects link to each
other (backend to servers and health check, frontend to backend, by
identifier) come from the plugin sources. Nothing was run against a
firewall. To check on a real run: the value format of the health check
interval and of the HTTP expression fields, and that a list of linked
servers is read back as the same comma-separated identifiers.

## Service state

`opnsense_haproxy_enabled` (default false) switches the service on or off with the declared objects. Enable it only on the node that holds the addresses the frontends bind to.

## License

MIT. See `LICENSE`.
