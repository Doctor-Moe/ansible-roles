"""Filters that compare what an OPNsense API holds with what is declared."""

from ansible.errors import AnsibleFilterError

SELECTED = ("1", "true", "True", 1, True)


def _scalar(value):
    """The string form the API accepts and returns for a field."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (list, tuple)):
        return ",".join(_scalar(item) for item in value)
    return str(value)


def _is_options(node):
    """A choice field is read back as {key: {value: label, selected: 0|1}}."""
    return (
        isinstance(node, dict)
        and bool(node)
        and all(isinstance(v, dict) and "selected" in v for v in node.values())
    )


def _flatten(node, prefix, collapse_options):
    out = {}
    for key, value in (node or {}).items():
        path = prefix + str(key)
        if isinstance(value, dict):
            if collapse_options and _is_options(value):
                picked = [k for k, v in value.items() if v["selected"] in SELECTED]
                out[path] = ",".join(picked)
            elif value:
                out.update(_flatten(value, path + ".", collapse_options))
            else:
                out[path] = ""
        else:
            out[path] = _scalar(value)
    return out


def _same(wanted, found):
    """Lists compare as sets: the API returns them in its own order."""
    wanted, found = wanted.replace("\r", ""), found.replace("\r", "")
    if "," in wanted or "," in found:
        return sorted(wanted.split(",")) == sorted(found.split(","))
    return wanted.strip() == found.strip()


def opnsense_flatten(node):
    """Dotted keys, option fields collapsed to their selected keys."""
    return _flatten(node, "", True)


def opnsense_body(wanted, drop=()):
    """The declared object with every leaf in the string form of the API.

    The top-level keys named in `drop` are left out (fields that are only
    sent when an object is created).
    """
    if not isinstance(wanted, dict):
        raise AnsibleFilterError("opnsense_body expects a dictionary")
    out = {}
    for key, value in wanted.items():
        if key in drop:
            continue
        out[key] = opnsense_body(value) if isinstance(value, dict) else _scalar(value)
    return out


def opnsense_collect(results, root):
    """[{uuid, flat}] from the results of a loop of get calls over rows."""
    out = []
    for result in results:
        node = (result.get("json") or {}).get(root)
        out.append({
            "uuid": result["item"]["uuid"],
            "flat": opnsense_flatten(node),
        })
    return out


def opnsense_changed(wanted, found, ignore=()):
    """The declared fields whose value differs from the one read."""
    flat = _flatten(wanted, "", False)
    return sorted(
        k for k, v in flat.items()
        if k not in ignore and not _same(v, found.get(k, ""))
    )


def opnsense_plan(wanted, found, match, ignore=()):
    """Split declared objects in {create, update, same} by their match keys.

    Objects are matched on the fields named in `match` (dotted keys). A
    declared object matching more than one object read is an error: the
    key does not identify it. The fields named in `ignore` are not compared
    (the firewall does not return them).
    """
    create, update, same = [], [], []
    for item in wanted:
        flat_item = _flatten(item, "", False)
        hits = [
            f for f in found
            if all(_same(flat_item.get(k, ""), f["flat"].get(k, "")) for k in match)
        ]
        if len(hits) > 1:
            raise AnsibleFilterError(
                "more than one object matches %s"
                % {k: flat_item.get(k, "") for k in match}
            )
        if not hits:
            create.append(item)
            continue
        fields = opnsense_changed(item, hits[0]["flat"], ignore)
        if fields:
            update.append({"uuid": hits[0]["uuid"], "wanted": item, "fields": fields})
        else:
            same.append(hits[0]["uuid"])
    return {"create": create, "update": update, "same": same}


class FilterModule:
    def filters(self):
        return {
            "opnsense_flatten": opnsense_flatten,
            "opnsense_body": opnsense_body,
            "opnsense_collect": opnsense_collect,
            "opnsense_changed": opnsense_changed,
            "opnsense_plan": opnsense_plan,
        }
