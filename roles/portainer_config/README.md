# portainer_config

Configures a running Portainer (Business or Enterprise edition) through its API: the OAuth sign-in
provider, the teams, and the access the teams receive on an environment. It runs on the host that runs
Portainer and calls the API on the local listener, so nothing on the controller needs to reach it.

## Requirements

- Portainer 2.x with an administrator access token (My account, Access tokens).
- The `community.general` collection is not required; only `ansible.builtin.uri` is used.

## Variables

See `defaults/main.yml`. The mandatory ones are `portainer_config_api_token` (keep it in an encrypted
file) and, to enable the provider, `portainer_config_oauth_client_id` with the four endpoint URIs of the
provider and the client secret.

- `portainer_config_teams`: teams created when missing, each with the role it holds on the environment
  (`role_id` 4 is Read-only User).
- `portainer_config_oauth_claim_name`, `portainer_config_oauth_admin_claim_regexes` and
  `portainer_config_oauth_team_claims`: users whose claim matches an administrator regular expression
  become administrators; a match in `team_claims` adds the user to that team at sign-in.
- Portainer never returns the client secret. The role sends it when the client id changes, or when
  `portainer_config_oauth_secret_force` is true (after a rotation).

## Behaviour

The run reads the settings and compares them with the wanted ones, so a second run changes nothing. The
internal sign-in form stays unless `portainer_config_hide_internal_auth` is true, which keeps the local
administrator as a break-glass account.

## Example

```yaml
- hosts: portainer_hosts
  roles:
    - portainer_config
  vars:
    portainer_config_api_token: "{{ portainer_admin_api_token }}"
    portainer_config_teams:
      - {name: Auditors, role_id: 4}
    portainer_config_oauth_client_id: portainer
    portainer_config_oauth_client_secret: "{{ portainer_oidc_client_secret }}"
    portainer_config_oauth_authorization_uri: https://sso.example.org/realms/main/protocol/openid-connect/auth
    portainer_config_oauth_access_token_uri: https://sso.example.org/realms/main/protocol/openid-connect/token
    portainer_config_oauth_resource_uri: https://sso.example.org/realms/main/protocol/openid-connect/userinfo
    portainer_config_oauth_redirect_uri: https://portainer.example.org
    portainer_config_oauth_claim_name: portainer_roles
    portainer_config_oauth_admin_claim_regexes: ['^Admin$']
    portainer_config_oauth_team_claims:
      - {regex: '^Auditor$', team: Auditors}
```

## Supported platforms

Debian (the role only calls an HTTP API from the host that runs Portainer; any Linux host with Python works in practice, but only Debian is declared in `meta/main.yml`).

## Dependencies

None.

## License

MIT. See `LICENSE`.
