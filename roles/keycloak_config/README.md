keycloak_config
===============

Declares the content of a Keycloak realm in Ansible variables and brings
a running Keycloak in line with it: the realm, a read-only LDAP
federation (laid out for FreeIPA), realm roles granted to the members of
directory groups, and OpenID Connect clients, each optionally reserved to
the members of a role.

Out of scope: installing Keycloak, certificates, the realm's themes,
mail and password policies, users stored in Keycloak, and deleting
anything (an object removed from the variables stays in Keycloak, except
the executions of the login flows this role manages).

Requirements
------------

- A running Keycloak, and an administrator of the `master` realm.
- `middleware_automation.keycloak` collection (modules `keycloak_realm`,
  `keycloak_role`, `keycloak_user_federation`, `keycloak_realm_rolemapping`,
  `keycloak_client`, `keycloak_client_rolemapping`) and `community.general`
  (the `dict_kv` filter).
- The Keycloak host trusts the directory's CA (Keycloak's Java trusts
  the system store): the LDAPS connection checks the server name
  strictly.
- The controller trusts the CA of the Keycloak certificate (see
  `keycloak_config_ca_file`).
- Every task runs on the controller (`delegate_to: localhost`, once), so
  the role can be applied to any host of the inventory.

Role Variables
--------------

Required, no defaults:

| Variable | |
|---|---|
| `keycloak_config_url` | Public URL of Keycloak, such as `https://sso.example.org`. |
| `keycloak_config_admin_username` | Administrator of the `keycloak_config_auth_realm` realm. |
| `keycloak_config_admin_password` | Its password. |

Required with the LDAP federation (`keycloak_config_ldap_url`):
`keycloak_config_ldap_bind_dn`, `keycloak_config_ldap_bind_password`,
`keycloak_config_ldap_users_dn`, `keycloak_config_ldap_groups_dn`.

Defaults:

| Variable | Default | |
|---|---|---|
| `keycloak_config_auth_realm` | `master` | Realm of the administrator. |
| `keycloak_config_ca_file` | `$REQUESTS_CA_BUNDLE` | PEM file of the CAs to trust; empty: system roots. TLS is always verified. |
| `keycloak_config_realm` | `example` | Realm to manage. |
| `keycloak_config_realm_display_name` | the realm name | |
| `keycloak_config_sso_session_idle_timeout` | `1800` | Seconds of inactivity after which an SSO session ends. |
| `keycloak_config_login_timeout` | `1800` | Seconds a login page stays valid (`access_code_lifespan_login`). |
| `keycloak_config_sso_session_max_lifespan` | `36000` | Seconds after which an SSO session ends whatever the activity. |
| `keycloak_config_ldap_name` | `freeipa` | Name of the federation. |
| `keycloak_config_ldap_url` | `[]` | `ldaps://` URLs; empty skips the federation. |
| `keycloak_config_ldap_vendor` | `rhds` | |
| `keycloak_config_ldap_uuid_attribute` | `ipaUniqueID` | |
| `keycloak_config_ldap_username_attribute` | `uid` | Also the RDN attribute (`keycloak_config_ldap_rdn_attribute`). |
| `keycloak_config_ldap_user_object_classes` | `inetOrgPerson, organizationalPerson` | |
| `keycloak_config_ldap_group_object_classes` | `groupOfNames` | |
| `keycloak_config_ldap_trust_email` | `true` | Directory addresses are trusted as verified. |
| `keycloak_config_ldap_bind_credential_update_mode` | `only_indirect` | See below. |

Declarations, both empty by default:

| Variable | Keys |
|---|---|
| `keycloak_config_roles` | `name`, `description`, `groups` (directory group names) |
| `keycloak_config_clients` | `client_id`, `name`, `redirect_uris`, `secret` (none for a `public` client, a browser application that signs in with PKCE), `public`, `web_origins`, `attributes` (client attributes, for example `pkce.code.challenge.method: S256`), `require_role`, `roles` (client roles: `name`, `description`, `groups`), `mappers` (protocol mappers, as the Keycloak API names them: `name`, `protocol`, `protocolMapper`, `config`) |
| `keycloak_config_clients_absent` | client ids to delete (default: none) |

