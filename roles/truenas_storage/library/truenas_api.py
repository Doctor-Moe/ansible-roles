#!/usr/bin/python
# -*- coding: utf-8 -*-
DOCUMENTATION = r"""
---
module: truenas_api
short_description: Call a method of the TrueNAS API (JSON-RPC 2.0 over WebSocket)
description:
  - Logs in with an API key, calls one method and returns its result. TrueNAS deprecates the REST API and removes it in 26.04.
  - Runs on the controller (delegate_to localhost); needs the Python package websocket-client there.
options:
  host:
    description: Address or name of the server, port 443.
    required: true
    type: str
  api_key:
    description: An API key of the server.
    required: true
    type: str
  method:
    description: The method, for example C(service.query) or C(iscsi.portal.create).
    required: true
    type: str
  params:
    description: The parameters of the method, as a list.
    type: list
    elements: raw
    default: []
  write:
    description: The call changes the server: it is not made in check mode and the task is reported as changed.
    type: bool
    default: false
  validate_certs:
    description: Check the certificate (the default one of TrueNAS is self-signed).
    type: bool
    default: false
  timeout:
    description: Seconds to wait for the connection and the answer.
    type: int
    default: 60
  expect_disconnect:
    description:
      - The method ends the connection, as C(system.general.ui_restart) does when it restarts the web server.
      - A connection closed or timed out while waiting for the answer is then a success, and the result is C(none).
    type: bool
    default: false
"""
RETURN = r"""
result:
  description: What the method returned.
  returned: success
"""
import json
import ssl
import time

from ansible.module_utils.basic import AnsibleModule


class RateLimited(Exception):
    pass


def call(module, ws, counter, method, params):
    counter[0] += 1
    ws.send(json.dumps({"jsonrpc": "2.0", "id": counter[0], "method": method, "params": params}))
    while True:
        message = json.loads(ws.recv())
        if message.get("id") == counter[0]:
            if "error" in message:
                err = message["error"]
                if method == "auth.login_with_api_key" and "Rate Limit" in str(err.get("message", err)):
                    raise RateLimited()
                detail = err.get("data", {}).get("reason") if isinstance(err.get("data"), dict) else None
                module.fail_json(msg=f"{method}: {err.get('message', err)}" + (f" ({detail})" if detail else ""))
            return message.get("result")


def main():
    module = AnsibleModule(
        argument_spec=dict(
            host=dict(type="str", required=True),
            api_key=dict(type="str", required=True, no_log=True),
            method=dict(type="str", required=True),
            params=dict(type="list", elements="raw", default=[]),
            write=dict(type="bool", default=False),
            validate_certs=dict(type="bool", default=False),
            timeout=dict(type="int", default=60),
            expect_disconnect=dict(type="bool", default=False),
        ),
        supports_check_mode=True,
    )
    p = module.params
    if p["write"] and module.check_mode:
        module.exit_json(changed=True, result=None)
    try:
        import websocket
    except ImportError:
        module.fail_json(msg="the Python package websocket-client is needed on the controller")
    sslopt = {} if p["validate_certs"] else {"cert_reqs": ssl.CERT_NONE, "check_hostname": False}
    try:
        ws = websocket.create_connection(f"wss://{p['host']}/api/current", sslopt=sslopt, timeout=p["timeout"])
    except Exception as exc:
        module.fail_json(msg=f"cannot connect to {p['host']}: {exc}")
    counter = [0]
    result = None
    try:
        # The server rate-limits logins, and a run makes one per call: wait and retry for up to two minutes.
        for attempt in range(12):
            try:
                logged_in = call(module, ws, counter, "auth.login_with_api_key", [p["api_key"]])
                break
            except RateLimited:
                time.sleep(10)
        else:
            module.fail_json(msg="auth.login_with_api_key: rate limit still exceeded after two minutes")
        if logged_in is not True:
            module.fail_json(msg="the API key was refused")
        result = call(module, ws, counter, p["method"], p["params"])
    except (websocket.WebSocketException, OSError):
        # The server drops the connection while it restarts its web server.
        if not p["expect_disconnect"]:
            raise
    finally:
        try:
            ws.close()
        except (websocket.WebSocketException, OSError):
            pass
    module.exit_json(changed=p["write"], result=result)


if __name__ == "__main__":
    main()
