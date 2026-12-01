rest_endpoint
=============

Works out how the control node reaches the REST API of a pfSense or an
OPNsense firewall, and publishes the result as facts of `localhost`. The role
has no `main` tasks: it is used through `tasks_from`.

On a macOS control node Python cannot open connections to local-network
addresses (the Local Network privacy gate silently denies an unsigned
interpreter), while `ssh` can. The role then opens an ssh port-forward and
points the API at `127.0.0.1`. On any other control node the firewall is
reached directly and its certificate is verified. The tunnel is left running
between plays; stop it with `ssh -O exit -S /tmp/pfsense-rest-tunnel.sock
<user>@<firewall>` (`/tmp/opnsense-rest-tunnel-<port>.sock` for OPNsense).

Entry points
------------

| `tasks_from` | Facts set on `localhost` |
|---|---|
| `pfsense` | `pf_rest_api_host`, `pf_rest_api_port`, `pf_rest_validate_certs` |
| `opnsense` | `opnsense_rest_target`, `opnsense_rest_api_host`, `opnsense_rest_api_port`, `opnsense_rest_validate_certs`, `opnsense_rest_auth` |

Run it before the first API call, on a play whose tasks delegate to
`localhost`, and read the facts through `hostvars['localhost']`.

Requirements
------------

- `ssh`, `lsof` and, optionally, `timeout` or `gtimeout` on a macOS control node.
- pfSense: the variable `pf` (usually from an encrypted variable file) with `rest_host`, the
  firewall's name, and optionally `rest_ssh_user`; `domain_name` renders a
  `{{ domain_name }}` left in `pf.rest_host`.
- OPNsense: a group `opnsense` in the inventory (or `opnsense_target`, the
  inventory name of the firewall to use), `domain_name`, and on that host
  `opnsense_api_key` and `opnsense_api_secret`, optionally `ansible_host` and
  `ansible_private_key_file` (used by the tunnel).

Role variables
--------------

| Variable | Default | Meaning |
|---|---|---|
| `rest_endpoint_pfsense_tunnel_port` | `8445` | Local port of the pfSense tunnel |
| `rest_endpoint_opnsense_tunnel_port` | `8444` | Local port of the OPNsense tunnel; a target's own `rest_endpoint_tunnel_port` overrides it, and its `ansible_ssh_common_args` (a jump host) are passed to the tunnel |
| `rest_endpoint_direct` (a target's own variable) | `false` | Reach that OPNsense directly even from macOS, when the interpreter may connect to its network (the tunnel is for the local subnet only) |
| `rest_endpoint_pfsense_ssh_user` | `pf.rest_ssh_user`, else `root` | Account of the pfSense tunnel |
| `rest_endpoint_opnsense_ssh_user` | `opnsense_rest_ssh_user`, else `root` | Account of the OPNsense tunnel |
| `rest_endpoint_timeout` | `20` | Seconds after which the tunnel setup is abandoned |

A tunnel that cannot be opened in time fails only its own task
(`ignore_errors`); the calls that need it then fail on their own. The check
that the port is free only looks for any listener: choose another port if
something unrelated uses it.

Dependencies
------------

None. A role that reads the facts (for instance `mirror`) takes them as input
and does not depend on this role.

Example
-------

    - hosts: localhost
      connection: local
      gather_facts: false
      tasks:
        - name: "Compute the effective pfSense REST API endpoint"
          ansible.builtin.import_role:
            name: rest_endpoint
            tasks_from: pfsense

Design notes
------------

The tunnel is needed because macOS denies an unsigned interpreter any connection to the local network (Local Network privacy: the connection fails with "No route to host" before a packet leaves), while the signed `ssh` is exempt. On macOS the API is therefore reached through an `ssh` forward on `127.0.0.1`. The forward's remote side targets the firewall's LAN address, because the API refuses requests that arrive on its loopback address.

The tunnel is left running. Stop it with `ssh -O exit -S <socket> <host>`; the socket is named after the port for OPNsense and fixed for pfSense. The target's `rest_endpoint_tunnel_port` and `ansible_ssh_common_args` (a jump host) apply to its own tunnel. On any other control node the firewall is reached directly, with its certificate checked.

## License

MIT. See `LICENSE`.