Behaviour worth knowing:

- Order: realm, roles, LDAP federation, role-to-group bindings, login
  flows, clients.
- The federation is read-only, imports users when they first sign in and
  maps `uid`, `mail`, `givenName` and `sn`. Mappers not declared by the
  role are removed from the federation.
- A role is bound to a Keycloak group of the same name as the directory
  group. Membership is read from the user's `memberOf` attribute, which
  FreeIPA keeps nested: a user of a group nested in `G` is a member of
  `G`. (Keycloak's `_RECURSIVELY` strategy is Active Directory only.) Keycloak creates a group only when a member
  first signs in, so the role imports the groups with the group
  mapper's synchronisation (`fedToKeycloak`) when one is missing; a group
  absent from the directory fails the run. Under `--check` that import
  is not performed, and a binding waits (and is reported) while its group
  is not imported or its role not created yet.
- Under `--check`, while the realm does not exist yet, everything that
  lives in it (federation, role bindings, flows, clients) cannot be
  read: the run says so and previews the realm and the roles only.
- A client with `require_role: R` is bound to the browser flow
  `browser-require-R`: the usual sign-in (SSO cookie, or user name and
  password), then a check that denies access unless the user holds
  role `R`. The check also applies to a user already signed in through
  another client. Flows are managed by the local module
  `keycloak_config_flow`, whose check mode lists the changes.
- Client roles (`roles` of a client) are created on the client and
  bound to Keycloak groups of the same names as the directory groups,
  imported like those of the realm roles. They reach the access token
  under `resource_access.<client_id>.roles` through Keycloak's default
  `roles` scope, for applications that grant access or rights from the
  token. Under `--check` they are only listed. A binding needs the
  groups looked up in the same run: `--tags clients` alone skips it.
- `mappers` shapes the tokens, for example `oidc-usermodel-client-role-mapper`
  with `claim.name` to put a client's roles in a flat, multi-valued claim for an
  application that reads groups from one. The list replaces the client's mappers.
- The client secret is applied when the client is created or another
  setting changes: a changed `secret` alone is not detected by the
  module. Change it in Keycloak, or recreate the client.
- Keycloak redacts the stored LDAP bind password, so it cannot be
  compared. With `only_indirect` it is sent only when another federation
  setting changes. After rotating it, run once with
  `-e keycloak_config_ldap_bind_credential_update_mode=always`.
- Tags: `keycloak-config` (all), `realm`, `roles`, `ldap`, `flows`,
  `clients`.

Dependencies
------------

None.

Example Playbook
----------------

    - name: Declare the Keycloak realm content
      hosts: localhost
      roles:
        - keycloak_config

with, in the inventory:

    keycloak_config_url: https://sso.example.org
    keycloak_config_admin_username: admin
    keycloak_config_admin_password: "{{ keycloak_admin_password }}"
    keycloak_config_realm: example
    keycloak_config_ldap_url: [ldaps://ipa1.example.org]
    keycloak_config_ldap_bind_dn: uid=keycloak,cn=sysaccounts,cn=etc,dc=example,dc=org
    keycloak_config_ldap_bind_password: "{{ keycloak_ldap_bind_password }}"
    keycloak_config_ldap_users_dn: cn=users,cn=accounts,dc=example,dc=org
    keycloak_config_ldap_groups_dn: cn=groups,cn=accounts,dc=example,dc=org
    keycloak_config_roles:
      - name: BackupAdmin
        groups: [BackupAdmin]
    keycloak_config_clients:
      - client_id: backups
        redirect_uris: [https://backups.example.org/callback]
        secret: "{{ backups_client_secret }}"
        require_role: BackupAdmin

## License

MIT. See `LICENSE`.
