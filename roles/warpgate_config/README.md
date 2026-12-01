# warpgate_config

Manages the roles, SSH targets and users of a Warpgate bastion host through its admin API, from declared
variables. It adds and corrects; it never deletes a role, a target or a user.

## What it does

- **Roles** (`warpgate_config_roles`): created when missing.
- **Admin roles** (`warpgate_config_admin_roles`, tag `warpgate_config-admin-roles`): the roles that gate the admin
  interface, each listing the permissions set to true (for example `sessions_view`, `recordings_view`); every other
  permission stays false. Created when missing, never changed. `warpgate_config_admin_grants` adds them to users that
  already exist; a user that has not signed in yet is reported and skipped.
- **SSH targets** (`warpgate_config_targets`): matched by name, created when missing and replaced when the
  address, port, account, authentication kind, description or approval setting differs. A declared target has
  exactly the declared roles: others are withdrawn from it. Public-key authentication uses the client key
  Warpgate holds; a password is sent on creation only (the API never returns it, so it cannot be compared).
- **HTTP targets** (`warpgate_config_http_targets`): matched by name like the SSH targets, created when missing and
  replaced when the URL, the TLS mode or certificate verification, the extra headers, the external host or the
  description differs. A declared target has exactly the declared roles; a role is added only when it is absent, so a
  second run sends nothing.
- **Users** (`warpgate_config_users`): matched by username, created without credentials when missing. The
  declared roles and public keys are only added, so what a single sign-on provider or an administrator granted
  stays. An optional `credential_policy` (for example `{ssh: [PublicKey, Totp]}`) is applied only when the user
  already holds every password, key and one-time-password credential it names; otherwise it is reported and
  skipped, since it would lock the user out. One-time passwords are enrolled by the user in the web interface:
  the secret is chosen by the client, so the role never creates one.

Reports what it changed, sends nothing under `--check`. The API session is the admin account's: run it on the
bastion itself or from any host that reaches the web interface.

## Requirements

- A Warpgate with its web interface reachable and an administrator account.
- Ansible 2.15 or later.

## Variables

See `defaults/main.yml`: `warpgate_config_url`, `warpgate_config_username`, `warpgate_config_password`
(mandatory), `warpgate_config_validate_certs`, and the four lists (roles, SSH targets, HTTP targets, users).

## Dependencies

None.

## Example

```yaml
- hosts: bastion
  roles:
    - role: warpgate_config
      vars:
        warpgate_config_url: "https://{{ ansible_facts.fqdn }}"
        warpgate_config_password: "{{ vault_warpgate_admin_password }}"
        warpgate_config_roles:
          - {name: ops, description: Operators}
        warpgate_config_targets:
          - {name: web01, host: web01.example.org, username: admin, roles: [ops]}
        warpgate_config_http_targets:
          - {name: console, url: "https://console.example.org", tls_mode: Required, roles: [ops]}
        warpgate_config_users:
          - {username: alice, roles: [ops], public_keys: [{label: laptop, key: "ssh-ed25519 AAAA..."}]}
```

## Tested

Run for real against a Warpgate 0.29.2 instance on Debian 13: creation, a second run reporting nothing to
change, the correction of a description and of a withdrawn role, a credential policy applied (then unchanged on a second run)
and one skipped for a missing one-time password. Not run: password authentication of a target, other target kinds
(HTTP, databases, Kubernetes), a Warpgate other than 0.29.

## License

MIT. See `LICENSE`.
