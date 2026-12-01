# ascender_config

Brings a running Ascender (or AWX) controller in line with a declared list of projects, through its REST API. Each
declared project becomes an organization holding its credentials, source-control projects, inventories, job templates,
surveys and schedules. A run is idempotent: it reads each object, creates it when missing and patches only the fields
that differ. Nothing is ever deleted except a template declared with `state: absent`.

The role uses `ansible.builtin.uri` only, so it adds no collection to pin. It runs on a controller that can reach the
API (`localhost` with `connection: local`).

## Requirements

- An administrator account of the controller (`ascender_config_admin`, `ascender_config_admin_password`).
- The execution environment must carry whatever the playbooks import (Python libraries, collections, the binaries a
  vars plugin calls). The default image does not carry the libraries of a hand-built virtual environment: build one,
  and name it in `ascender_config_execution_environment`.

## Building the execution environment

`files/execution-environment/` is an `ansible-builder` definition (version 3) on the Ascender default execution
environment image. Every input is pinned in that directory, so two builds of one commit give the same content:

| Input | Where | Pin |
|---|---|---|
| Base image | `execution-environment.yml` | tag and digest (`latest@sha256:...`) |
| `ansible-core` | `execution-environment.yml` | exact version (2.21 line: the newest the base image's Python 3.12 supports) |
| `sops` | `execution-environment.yml` | `ARG SOPS_VERSION`, checked against the release's checksum file |
| Python packages | `requirements.txt` | exact versions |
| Collections | `collections.yml` | exact versions (git entries by tag) |

`build.sh <work-dir> <image-tag> [collections-file]` copies the definition into a context, stages the collections file
and runs `ansible-builder build --container-runtime podman`. It needs `ansible-builder`, `podman`, `curl` and network
access to GitHub and the collection servers. Ascender pulls the image by the tag given.

The default image ships a 2.16 core, below the minimum of recent collections, which then warn on every load; raise the
`ansible-core` pin only with the base image's Python. A collection a playbook starts using is added to `collections.yml`.
A dependency bot can follow every pin: the base image (docker datasource, tag plus digest), `ansible-core` (PyPI),
`SOPS_VERSION` (GitHub releases of the `sops` project), `requirements.txt` and `collections.yml`.

Run for real: a build from the pinned files themselves on a podman host, then the core version (2.21.6), the runner
version, the `sops` version, the Python imports, no "does not support Ansible version" warning, the installed versions
of the main collections against `collections.yml`, and a module call inside the image. Not tested: a job launched from
Ascender with the image, and `sysctl`-based modules (the image has no `sysctl`).

## Variables

| Variable | Default | Meaning |
|---|---|---|
| `ascender_config_manage` | `false` | A run touches nothing unless this is true. |
| `ascender_config_url` | placeholder | Base URL of the controller. |
| `ascender_config_ca_file` | `$REQUESTS_CA_BUNDLE` | PEM file of the CAs to trust; empty: system roots. TLS is always verified. |
| `ascender_config_ee_credential_organization` | `Default` | Organization that owns the registry credentials of the execution environments. |
| `ascender_config_templates_absent` | `[]` | Names of job templates deleted in whichever organization holds them, for a project that is no longer managed. |
| `ascender_config_admin`, `ascender_config_admin_password` | `admin`, empty | API account; the password is never logged. |
| `ascender_config_execution_environments` | empty | Execution environments created from a registry image: `{name, image, pull, description, credential: {name, host, username, password}}`; the credential (type Container Registry, no organization) becomes the pull secret of the job pods. |
| `ascender_config_execution_environment` | empty | Name of the execution environment set on projects, sources and templates. |
| `ascender_config_schedules_enabled` | `false` | Schedules are created disabled unless true. |
| `ascender_config_rotate` | `false` | Rewrite credential inputs of existing objects (they are write-only and cannot be compared). |
| `ascender_config_timezone` | `Europe/Paris` | Time zone of the cron expressions. |
| `ascender_config_administrators` | `[]` | Usernames made system administrators. A user that has not signed in yet is reported and picked up by a later run; the flag is never lowered. |
| `ascender_config_projects` | `[]` | The declaration; its shape is in `defaults/main.yml`. |

## Mapping of a template

- `arguments` is read like an `ansible-playbook` command line: `-e key=value` becomes an extra variable, `--tags` and
  `--skip-tags` the tags, `--check` a check job, `--diff` the diff mode. Any other argument is refused.
- `limit` is joined with commas; `allow_override_limit` asks for the limit at launch.
- A survey of `enum`, `int` or text variables becomes a survey specification. An enumeration keeps the value of each
  choice: the controller has no separate label.
- A schedule takes a daily (`M H * * *`) or weekly (`M H * * D`) cron expression and becomes an iCalendar rule; any
  other expression is refused.
- An environment becomes a credential type whose injector exports each variable (secrets are masked), and a credential
  of that type attached to the templates that name the environment.
- The credential of an inventory's `key` is attached to every template that uses the inventory.

## Limits

- Objects absent from the declaration are left alone; there is no prune.
- The controller clones a project with all its submodules and has no per-template choice. `ascender_config_task_env` adds Git settings to the
  instance-wide job setting `AWX_TASK_ENV`; with `GIT_CONFIG_COUNT` and `GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n` set to `submodule.<name>.update=none`,
  every submodule not listed is skipped by every clone. The caller works out the list; the role only merges the variables.
- An inventory is loaded from a file of a project, so the execution environment must resolve its variables.

## Example

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - ansible.builtin.include_role:
        name: ascender_config
      vars:
        ascender_config_manage: true
        ascender_config_url: https://ascender.example.com
        ascender_config_admin_password: "{{ vault_admin_password }}"
        ascender_config_projects:
          - name: Operations
            credentials: [{name: git, kind: scm, private_key: "{{ git_key }}"}]
            repositories: [{name: code, url: "ssh://git@git.example.com/code.git", branch: main, key: git}]
            inventories: [{name: hosts, repository: code, path: inventory.yml}]
            templates:
              - name: Upgrade packages
                playbook: playbooks/upgrade.yml
                repository: code
                inventory: hosts
                arguments: [--tags, upgrade]
                schedules: [{cron: "30 7 * * *", active: true}]
```

## What was run for real

Run for real against an Ascender 25.6.3 controller: six organizations holding 38 job templates, their surveys, six
disabled schedules, SSH credentials, environment credential types, projects that synchronised from Git, and
inventories loaded from a file of a project (64 and 7 hosts). A second run over all of them changed nothing (881
tasks, 0 changed).

Not run: a job launched from any template, so nothing proves that the execution environment resolves the playbooks'
Python libraries and collections, or that the controller reaches the managed hosts. Check mode is not supported on a
first run, because an object that does not exist yet has no identifier for the objects that depend on it.

Two behaviours to know. The controller refuses `ANSIBLE_*` variables in a credential, so the role merges them into
the instance-wide job setting `AWX_TASK_ENV` (it applies to every job). A project that clones a repository with many
submodules is slow the first time: size `ascender_config_sync_retries` from the measured clone time.

## Dependencies

None.

## Variable examples

From `defaults/main.yml`:

```yaml
One organization per entry. Each entry holds: name, credentials, environments, repositories, inventories, templates.
  credentials:  [{name, kind: scm|machine, private_key, passphrase, username}]
  environments: [{name, vars: {}, env: {}, secrets: [{name, value}]}]
  repositories: [{name, url, branch, key}]
  inventories:  [{name, repository, path, key}]
  templates:    [{name, description, playbook, repository, inventory, credentials, environments, limit, allow_override_limit,
                  arguments, survey, schedules: [{cron, active}], state}]
```

## License

MIT. See `LICENSE`.
