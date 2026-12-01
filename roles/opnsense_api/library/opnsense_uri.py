#!/usr/bin/python
# SPDX-License-Identifier: MIT-0
"""Drop-in for the parameters of ansible.builtin.uri that this role uses, done by curl.

The Python of a macOS control node is refused connections to the local subnet (Local
Network privacy) while a child process such as curl is not, so every call of the role
runs through here. The result keeps the keys the tasks read: status, content, json.
"""
import json
import os
import subprocess
import tempfile

from ansible.module_utils.basic import AnsibleModule

DOCUMENTATION = r"""
module: opnsense_uri
short_description: HTTP call by curl, with the result shape of ansible.builtin.uri
options:
  url: {type: str, required: true}
  method: {type: str, default: GET}
  headers: {type: dict, default: {}}
  validate_certs: {type: bool, default: true}
  body_format: {type: str, default: raw, choices: [raw, json]}
  body: {type: raw}
  timeout: {type: int, default: 30}
  return_content: {type: bool, default: false}
  status_code: {type: list, elements: int, default: [200]}
"""


def _quote(value):
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def main():
    module = AnsibleModule(
        argument_spec=dict(
            url=dict(type="str", required=True),
            method=dict(type="str", default="GET"),
            headers=dict(type="dict", default={}),
            validate_certs=dict(type="bool", default=True),
            body_format=dict(type="str", default="raw", choices=["raw", "json"]),
            body=dict(type="raw"),
            timeout=dict(type="int", default=30),
            return_content=dict(type="bool", default=False),
            status_code=dict(type="list", elements="int", default=[200]),
        ),
        supports_check_mode=False,
    )
    p = module.params
    headers = dict(p["headers"])
    payload = None
    if p["body"] is not None:
        if p["body_format"] == "json":
            payload = json.dumps(p["body"])
            headers.setdefault("Content-Type", "application/json")
        else:
            payload = p["body"] if isinstance(p["body"], str) else json.dumps(p["body"])

    # Headers go in a curl config on stdin: the credentials never reach the process list.
    config = "".join("header = %s\n" % _quote("%s: %s" % (k, v)) for k, v in headers.items())
    cmd = ["curl", "-sS", "--max-time", str(p["timeout"]), "--config", "-",
           "-X", p["method"].upper(), "-w", "\n%{http_code}"]
    if not p["validate_certs"]:
        cmd.append("-k")
    body_file = None
    try:
        if payload is not None:
            fd, body_file = tempfile.mkstemp(prefix="opnsense_uri_")
            with os.fdopen(fd, "w") as handle:
                handle.write(payload)
            cmd += ["--data-binary", "@" + body_file]
        cmd.append(p["url"])
        run = subprocess.run(cmd, input=config, capture_output=True, text=True)
    finally:
        if body_file:
            os.unlink(body_file)

    result = dict(changed=False, url=p["url"], status=-1, redirected=False)
    if run.returncode != 0:
        module.fail_json(msg="Request failed: %s" % run.stderr.strip(), **result)
    text, _, code = run.stdout.rpartition("\n")
    result["status"] = int(code) if code.isdigit() else -1
    try:
        result["json"] = json.loads(text)
    except ValueError:
        pass
    if p["return_content"]:
        result["content"] = text
    if result["status"] not in p["status_code"]:
        module.fail_json(msg="Status code was %d and not %s: HTTP Error %d" % (
            result["status"], p["status_code"], result["status"]), **result)
    module.exit_json(**result)


if __name__ == "__main__":
    main()
