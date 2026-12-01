"""Filters that turn declarations written for a command line and a cron table into AWX API fields."""

import json

from ansible.errors import AnsibleFilterError

_DAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]


def parse_arguments(arguments):
    """Split an 'ansible-playbook' argument list into the fields of a job template."""
    out = {"extra_vars": {}, "job_tags": [], "skip_tags": [], "check": False, "diff": False}
    items = list(arguments or [])
    i = 0
    while i < len(items):
        arg = str(items[i])
        if arg in ("--check", "-C"):
            out["check"] = True
        elif arg in ("--diff", "-D"):
            out["diff"] = True
        elif arg in ("-e", "--extra-vars", "--tags", "-t", "--skip-tags"):
            i += 1
            if i >= len(items):
                raise AnsibleFilterError("argument '%s' has no value" % arg)
            value = str(items[i])
            if arg in ("-e", "--extra-vars"):
                if "=" not in value:
                    raise AnsibleFilterError("extra variable '%s' is not key=value" % value)
                key, _, val = value.partition("=")
                out["extra_vars"][key] = val
            elif arg == "--skip-tags":
                out["skip_tags"].append(value)
            else:
                out["job_tags"].append(value)
        else:
            raise AnsibleFilterError("argument '%s' has no equivalent in a job template" % arg)
        i += 1
    out["job_tags"] = ",".join(out["job_tags"])
    out["skip_tags"] = ",".join(out["skip_tags"])
    return out


def cron_to_rrule(cron, timezone="Europe/Paris", start="20260101"):
    """Daily or weekly cron expression ('M H * * *' or 'M H * * D') as an iCalendar rule."""
    fields = str(cron).split()
    if len(fields) != 5 or fields[2] != "*" or fields[3] != "*":
        raise AnsibleFilterError("cron '%s': only 'M H * * *' and 'M H * * D' are converted" % cron)
    minute, hour, _, _, day = fields
    if not (minute.isdigit() and hour.isdigit()):
        raise AnsibleFilterError("cron '%s': minute and hour must be numbers" % cron)
    dtstart = "DTSTART;TZID=%s:%sT%02d%02d00" % (timezone, start, int(hour), int(minute))
    if day == "*":
        rule = "RRULE:FREQ=DAILY;INTERVAL=1"
    elif day.isdigit() and int(day) % 7 in range(7):
        rule = "RRULE:FREQ=WEEKLY;INTERVAL=1;BYDAY=%s" % _DAYS[int(day) % 7]
    else:
        raise AnsibleFilterError("cron '%s': day of the week must be a number or *" % cron)
    return "%s %s" % (dtstart, rule)


def survey_spec(survey, name="", description=""):
    """A Semaphore-style list of survey variables as an AWX survey specification."""
    spec = []
    for item in survey or []:
        kind = item.get("type", "")
        entry = {
            "question_name": item.get("title") or item["name"],
            "question_description": item.get("description", ""),
            "required": bool(item.get("required", False)),
            "variable": item["name"],
            "default": str(item.get("default_value", "")),
        }
        if kind == "enum":
            choices = [str(v["value"]) for v in item.get("values", [])]
            entry["type"] = "multiplechoice"
            entry["choices"] = choices
            if entry["default"] not in choices:
                entry["default"] = ""
        elif kind == "int":
            entry["type"] = "integer"
            entry["min"] = item.get("min", 0)
            entry["max"] = item.get("max", 1000000)
            entry["default"] = int(item["default_value"]) if item.get("default_value") not in (None, "") else ""
        else:
            entry["type"] = "text"
            entry["min"] = 0
            entry["max"] = 1024
        spec.append(entry)
    return {"name": name, "description": description, "spec": spec}


def same(stored, declared):
    """True when a stored field equals a declared one, ignoring the type the API or the template gives it."""
    def flat(value):
        if isinstance(value, (dict, list)):
            return json.dumps(value, sort_keys=True, default=str)
        return "" if value is None else str(value).lower()
    return flat(stored) == flat(declared)


def changed_fields(body, stored, skip=None):
    """Names of the declared fields whose stored value differs; fields in 'skip' are never returned by the API."""
    return [k for k, v in body.items() if k not in (skip or []) and not same(stored.get(k), v)]


def survey_key(spec):
    """The fields of a survey that a declaration sets, to compare a stored survey with a declared one."""
    keys = ("variable", "question_name", "question_description", "required", "type", "choices", "default")
    return [{k: q.get(k, "") for k in keys} for q in spec or []]


def _split_env(environment):
    """The controller refuses ANSIBLE_* variables in a credential: they go to its job settings instead."""
    env = environment.get("env") or {}
    return {k: v for k, v in env.items() if not k.startswith("ANSIBLE_")}


def env_type(environment):
    """Credential type whose injector exports every variable of a declared environment."""
    plain = list(_split_env(environment).keys())
    secrets = {s["name"] for s in environment.get("secrets") or []}
    names = plain + [s["name"] for s in environment.get("secrets") or []]
    fields = [{"id": n, "label": n, "type": "string", "secret": n in secrets} for n in names]
    injectors = {"env": {n: "{{ " + n + " }}" for n in names}}
    return {"inputs": {"fields": fields}, "injectors": injectors}


def env_inputs(environment):
    """Values of a declared environment, as the inputs of a credential of its type."""
    values = {k: str(v) for k, v in _split_env(environment).items()}
    values.update({s["name"]: str(s["value"]) for s in environment.get("secrets") or []})
    return values


def ansible_env(projects):
    """ANSIBLE_* variables of every declared environment, for the job settings; a conflict is refused."""
    out = {}
    for project in projects or []:
        for environment in project.get("environments") or []:
            for k, v in (environment.get("env") or {}).items():
                if k.startswith("ANSIBLE_"):
                    if k in out and out[k] != str(v):
                        raise AnsibleFilterError("%s is set to two values by the declared environments" % k)
                    out[k] = str(v)
    return out


class FilterModule(object):
    def filters(self):
        return {
            "ascender_same": same,
            "ascender_changed_fields": changed_fields,
            "ascender_survey_key": survey_key,
            "ascender_ansible_env": ansible_env,
            "ascender_env_type": env_type,
            "ascender_env_inputs": env_inputs,
            "ascender_parse_arguments": parse_arguments,
            "ascender_cron_to_rrule": cron_to_rrule,
            "ascender_survey_spec": survey_spec,
        }
