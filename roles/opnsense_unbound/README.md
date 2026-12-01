# opnsense_unbound

Declares the settings, the access lists, the host overrides, the DNS block
lists and the query forwarding of the Unbound resolver of an OPNsense firewall through its REST
API.

## What it does

- Corrects the declared fields of the settings (general and advanced).
- Creates and corrects access lists (identified by name).
- Creates and corrects forwarding servers (identified by zone, address and
  port): plain forwarding, or forwarding over TLS when a name to verify is
  given; the zone `.` stands for every name.
- Creates and corrects host overrides, one object per address (identified
  by host name, domain, record type and address).
- Creates the aliases of a host override (`aliases` in the declared entry) as host aliases attached to it.
- Creates and corrects DNS block lists (identified by description): the
  predefined lists by code, extra list URLs, allow and block entries, and the
  source networks the filter applies to (empty: every client). An allow
  entry is a regular expression matched against the list items, so anchor it
  (`^(\*\.)?example\.com$`). The compiled lists are rebuilt by the service
  call `unbound/service/dnsbl` (POST), which the role makes after a change;
  Unbound keeps answering from its cache until restarted, so test a name only
  once after the restart.
- Corrects the declared fields of the Dnsmasq settings
  (`opnsense_unbound_dnsmasq_settings`, empty by default), for example
  `{enable: false}` so the factory Dnsmasq never competes with Unbound and
  Kea for DNS and DHCP.
- Applies the change once at the end. Nothing is deleted. Without
  `opnsense_api_manage` the role reads and reports.


## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit the resolver.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_unbound_settings`,
`opnsense_unbound_acls`, `opnsense_unbound_host_overrides`,
`opnsense_unbound_forwards`, `opnsense_unbound_dnsbl`. The host overrides and the forwards have the
shape other resolver roles take, so one declaration can feed several
providers.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_unbound
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_unbound_settings:
          advanced: {cachemaxttl: 86400, prefetch: true}
        opnsense_unbound_acls:
          - {name: ula, action: allow, networks: ['fd00:1234::/48']}
        opnsense_unbound_forwards:
          - {name: example.org, addresses: [192.0.2.53]}
          - {name: '.', addresses: [9.9.9.9], verify: dns.quad9.net}
        opnsense_unbound_host_overrides:
          - {host: www, domain: example.org, addresses: [192.0.2.80]}
```

## What was checked

The settings, access list, forward and host override actions, and the
field names of the general and advanced settings, come from the OPNsense
core sources. Nothing was run against a firewall. To check on a real run:
that a choice field read back (`action` of an access list, `rr` of a host)
is compared in the form sent, that `networks` is returned as the same
comma-separated list, and the port used for a TLS forward.

## License

MIT. See `LICENSE`.
