#!/usr/bin/python
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = r"""
---
module: keycloak_config_flow
short_description: Converge a Keycloak authentication flow and its executions
description:
  - Declares a top-level authentication flow as a tree of sub-flows and
    executions, and brings Keycloak in line with it.
  - Unlike C(middleware_automation.keycloak.keycloak_authentication), it is idempotent
    when executions carry a configuration, and check mode reports the
    changes that a real run would make.
  - Executions and sub-flows that are not declared are removed from the
    flows it manages.
options:
  url:
    description: Base URL of Keycloak (without C(/admin)).
    type: str
    required: true
  auth_realm:
    description: Realm the administrator authenticates to.
    type: str
    default: master
  username:
    description: Administrator user name.
    type: str
    required: true
  password:
    description: Administrator password.
    type: str
    required: true
  validate_certs:
    description: Verify the TLS certificate of Keycloak.
    type: bool
    default: true
  ca_path:
    description: PEM file of the certificate authorities to trust.
    type: path
  realm:
    description: Realm that holds the flow.
    type: str
    required: true
  alias:
    description: Alias of the top-level flow.
    type: str
    required: true
  description:
    description: Description of the top-level flow.
    type: str
    default: ""
  executions:
    description:
      - Ordered children of the flow. A child is either an execution
        (C(provider)) or a sub-flow (C(flow), with its own C(executions)).
        Sub-flow aliases are unique in the whole realm.
    type: list
    elements: dict
    required: true
    suboptions:
      provider:
        description: Provider id of an execution, such as C(auth-cookie).
        type: str
      flow:
        description: Alias of a sub-flow.
        type: str
      requirement:
        description: Requirement of the execution or sub-flow.
        type: str
        choices: [REQUIRED, ALTERNATIVE, CONDITIONAL, DISABLED]
        required: true
      config:
        description:
          - Configuration of an execution, as C(alias) and C(config)
            (a dict of strings).
        type: dict
      executions:
        description: Children of a sub-flow.
        type: list
        elements: dict
author:
  - maintainers
"""

import json

from ansible.module_utils.basic import AnsibleModule
from urllib.parse import quote, urlencode
from ansible.module_utils.urls import open_url


