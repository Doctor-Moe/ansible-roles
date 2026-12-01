"""Filters for the semaphore_config role."""

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import json
import re
from datetime import datetime, timedelta, timezone

# Declaration key -> key of the template's 'task_params'.
_PARAMS = {
    "limit": "limit",
    "tags": "tags",
    "skip_tags": "skip_tags",
    "allow_override_limit": "allow_override_limit",
    "allow_override_tags": "allow_override_tags",
    "allow_override_skip_tags": "allow_override_skip_tags",
    "allow_debug": "allow_debug",
}

# The API takes these as lists: a text value would be sent as a boolean and refused when a task is started.
_LIST_PARAMS = ("limit", "tags", "skip_tags")


def semaphore_by_name(objects):
    """Index a list of API objects by their 'name'."""
    return {obj["name"]: obj for obj in objects or []}


def semaphore_ids(names, by_name):
    """Identifiers of the named objects that exist; the others are left
    out (they are about to be created)."""
    return [by_name[n]["id"] for n in names or [] if n in by_name]


def semaphore_survey(variables):
    """Bring survey variables, as declared or as the API returns them, to
    one shape, so that two lists can be compared with '=='.

    The API leaves out every empty field; a declaration may leave out any
    of them too.
    """
    out = []
    for var in variables or []:
        values = [
            {"name": str(v.get("name", "")), "value": str(v.get("value", ""))}
            for v in var.get("values") or []
        ]
        out.append(
            {
                "name": var["name"],
                "title": var.get("title") or var["name"],
                "description": var.get("description") or "",
                "type": var.get("type") or "",
                "target": var.get("target") or "",
                "required": bool(var.get("required", False)),
                "default_value": str(var.get("default_value") or ""),
                "values": values,
            }
        )
    return out


def semaphore_secret_ops(new, upd, live):
    """Secret operations of an environment update, in the API's shape.

    'new' are declared secrets Semaphore lacks, 'upd' the ones it holds
    and that are to be replaced, 'live' the secrets it holds by name.
    """
    ops = []
    for sec in new or []:
        ops.append(
            {
                "name": sec["name"],
                "type": sec.get("type") or "env",
                "secret": str(sec["value"]),
                "operation": "create",
            }
        )
    for sec in upd or []:
        ops.append(
            {
                "id": live[sec["name"]]["id"],
                "name": sec["name"],
                "type": sec.get("type") or "env",
                "secret": str(sec["value"]),
                "operation": "update",
            }
        )
    return ops


def _live_arguments(live):
    try:
        return json.loads(live.get("arguments") or "[]")
    except ValueError:
        return None


def semaphore_template_diff(item, live):
    """Names of the declared run options (arguments, limit, tags...) whose
    live value differs. Options the declaration leaves out are not
    compared."""
    out = []
    if "arguments" in item:
        if _live_arguments(live) != [str(a) for a in item["arguments"]]:
            out.append("arguments")
    if "branch" in item:
        if (live.get("git_branch") or "") != item["branch"]:
            out.append("branch")
    if "allow_override_args" in item:
        if bool(live.get("allow_override_args_in_task", False)) != bool(
            item["allow_override_args"]
        ):
            out.append("allow_override_args")
    params = live.get("task_params") or {}
    for decl, key in _PARAMS.items():
        if decl not in item:
            continue
        want = item[decl]
        if decl in _LIST_PARAMS and isinstance(want, str):
            want = [want]
        have = params.get(key)
        if isinstance(want, list):
            if (list(have) if isinstance(have, list) else []) != [str(w) for w in want]:
                out.append(decl)
        elif bool(have) != bool(want):
            out.append(decl)
    return out


def semaphore_template_options(item, live):
    """The run options of a template, as the API takes them: the live
    ones, overridden by what the declaration states."""
    out = {}
    if "arguments" in item:
        out["arguments"] = json.dumps(
            [str(a) for a in item["arguments"]], separators=(",", ":")
        )
    if "branch" in item:
        out["git_branch"] = item["branch"]
    if "allow_override_args" in item:
        out["allow_override_args_in_task"] = bool(item["allow_override_args"])
    params = dict(live.get("task_params") or {})
    changed = False
    for decl, key in _PARAMS.items():
        if decl in item:
            want = item[decl]
            if decl in _LIST_PARAMS and isinstance(want, str):
                want = [want]
            params[key] = (
                [str(w) for w in want] if isinstance(want, list) else bool(want)
            )
            changed = True
    if changed:
        out["task_params"] = params
    return out


