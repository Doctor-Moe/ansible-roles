# truenas_certificate

Installs a certificate from FreeIPA as the web UI certificate of a TrueNAS
SCALE server. TrueNAS is not a FreeIPA client, so no certmonger runs on it:
the role does the enrollment-free flow from the controller.

The steps, in order:

1. Read the installed web UI certificate through the TrueNAS API. When it
   covers every name and has more than `truenas_certificate_renew_days` days
   left, the run stops here and changes nothing.
2. On the controller, in a temporary directory (mode 0700, removed at the
   end), generate an RSA 3072 key and a signing request: the common name is
   the first name, every name is a DNS name of the request.
3. On the first host of the `ipaserver` group, create a host entry and a
   service principal `HTTP/<name>` (both forced: the names need not be in the
   IPA DNS zone) for every name. The extra names are managed by the first one,
   as `freeipa_cert` does for its extra names. Then `kinit admin` in a private
   credential cache, `ipa cert-request` with the profile `caIPAserviceCert`,
   and fetch the certificate and `/etc/ipa/ca.crt` back to the controller. The
   temporary files and the ticket are removed on the server afterwards.
4. Import the certificate and its key through `certificate.create`
   (`CERTIFICATE_CREATE_IMPORTED`), named `<truenas_certificate_name>-<YYYYMMDD>`
   from the certificate's `notBefore`. The import is a job; the role waits for it.
   Nothing is deleted: the earlier certificates stay on the server.
5. Set the web UI certificate (`system.general.update`), restart the web UI
   (`system.general.ui_restart`, whose dropped connection is a success), and
   poll `system.general.config` for at most 60 s to confirm the switch.
6. From the controller, `openssl s_client` connects to the first name with the
   FreeIPA CA as the only trust anchor, retried for at most 60 s while the UI
   restarts, and asserts `Verification: OK`.

In check mode the reads and the FreeIPA entries are simulated as usual; the
signing request is not sent, nothing is imported, and the verification is
skipped.

## Requirements