class Keycloak(object):
    def __init__(self, module):
        self.module = module
        p = module.params
        self.base = p["url"].rstrip("/")
        self.validate_certs = p["validate_certs"]
        self.ca_path = p["ca_path"]
        self.token = self._login(p)
        self.realm = p["realm"]

    def _open(self, method, url, data=None, headers=None, form=False):
        hdrs = {"Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        if data is not None and not form:
            hdrs["Content-Type"] = "application/json"
            data = json.dumps(data)
        return open_url(
            url, method=method, data=data, headers=hdrs,
            validate_certs=self.validate_certs, ca_path=self.ca_path,
            timeout=30)

    def _login(self, p):
        url = "%s/realms/%s/protocol/openid-connect/token" % (
            self.base, quote(p["auth_realm"], safe=""))
        form = urlencode({
            "grant_type": "password", "client_id": "admin-cli",
            "username": p["username"], "password": p["password"]})
        try:
            r = self._open("POST", url, data=form, form=True, headers={
                "Content-Type": "application/x-www-form-urlencoded"})
            return json.loads(r.read())["access_token"]
        except Exception as e:  # noqa: BLE001
            self.module.fail_json(msg="Keycloak login failed: %s" % e)

    def call(self, method, path, data=None, allow_missing=False):
        url = "%s/admin/realms/%s%s" % (
            self.base, quote(self.realm, safe=""), path)
        try:
            r = self._open(method, url, data=data,
                           headers={"Authorization": "Bearer " + self.token})
            body = r.read()
            return json.loads(body) if body else None
        except Exception as e:  # noqa: BLE001
            if allow_missing and getattr(e, "code", None) == 404:
                return None
            self.module.fail_json(
                msg="%s %s failed: %s %s" % (
                    method, path, e,
                    e.read().decode("utf-8", "replace")
                    if hasattr(e, "read") else ""))


def qa(alias):
    return quote(alias, safe="")


class Flow(object):
    def __init__(self, kc, check):
        self.kc = kc
        self.check = check
        self.changes = []

    def note(self, text):
        self.changes.append(text)

    def children(self, alias):
        rows = self.kc.call(
            "GET", "/authentication/flows/%s/executions" % qa(alias),
            allow_missing=True) or []
        return [r for r in rows if r.get("level", 0) == 0]

    def ensure_top(self, alias, description):
        flows = self.kc.call("GET", "/authentication/flows") or []
        for f in flows:
            if f["alias"] == alias:
                if f.get("description", "") != description:
                    self.note("update description of flow '%s'" % alias)
                    if not self.check:
                        f["description"] = description
                        self.kc.call("PUT", "/authentication/flows/" + f["id"], f)
                return True
        self.note("create flow '%s'" % alias)
        if not self.check:
            self.kc.call("POST", "/authentication/flows", {
                "alias": alias, "description": description,
                "providerId": "basic-flow", "topLevel": True,
                "builtIn": False})
        return False

    @staticmethod
    def label(item):
        return item.get("flow") or item["provider"]

    @staticmethod
    def matches(row, item):
        if item.get("flow"):
            return row.get("authenticationFlow") and (
                row.get("displayName") == item["flow"])
        return (not row.get("authenticationFlow")
                and row.get("providerId") == item["provider"])

    def reconcile(self, parent, items, exists):
        """Converge the children of flow 'parent'. 'exists' is False when
        the flow is not created yet (check mode): all is then new."""
        rows = self.children(parent) if exists else []
        wanted = set()
        for pos, item in enumerate(items):
            row = next((r for r in rows if self.matches(r, item)), None)
            if row is None:
                self.note("add %s to '%s'" % (self.label(item), parent))
                if self.check:
                    self.descend(item, False)
                    continue
                self.create(parent, item)
                rows = self.children(parent)
                row = next(r for r in rows if self.matches(r, item))
            wanted.add(row["id"])
            self.requirement(parent, row, item)
            self.order(parent, rows, row, pos)
            rows = self.children(parent)
            self.config(row, item)
            self.descend(item, True)
        for row in rows:
            if row["id"] not in wanted:
                self.note("remove '%s' from '%s'" % (
                    row.get("displayName"), parent))
                if not self.check:
                    self.kc.call("DELETE",
                                 "/authentication/executions/" + row["id"])

    def descend(self, item, exists):
        if item.get("flow"):
            self.reconcile(item["flow"], item.get("executions") or [], exists)

    def create(self, parent, item):
        if item.get("flow"):
            self.kc.call(
                "POST", "/authentication/flows/%s/executions/flow" % qa(parent),
                {"alias": item["flow"], "type": "basic-flow",
                 "provider": "registration-page-form", "description": ""})
        else:
            self.kc.call(
                "POST",
                "/authentication/flows/%s/executions/execution" % qa(parent),
                {"provider": item["provider"]})

    def requirement(self, parent, row, item):
        if row.get("requirement") == item["requirement"]:
            return
        self.note("set %s of '%s' to %s" % (
            self.label(item), parent, item["requirement"]))
        if not self.check:
            row = dict(row)
            row["requirement"] = item["requirement"]
            self.kc.call("PUT", "/authentication/flows/%s/executions" % qa(parent), row)

    def order(self, parent, rows, row, pos):
        ids = [r["id"] for r in rows]
        cur = ids.index(row["id"])
        if cur == pos:
            return
        self.note("move '%s' of '%s' to position %d" % (
            row.get("displayName"), parent, pos))
        if not self.check:
            for _ in range(cur - pos):
                self.kc.call(
                    "POST", "/authentication/executions/%s/raise-priority"
                    % row["id"])

    def config(self, row, item):
        want = item.get("config")
        if not want or item.get("flow"):
            return
        cfg_id = (row.get("authenticationConfig") or "")
        if isinstance(cfg_id, dict):
            cfg_id = cfg_id.get("id", "")
        have = (self.kc.call("GET", "/authentication/config/" + cfg_id)
                if cfg_id else None)
        wcfg = dict((k, str(v)) for k, v in (want.get("config") or {}).items())
        if have and have.get("alias") == want["alias"] and (
                have.get("config") or {}) == wcfg:
            return
        self.note("configure %s ('%s')" % (item["provider"], want["alias"]))
        if self.check:
            return
        body = {"alias": want["alias"], "config": wcfg}
        if have:
            body["id"] = cfg_id
            self.kc.call("PUT", "/authentication/config/" + cfg_id, body)
        else:
            self.kc.call(
                "POST", "/authentication/executions/%s/config" % row["id"], body)


def main():
    module = AnsibleModule(
        argument_spec=dict(
            url=dict(type="str", required=True),
            auth_realm=dict(type="str", default="master"),
            username=dict(type="str", required=True),
            password=dict(type="str", required=True, no_log=True),
            validate_certs=dict(type="bool", default=True),
            ca_path=dict(type="path"),
            realm=dict(type="str", required=True),
            alias=dict(type="str", required=True),
            description=dict(type="str", default=""),
            executions=dict(type="list", elements="dict", required=True),
        ),
        supports_check_mode=True)
    p = module.params
    kc = Keycloak(module)
    flow = Flow(kc, module.check_mode)
    exists = flow.ensure_top(p["alias"], p["description"])
    flow.reconcile(p["alias"], p["executions"], exists)
    module.exit_json(changed=bool(flow.changes), changes=flow.changes)


if __name__ == "__main__":
    main()
