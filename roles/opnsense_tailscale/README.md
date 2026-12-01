# opnsense_tailscale

Declares the settings and the advertised routes of the Tailscale plugin of
an OPNsense firewall through its REST API.

## What it does

- Corrects the declared fields of the plugin's settings.
- Creates the advertised routes that are missing (IPv4 and IPv6 prefixes),
  identified by their prefix, and applies the change with the plugin's
  reload. Nothing is deleted. Without `opnsense_api_manage` the role reads
  and reports.

Not handled: the authentication of the node (login server and pre-auth key
are set in the plugin's authentication page), the interface assignment of
`tailscale0` and the rules that let the tailnet traffic through: the
default policy blocks it, so a pass rule on that interface is declared with
the other filter rules.

## Requirements

- OPNsense with the Tailscale plugin, the API enabled and an API key and
  secret of a user allowed to edit it.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_tailscale_settings`,
`opnsense_tailscale_routes`.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_tailscale
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_tailscale_settings: {enabled: true, acceptSubnetRoutes: true}
        opnsense_tailscale_routes:
          - {subnet: 192.0.2.0/24, descr: LAN}
          - {subnet: 'fd00:1::/64', descr: LAN IPv6}
```

## What was checked

The settings fields and the route actions come from the plugin sources.
Nothing was run against a firewall. To check on a real run: that the routes
are objects of the `subnet4` array (the array name comes from the model),
that an IPv6 prefix is accepted in the same field, and that the reload
action applies a changed route.

## License

MIT. See `LICENSE`.