- On the controller: the `community.crypto` collection, `openssl`, GNU
  `timeout` (Homebrew's `coreutils` provides it on macOS), and the Python
  package `websocket-client` for the `truenas_api` module of the role. The
  Python that runs the modules needs `cryptography`: the playbook sets
  `ansible_python_interpreter` to the Python running `ansible-playbook`.
- On the FreeIPA server: the `freeipa.ansible_freeipa` collection (its modules
  run there, delegated), `ipalib`, the `ipa` CLI, `kinit`, `kdestroy` and
  `timeout`.
- The TrueNAS server reachable on its API port 443 (WebSocket).
- The names resolve, in both IPv4 and IPv6, to the server's web UI addresses.

## Role Variables

| Variable | Default | Description |
|---|---|---|
| `truenas_certificate_names` | the inventory name and `truenas_certificate_extra_hosts`, each with `truenas_certificate_domain` | Fully qualified names; the first one is the common name and the name checked at the end. Override to set them directly. |
| `truenas_certificate_extra_hosts` | `[]` | Further host names (relative), each becomes a name of the certificate. |
| `truenas_certificate_domain` | none (required) | Domain suffix of the names, without a leading dot. |
| `truenas_certificate_name` | `ui` | Prefix of the imported certificate's name: `<prefix>-<YYYYMMDD>`. |
| `truenas_certificate_renew_days` | `30` | Obtain a certificate when the installed one has fewer days left, or does not cover every name. |
| `truenas_certificate_ipa_principal` | `admin` | The FreeIPA account that creates the entries and requests the certificate; a role limited to host and service entries and certificate requests is enough. |
| `truenas_certificate_admin_password` | `ipa_admin_password` | FreeIPA `admin` password, for `kinit` and the collection's modules. Never printed. |
| `truenas_certificate_ipa_host` | first host of `ipaserver` | The FreeIPA server the entries and the request are made on. |
| `truenas_certificate_api_host` | `ansible_host`, else the inventory name | The TrueNAS API address. |
| `truenas_certificate_validate_certs` | `false` | Check the API's certificate. The default one is self-signed, so this is `false` until the new one is installed. |
| `truenas_certificate_api_key` | none (required) | An API key of an account that holds `CERTIFICATE_READ`, `CERTIFICATE_WRITE`, `SYSTEM_GENERAL_READ` and `SYSTEM_GENERAL_WRITE`: it reads and imports certificates and sets the web UI certificate. |

By default the names are the inventory name and the extra host names, each
with the domain suffix. A caller that sets `truenas_certificate_names` itself
must set it to a non-empty list of fully qualified names.

## Dependencies

No role is required. The caller sets `truenas_certificate_api_key`.
`truenas_certificate_admin_password` (default `ipa_admin_password`) is the
password of the FreeIPA account that creates the entries and requests the
certificate.

## Example Playbook

```yaml
- name: Web UI certificate of the NAS
  hosts: nas01
  connection: local
  gather_facts: false
  vars:
    truenas_certificate_names:
      - nas01.example.net
      - nas01-storage.example.net
    truenas_certificate_api_key: "{{ renewal_account_api_key }}"
  roles:
    - role: truenas_certificate
```

## Limits and what was not tested

- The `truenas_api` module is a copy of the one in `truenas_storage`, with
  the `expect_disconnect` option added for the UI restart. The two copies
  must be kept in step until the module moves to a shared location.
- Not tested against a live system. Assumed, to confirm on the first run:
  - the `certificate.create` arguments for TrueNAS 25.10 (`create_type`,
    `name`, `certificate`, `privatekey`), and that the call answers with a job
    ID that `core.get_jobs` reports as `SUCCESS` or `FAILED`;
  - the shape of `system.general.config`: `ui_certificate` as an object with
    `id`, or as the ID alone (both are read);
  - that `system.general.ui_restart` exists and drops the connection;
  - that `ipa cert-request` keeps every SAN for a name outside the IPA zone
    when the forced service principal and its host entry exist (the role
    asserts this on the issued certificate before importing it);
  - that `kinit` reads the password from standard input when it is not a
    terminal;
  - that `openssl s_client` prints `Verification: OK` with `-verify_hostname`
    and `-verify_return_error`;
  - that RSA 3072 is accepted by the FreeIPA profile and by the TrueNAS import
    (ECDSA is not tried).
- The administrator key is needed because the storage account's roles do not
  cover certificate creation or the web UI setting; this was not checked
  against TrueNAS's role list.
- The FreeIPA steps run once per TrueNAS host of the play, each with that
  host's names; only one TrueNAS host was tried.

## Tested

Locally, with the controller's own tools and no TrueNAS, FreeIPA or
TrueNAS-side changes:

- `ansible-lint` and `--syntax-check` of the playbook pass.
- The CSR tasks, run on the controller with sample names: the request holds
  the common name and both SANs, the key is 3072 bits, and the temporary
  directory is removed.
- The reads and the renewal decision of `tasks/main.yml`, with a stand-in for
  `truenas_api` that replays canned answers: a certificate that covers the
  names with 365 days left is kept (two reads, nothing written); one with
  10 days left goes on to the FreeIPA step (stopped there, no IPA server).
  A `--check` run of the renewal leaves no temporary directory behind.
- The import and the switch of `tasks/install.yml` against the same stand-in:
  the name is `<prefix>-<notBefore date>`, the job is polled, the web UI
  setting is updated and restarted, and the new setting is read back.
- The module's `expect_disconnect` option against a stand-in WebSocket: a
  dropped connection on `system.general.ui_restart` is a success; without the
  option it fails as before.

Not run: the FreeIPA steps (`tasks/ipa.yml`), the verification
(`tasks/verify.yml`), and anything against a real TrueNAS or FreeIPA server.

## License

MIT. See `LICENSE`.
