semaphore_config
================

Declares [Semaphore UI](https://github.com/semaphoreui/semaphore) projects
in Ansible variables and brings a running Semaphore in line with them,
through its API: the project, its keys, repositories, inventories,
variable groups (with their secrets), and task templates (with their
survey variables). Adding a project, a template or a survey variable is a
change to the variables, not a session in the web interface.

Out of scope: installing Semaphore, creating users, roles other than the
read-only one, integrations, runners and views.

Requirements
------------

- A running Semaphore (2.19 or later) whose API the host reaches, by
  default on `http://127.0.0.1:3000`, the address of a Semaphore bound to
  the loopback of the host the role runs on.
- Its administrator account: `semaphore_config_admin` and
  `semaphore_config_admin_password`.

Role Variables
--------------

    semaphore_config_manage: false          # off: a run touches nothing
    semaphore_config_url: http://127.0.0.1:3000
    semaphore_config_validate_certs: true
    semaphore_config_admin: admin
    semaphore_config_admin_password: ""     # required
    semaphore_config_rotate: false          # replace stored secrets
    semaphore_config_projects: []           # see below

A project, with every list optional:

    - name: Self-Service
      access_keys:
        - name: git
          type: ssh                         # ssh, login_password or none
          login: git
          private_key: "{{ some_secret }}"  # only to create the key
          passphrase: ""                    # of the private key, if it has one
        - name: none
          type: none
      repositories:
        - name: tools
          url: ssh://git@git.example.org/tools.git
          branch: master                    # default: master
          key: git                          # access key, by name
          submodules: auto                  # optional, read by the Semaphore installer role (a
                                            # list of paths, or 'auto'; only
                                            # these are cloned); this role
                                            # ignores it
      inventories:
        - name: tools
          type: file                        # file, static, static-yaml
          path: inventory/hosts.yml
          repository: tools                 # for the type 'file'
          key: none                         # user credential, by name
          become_key: none                  # optional
      environments:                         # "variable groups"
        - name: Credentials
          vars: {}                          # extra variables
          env: {}                           # environment variables
          secrets:
            - name: API_TOKEN               # environment variable
              value: "{{ some_secret }}"
              type: env                     # env (default) or var
      templates:
        - name: Create guest
          playbook: playbooks/create.yml    # from the repository root
          repository: tools
          inventory: tools
          environments: [Credentials]
          description: ""
          arguments: [--tags, create]       # command line options
          limit: ["!all"]                   # default Limit; this one
                                            # matches no host
          allow_override_limit: true        # the Limit field of the run
          tags: []                          # default tags
          allow_override_tags: false
          requires:                         # read by the Semaphore installer role
            collections: [community.general]
          survey:
            - name: target                  # variable sent to the play
              title: Target                 # label of the form field
              type: enum                    # '' (string), int, enum,
                                            # secret or text
              required: true
              default_value: ""
              values:
                - {name: host01, value: host01}

Run options are only compared and sent when the declaration states them
(`arguments`, `allow_override_args`, `limit`, `tags`, `skip_tags` and
their `allow_override_*` counterparts, `allow_debug`); an existing template
keeps the ones it does not name. `branch` on a template runs it from that
branch of its repository instead of the repository's own: a fix is tested
through Semaphore from its `fix/*` branch before it is merged. A default Limit that matches no host
(`["!all"]`) makes a run whose Limit was forgotten fail instead of
reaching every host. The run dialog pre-fills the Limit field with that
default: remove the `!all` chip before adding hosts, because `!all,host`
matches nothing.

A template declared with `state: absent` (its `name` is enough) is deleted with its schedules.
A template may carry `schedules` (`{name, cron, active, message}`; a cron expression in the server's time
zone; `active` is `false` unless stated, so that a schedule does not run before it has been looked at). Created
when missing and brought in line otherwise; one that is not declared is left alone, and one is deleted only when
declared with `state: absent`. The API keeps only a
message with a schedule: a scheduled run uses what its template holds, its Limit and its arguments included,
so a template meant to run on a schedule carries the Limit it needs.

A project, or one of its templates, may carry `requires` (collections,
packages): the Semaphore installer role installs them, and this role ignores the key.

A project may also declare `workflows`, chains of its task templates that
run one after the other; a workflow passes nothing between its steps, so
they suit templates that need no input:

```yaml
      workflows:
        - name: Weekly checks
          description: ""
          steps: [Verify base configuration, PostgreSQL restore rehearsal]
          condition: on_success             # or always
```

Objects are matched by name: those that exist are brought in line, the
others are created, and nothing that is not declared is removed or
touched. A name that differs from the existing one therefore creates a
second object.

How a run works
---------------

`semaphore_config_members` is a list of `{project: <name>, guests: [<logins>]}`:
each login receives the read-only project role (`guest`: no permission to run
or change anything) in that project. It is separate from
`semaphore_config_projects` so the stage reads nothing else of the
declaration. An external (SSO) account exists only after its first sign-in,
so a login Semaphore does not know yet is reported by the task "Show
membership changes" and picked up by a later run.
`--tags semaphore_config-members` runs the stage alone.

### Failure alerts

`semaphore_config_alerts` (`{projects: [names], users: [logins]}`) switches the alert on for the listed projects and users, only where it is not set yet. Semaphore then mails the flagged users when a task of a listed project fails; the mail relay is the one the Semaphore server configures. A project or login Semaphore does not know is reported, not an error. `--tags semaphore_config-alerts` runs the stage alone.

The run works through each project in the order its references need:
project, keys, repositories, inventories, variable groups, task
templates, workflows. A stage reads what Semaphore holds, lists its changes in a
task named "Show what will change in ...", then applies them. A check-mode
run stops at that list, which is its preview; the API calls themselves
cannot be simulated.

Secrets are never read back, since Semaphore does not return them, and
never replaced by accident. A private key or a variable group secret that
exists is left as it is, whatever the declared value is. They are created
when missing and replaced only with `semaphore_config_rotate: true`.
Creating a key without a `private_key`, or a secret without a `value`,
stops the run before anything is changed in that stage.

Fields of an existing object that the declaration does not cover keep
their value.

Authentication
--------------

By default the role logs in as `semaphore_config_admin` with
`semaphore_config_admin_password`. Setting `semaphore_config_api_token`
replaces the login: the token is sent as `Authorization: Bearer ...`. It
carries the rights of the user who created it (account menu, "API Tokens",
"New Token"), so it adds no privilege, only a credential that can be
revoked on its own. Keep it in an encrypted variable.

Purging the task history
------------------------

Identifiers: once the templates are in line, `semaphore_config_template_ids` lists, for each
declared template, its project, repository and template identifiers with its playbook (the
directory of a run's clone is named after them), for a later task of the same play.

What the declaration no longer names: a renamed or retired task template,
inventory or repository stays in Semaphore, since the stages only create and
update. The last stage lists them (`not declared`) and deletes them only with
`semaphore_config_prune: true`, templates first (they keep their inventory and
repository in use). A template renamed to the name of an existing one takes its
place: it is updated in place, history included. Keys, variable groups and
workflows are never deleted.


`tasks_from: purge` deletes finished tasks and their logs from the
projects (all of them, or the names in `semaphore_config_purge_projects`):

    - ansible.builtin.include_role:
        name: semaphore_config
        tasks_from: purge

A finished task (success, error, stopped, rejected) goes when it is older
than `semaphore_config_purge_keep_days` (30) and not among the newest
`semaphore_config_purge_keep_last` (5) of its template, or when its number
is in `semaphore_config_purge_ids` (a list or a text such as `19, 22`),
whatever its age. A waiting or running task is never deleted. The API
returns only part of a long history, so the purge makes up to
`semaphore_config_purge_max_passes` passes; a check-mode run lists the
first pass only.

Example Playbook
----------------

    - hosts: semaphore
      roles:
        - role: semaphore_config
          vars:
            semaphore_config_manage: true

Design notes
------------

- **Schedule runs.** A schedule runs its template with what the template holds (its Limit and its arguments). The API keeps only a message of its own on a schedule, so a template meant for a schedule carries the Limit it needs.
- **Inactive by default.** `active` is false unless declared, so a new schedule does not run before someone has checked it.

Supported platforms
-------------------

Debian (declared in `meta/main.yml`). The role only calls the Semaphore HTTP API, so the target needs Python and network access to it.

Dependencies
------------

None.


## License

MIT. See `LICENSE`.

# vim: ft=markdown
