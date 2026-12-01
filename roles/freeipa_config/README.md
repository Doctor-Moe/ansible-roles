freeipa_config
==============

Declares the content of a FreeIPA directory in Ansible variables and
brings a running FreeIPA server in line with it: ID ranges, groups and
their members, HBAC rules, users and LDAP system accounts. Adding a
group or a user is a change to the variables, not a session in the web
interface or the `ipa` command.

Out of scope: installing FreeIPA, DNS, certificates, sudo rules, host
groups, and deleting anything that no deletion list names (an object removed from the
variables stays in the directory).

Requirements
------------

- An installed FreeIPA server; the role runs on one server only, the
  directory replicates to the others.
- The `freeipa.ansible_freeipa` and `community.general` collections.
- For system accounts, the `python3-ldap` package, which the role
  installs, and the Directory Manager password.
- `become: true`.

Role Variables
--------------

Required, no defaults:

| Variable | |
|---|---|
| `freeipa_config_admin_password` | Password of the FreeIPA `admin` user. |
| `freeipa_config_dm_password` | Directory Manager password, only with `freeipa_config_sysaccounts`. |
| `freeipa_config_user_passwords` | Optional (default `{}`): initial passwords by user name, for users declared without a `password`. Keeps the users in plain text and the passwords in an encrypted file. |

Defaults:

| Variable | Default | |
|---|---|---|
| `freeipa_config_admin_principal` | `admin` | FreeIPA administrator. |
| `freeipa_config_ldap_uri` | `""` (`ldaps://` + `host` of `/etc/ipa/default.conf`) | Directory server, always TLS. |
| `freeipa_config_ca_file` | `/etc/ipa/ca.crt` | CA that verifies the server certificate. |
| `freeipa_config_email_domain` | `""` (server setting untouched) | Default domain of the address a user declared without `email` receives (`ipaconfig`); existing users keep theirs. |
| `freeipa_config_hbac_disable_allow_all` | `false` | Disables the built-in `allow_all` rule; refused while no rule is declared. |

Declarations, all empty by default. Each entry takes the options of the
matching module, plus the keys named below:

| Variable | Module | Keys |
|---|---|---|
| `freeipa_config_idranges` | `ipaidrange` | `name`, `base_id`, `range_size`, `rid_base`, `secondary_rid_base` |
| `freeipa_config_groups` | `ipagroup` | `name`, `description`, `gid`, `nonposix`; members: `user`, `group` |
| `freeipa_config_hbac_rules` | `ipahbacrule` | `name`, `description`, `usercategory`, `hostcategory`, `servicecategory`, `group`, `hostgroup`, `hbacsvc` |
| `freeipa_config_users` | `ipauser` | `name`, `first`, `last`, `email`, `uid`, `gid`, `noprivate`, `shell`, `sshpubkey`, `password`, `update_password` |
| `freeipa_config_sysaccounts` | `ldap_entry` | `name`, `password`, `samba` (default `false`: also lets the account read the Samba attributes, the NT hash included, of every user, for an SMB server that authenticates against the directory) |
| `freeipa_config_pwpolicies` | `ipapwpolicy` | `name` (a group), `priority`, `maxlife`, `minlife`, `history`, `minclasses`, `minlength`, `maxfail`, `failinterval`, `lockouttime`, `gracelimit`, `dictcheck`, `usercheck`, `state` |
| `freeipa_config_samba_noexpire_users` | LDAP, over the local socket | subset of the Samba users whose password never expires on the SMB side (flag `X` in `sambaAcctFlags`), for accounts whose password is stored on devices |
| `freeipa_config_samba_domain` | LDAP | name of the `sambaDomain` object (the workgroup) created under `cn=accounts` with the directory's domain SID, readable by the system accounts that carry `samba: true`; empty creates none |
| `freeipa_config_samba_domain_policy` | LDAP | password policy attributes written on that object (`sambaMaxPwdAge`, `sambaMinPwdAge`, `sambaMinPwdLength`, lockout and history fields); the defaults never expire a password, as an SMB server reads a missing age as expired |
| `freeipa_config_samba_users` | LDAP, over the local socket | user names that receive `sambaSamAccount`, `sambaSID`, `sambaAcctFlags`, `sambaPwdLastSet` (set once, as an SMB server refuses a login without it) and `sambaNTPassword` (seeded from the MD4 of the password in `freeipa_config_user_passwords` when there is one, sent on stdin and never printed; FreeIPA refreshes it at every password change) |
| `freeipa_config_users_absent` | `ipauser` | user names to delete |
| `freeipa_config_groups_absent` | `ipagroup` | group names to delete |

Behaviour worth knowing:

- Order: ID ranges, groups, HBAC rules, users, group members, system
  accounts. Members are added last, so a group may name users and groups
  declared in the same run. A nested group is a member of the group that
  contains it: put it in the container's `group` list.
- Members are only ever added; removing a name from a list changes
  nothing in the directory. Deleting is explicit: a user or group named in
  `freeipa_config_users_absent` or `freeipa_config_groups_absent` is removed, last,
  after the policies; a name declared both present and absent, or a built-in object
  (`freeipa_config_protected_names`), stops the run.
- A password policy attaches to a group and, for a user in several groups, the lowest
  `priority` number wins. `maxlife` is in days, from 0 to 20000. A group the check did
  not create gets its policy previewed, not applied.
- A user's password is its entry's `password`, else
  `freeipa_config_user_passwords[<name>]`; it is applied when the user is
  created (`update_password: on_create`). Set this way, the password
  is not expired (it lasts as long as the password policy allows, 90
  days by default); its owner can change it in the web interface. A user with a
  `uid` and without `noprivate` gets a private group with the same ID.
- A system account is an LDAP entry under `cn=sysaccounts,cn=etc`,
  readable by authenticated binds with FreeIPA's default permissions (it
  reads users, groups and their memberships, not passwords). Its password
  is kept in line on every run; the change is not previewed under
  `--check`.
- Disabling `allow_all` takes effect for every IPA user at once: declare
  the rules that must keep working in the same run.
- Tags: `freeipa-config` (all), `idranges`, `groups`, `hbac`, `users`,
  `sysaccounts`.

Entry point `only-users.yml`
----------------------------

`tasks_from: only-users.yml` declares the users of `freeipa_config_only_users`
alone. Each entry is `{name, groups}`; the users get the first name `SSO`, the
last name of their `name`, no login shell (`/sbin/nologin`) and the e-mail
address `name@freeipa_config_only_users_domain`. The lists of the other
entries are emptied for that run, so nothing else in the directory is touched.
`freeipa_config_only_users_state: absent` removes the listed users instead.

Dependencies
------------

None.

Example Playbook
----------------

    - name: Declare the FreeIPA directory content
      hosts: ipaserver[0]
      become: true
      roles:
        - freeipa_config

with, in the inventory:

    freeipa_config_admin_password: "{{ ipa_admin_password }}"
    freeipa_config_hbac_disable_allow_all: true
    freeipa_config_hbac_rules:
      - name: AdminsEverywhere
        group: [Admins]
        hostcategory: all
        servicecategory: all
    freeipa_config_groups:
      - name: Admins
        description: Administrators
        user: [alice]
    freeipa_config_users:
      - name: alice
        first: Alice
        last: Example
        email: [alice@example.org]
        password: "{{ alice_initial_password }}"

## License

MIT. See `LICENSE`.