def semaphore_workflow_chain(workflow):
    """Template identifiers of a live workflow, in the order of its edges
    (the workflows declared here are linear chains)."""
    nodes = {n["id"]: n["template_id"] for n in workflow.get("nodes") or []}
    nxt = {}
    targets = set()
    for e in workflow.get("edges") or []:
        nxt[e["source_node_id"]] = e["destination_node_id"]
        targets.add(e["destination_node_id"])
    starts = [i for i in nodes if i not in targets]
    chain = []
    cur = starts[0] if starts else None
    while cur in nodes and cur not in chain:
        chain.append(cur)
        cur = nxt.get(cur)
    return [nodes[i] for i in chain]


def semaphore_workflow_body(item, project_id, template_ids, workflow_id=None):
    """Body of a workflow create or update: one node per step, linked in
    order. The node numbers only serve to tie the edges; the server
    assigns its own."""
    condition = item.get("condition") or "on_success"
    nodes = [
        {"id": i + 1, "template_id": tid, "kind": "task"}
        for i, tid in enumerate(template_ids)
    ]
    edges = [
        {
            "source_node_id": i + 1,
            "destination_node_id": i + 2,
            "condition": condition,
        }
        for i in range(len(nodes) - 1)
    ]
    body = {
        "project_id": project_id,
        "name": item["name"],
        "description": item.get("description") or "",
        "nodes": nodes,
        "edges": edges,
    }
    if workflow_id:
        body["id"] = workflow_id
    return body


_FINISHED = ("success", "error", "stopped", "rejected")
_STAMP = re.compile(
    r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:?\d\d)?$"
)


def _created(task):
    """When a task was created, as an aware datetime (UTC when the API
    gives no offset)."""
    m = _STAMP.match(str(task.get("created") or ""))
    if not m:
        return None
    when = datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")
    zone = m.group(3)
    if zone in (None, "Z"):
        return when.replace(tzinfo=timezone.utc)
    sign = -1 if zone[0] == "-" else 1
    digits = zone[1:].replace(":", "")
    offset = timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
    return when.replace(tzinfo=timezone(sign * offset))


def semaphore_tasks_to_purge(
    tasks, keep_days=30, keep_last=0, ids=None, statuses=None, now=None
):
    """Identifiers of the tasks to delete, oldest first.

    A task qualifies when it is finished ('statuses', by default success,
    error, stopped and rejected: a waiting or running one is never
    deleted) and either listed in 'ids' (a list, or a text holding numbers), or older than 'keep_days' days
    and not among the 'keep_last' newest ones of its template.
    """
    statuses = list(statuses or _FINISHED)
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=int(keep_days))
    if isinstance(ids, str):  # "19, 22" from a form
        ids = re.findall(r"\d+", ids)
    wanted = {int(i) for i in ids or []}
    newest = {}
    for task in sorted(tasks or [], key=lambda t: t["id"], reverse=True):
        tid = task.get("template_id")
        newest.setdefault(tid, []).append(task["id"])
    protected = set()
    for kept in newest.values():
        protected.update(kept[: int(keep_last)])
    out = []
    for task in tasks or []:
        if task.get("status") not in statuses:
            continue
        if task["id"] in wanted:
            out.append(task["id"])
            continue
        created = _created(task)
        if created is not None and created < cutoff and task["id"] not in protected:
            out.append(task["id"])
    return sorted(out)


class FilterModule(object):
    def filters(self):
        return {
            "semaphore_by_name": semaphore_by_name,
            "semaphore_ids": semaphore_ids,
            "semaphore_survey": semaphore_survey,
            "semaphore_secret_ops": semaphore_secret_ops,
            "semaphore_template_diff": semaphore_template_diff,
            "semaphore_template_options": semaphore_template_options,
            "semaphore_workflow_chain": semaphore_workflow_chain,
            "semaphore_workflow_body": semaphore_workflow_body,
            "semaphore_tasks_to_purge": semaphore_tasks_to_purge,
        }
