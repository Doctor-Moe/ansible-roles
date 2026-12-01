ca_trust
========

Adds certificate authorities to the system trust store, for a host that
cannot or should not be enrolled in the directory that issues them (a
hypervisor, an appliance, a build machine). The role installs what it is
given; where the certificate comes from is the caller's business.

Requirements
------------

Debian family (`update-ca-certificates`) or RedHat family
(`update-ca-trust`), systemd or not. The play gathers facts (the `min`
subset is enough). The tasks do not escalate: run the play with `become`
unless the account is root.

Role Variables
--------------

| Variable | Default | Description |
|---|---|---|
| `ca_trust_certificates` | `[]` | List of `{name, pem, state}`. `name` is the file name (without `.crt`), `pem` the certificate, `state` `present` (default) or `absent` (then `pem` is not needed). |

After the run, the fact `ca_trust_changed` says whether the store changed,
so a caller can restart a daemon that reads it only at start.

Dependencies
------------

None.

Example Playbook
----------------

```yaml
- hosts: hypervisors
  become: true
  tasks:
    - name: "Read the CA certificate from a host that has it"
      delegate_to: ipa.example.org
      ansible.builtin.slurp:
        src: /etc/ipa/ca.crt
      register: ca

    - ansible.builtin.include_role:
        name: ca_trust
      vars:
        ca_trust_certificates:
          - name: example-ca
            pem: "{{ ca.content | b64decode }}"

    - name: "Restart what reads the store at start"
      when: ca_trust_changed | bool
      ansible.builtin.service:
        name: pveproxy
        state: restarted
```

Checking it works
-----------------

`openssl s_client -connect <host>:443 -servername <host> </dev/null` (or
`curl https://<host>/`) verifies against the system store: the verify
code is `0` once the authority is trusted.

## License

MIT. See `LICENSE`.
