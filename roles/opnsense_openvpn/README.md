# opnsense_openvpn

Declares OpenVPN client instances of an OPNsense firewall, with the
certificate authorities and the static keys they use, through its REST
API.

## What it does

- Imports the declared certificate authorities (identified by their
  description) and creates the declared static keys, correcting a key whose
  content differs.
- Writes the declared instances, identified by their description. The
  authority and the static key of an instance are given by description; the
  role looks up their identifiers.
- Reloads the OpenVPN service once when something changed.
- Nothing is deleted. Without `opnsense_api_manage` the role reads and
  reports; with `--check` it never writes.

The device of a client instance is `ovpnc<vpnid>`. The role does not assign
it to an interface nor create the gateway, the NAT or the rules that use
it: the roles for those objects do, once the device exists.

## Requirements

- OPNsense with the API enabled and an API key and secret of a user allowed
  to edit the OpenVPN instances and the trust store.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `opnsense_openvpn_cas`,
`opnsense_openvpn_static_keys`, `opnsense_openvpn_instances`. With `tasks_from: retire`,
`opnsense_openvpn_instances_absent` deletes instances by description and
`opnsense_openvpn_gateways_absent` deletes the gateways they leave behind, by name. The connection
variables and the write switch are those of `opnsense_api`. The requests
that carry the keys and the credentials are kept out of the log.

## Dependencies

- `opnsense_api`

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: opnsense_openvpn
      vars:
        opnsense_api_host: fw.example.org
        opnsense_api_key: "{{ api_key }}"
        opnsense_api_secret: "{{ api_secret }}"
        opnsense_api_manage: true
        opnsense_openvpn_cas:
          - {descr: Provider CA, crt: "{{ provider_ca_pem }}"}
        opnsense_openvpn_static_keys:
          - {description: Provider tls-crypt, mode: crypt,
             key: "{{ tls_crypt_key }}"}
        opnsense_openvpn_instances:
          - description: Provider exit
            vpnid: 1
            role: client
            proto: tcp4
            remote: vpn.example.org:443
            ca: Provider CA
            tls_key: Provider tls-crypt
            remote_cert_tls: true
            username: "{{ vpn_user }}"
            password: "{{ vpn_password }}"
```

## What was checked

Run against an OPNsense 26.7 firewall: authority import, static key and a
client instance created by hand with the same fields, which came up and
carried traffic. The comparison of an instance (the password and the list
fields as the firewall returns them) is to be confirmed by a second run
that must report nothing to change.

## License

MIT. See `LICENSE`.
