# truenas_ipa

Sets the directory service of a TrueNAS server through the TrueNAS API
(`directoryservices.update`), for identities only, in one of two ways:

- `IPA` joins a FreeIPA domain with a Kerberos account. No SMB domain is
  configured (`smb_domain` is null), so the FreeIPA server needs no Samba
  trust. The client asks one server (`target_server`).
- `LDAP` binds to the directory with a DN and a password over LDAPS. Nothing
  is joined, so no host entry or keytab exists, and the client tries the
  given URLs in order: a server that is down is skipped. The CA that signed
  the servers' certificates is imported and added to the trusted store so
  that the certificates validate.

Switching from `IPA` or `ACTIVEDIRECTORY` to `LDAP` leaves the domain first
(the account given in `truenas_ipa_join_user` deletes the computer account);
switching from `LDAP` to `IPA` clears the LDAP service, then joins. A run
reports the state of the directory service and changes nothing unless
`truenas_ipa_manage` is true.

## Requirements

- TrueNAS 25.10 or later, and an API key of an administrator account.
- `IPA`: a FreeIPA account that may add and delete hosts (the built-in role
  "Enrollment Administrator" adds them); TrueNAS uses its password once and
  keeps a keytab. The server resolves the IPA domain's SRV records and keeps
  time with the KDC.
- `LDAP`: a directory account that may read users and groups, and the PEM of
  the CA of the servers' certificates, or `truenas_ipa_validate_certificates:
  false`.
- The `websocket-client` Python package on the controller, for the module.

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `truenas_ipa_manage` | `false` | Change the service when it differs from the wanted one. |
| `truenas_ipa_service` | `IPA` | `IPA` or `LDAP`. |
| `truenas_ipa_domain` | none (required) | The IPA domain, for example `ipa.example.net`. |
| `truenas_ipa_basedn` | from the domain | The LDAP base DN. |
| `truenas_ipa_target_server` | none (`IPA`) | The IPA server used to build the join URLs. |
| `truenas_ipa_hostname` | inventory name | The name registered in the domain, 15 characters at most. |
| `truenas_ipa_join_user` | empty | The account that joins, and leaves the domain when the service changes. |
| `truenas_ipa_join_password` | empty | Set by `join-account`, which makes it; never passed in. |
| `truenas_ipa_join_role` | `Join appliances` | The IPA role that gives the join account its privileges. |
| `truenas_ipa_validate_certificates` | `true` | Verify the certificates of the directory servers. |
| `truenas_ipa_dns_updates` | `true` | `IPA`: let TrueNAS update its DNS records with Kerberos. |
| `truenas_ipa_ldap_urls` | empty (`LDAP`) | `ldaps://` URLs, tried in order. |
| `truenas_ipa_ldap_bind_dn`, `truenas_ipa_ldap_bind_password` | empty (`LDAP`) | The account that binds. |
| `truenas_ipa_ldap_schema` | `RFC2307BIS` | Group membership schema (`RFC2307` or `RFC2307BIS`). |
| `truenas_ipa_ldap_user_base`, `truenas_ipa_ldap_group_base` | empty | Search bases, the base DN when empty. |
| `truenas_ipa_ldap_ca`, `truenas_ipa_ldap_ca_name` | empty, `ldap-ca` | PEM of the CA to import and trust, and its name (letters, digits, dash, underscore). |
| `truenas_ipa_ldap_force` | `false` | Apply the LDAP settings even when they match (the bind password cannot be read back). |
| `truenas_ipa_api_host`, `truenas_ipa_api_key`, `truenas_ipa_validate_certs` | host, none, `false` | The TrueNAS API. |
| `truenas_ipa_wait` | `180` | Seconds to wait for a job or a healthy state. |

## Dependencies

None.

## Entry points

- `tasks/main.yml` (default): configures the service of the server, or reports it, and waits for it to be healthy. It
  needs the join account already in place for `IPA`.
- `tasks_from: join-account`: creates the join account and its role (only when `truenas_ipa_manage` is true), makes its
  password, runs `main.yml`, removes the host entry on a change to `LDAP`, and deletes the account in an `always`
  block. It needs the `ipaserver` group and `ipa_admin_password` from the inventory, and every variable of the
  table above that `main.yml` reads. Set `truenas_ipa_join_user` to the account name.

## Example Playbook

```yaml
- hosts: truenas
  gather_facts: false
  roles:
    - role: truenas_ipa
      truenas_ipa_manage: true
      truenas_ipa_service: LDAP
      truenas_ipa_domain: ipa.example.net
      truenas_ipa_ldap_urls:
        - ldaps://ipa1.ipa.example.net
        - ldaps://ipa2.ipa.example.net
      truenas_ipa_ldap_bind_dn: uid=truenas,cn=sysaccounts,cn=etc,dc=ipa,dc=example,dc=net
      truenas_ipa_ldap_bind_password: "{{ bind_password }}"
      truenas_ipa_ldap_ca: "{{ lookup('file', 'ca.crt') }}"
      truenas_ipa_join_user: join
      truenas_ipa_api_key: "{{ admin_key }}"
```

Tasks that need the join account (`IPA` joins, and leaving the domain) run inside
`tasks_from: join-account`, which creates the account with a password made on the spot,
runs the configuration and deletes the account whatever happened:

```yaml
- hosts: truenas
  gather_facts: false
  tasks:
    - name: "Configure the directory service"
      ansible.builtin.include_role:
        name: truenas_ipa
        tasks_from: join-account
      vars:
        truenas_ipa_manage: true
        truenas_ipa_service: LDAP
        truenas_ipa_domain: ipa.example.net
        truenas_ipa_ldap_urls:
          - ldaps://ipa1.ipa.example.net
          - ldaps://ipa2.ipa.example.net
        truenas_ipa_join_user: join
        truenas_ipa_api_key: "{{ admin_key }}"
```

`join-account` needs the `ipaserver` group and `ipa_admin_password`, and the same variables as `main.yml`.
The task file `main.yml` alone (`include_role` without `tasks_from`) does not create or delete the account.

## Tested

Against TrueNAS 25.10.7 and FreeIPA: the join (`IPA`), and the change from
`IPA` to `LDAP` (leave, CA import, trusted store, LDAP update, health check),
with a second run that changes nothing. Not tested: `LDAP` back to `IPA`,
and `ACTIVEDIRECTORY`.

## License

MIT. See `LICENSE`.
