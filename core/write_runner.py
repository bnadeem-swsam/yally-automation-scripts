"""Runs a data-driven write (CRUD) scenario against the real API.

A scenario:
  prereqs:  GET a list endpoint and pick an id into a variable (e.g. spaceId)
  create:   POST the resource with a real body -> capture the new id
  update:   (optional) PUT/PATCH the resource
  delete:   DELETE the resource (always runs as cleanup)

Variables: ${name} in any body/path/params is substituted from the resolved
vars. If a value is EXACTLY "${name}" the original type is preserved (so a
numeric id stays an int). {id} in update/delete paths = the created id.

WRITE operations — callers must gate these behind YALLE_ALLOW_WRITES.
"""
import re

from utils.logger import get_logger

log = get_logger(__name__)
_VAR = re.compile(r"\$\{([^}]+)\}")


def _pick(obj, path: str):
    """Read a value by dotted path with numeric indices, e.g. items.0.id."""
    cur = obj
    for part in path.split("."):
        if part.isdigit():
            if not isinstance(cur, list) or int(part) >= len(cur):
                return None
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def _subst(value, vars: dict):
    if isinstance(value, str):
        m = _VAR.fullmatch(value)
        if m:                                   # whole string is one var -> keep type
            return vars.get(m.group(1))
        return _VAR.sub(lambda mm: str(vars.get(mm.group(1), "")), value)
    if isinstance(value, dict):
        return {k: _subst(v, vars) for k, v in value.items()}
    if isinstance(value, list):
        return [_subst(v, vars) for v in value]
    return value


def _extract_id(body, id_field: str | None):
    if id_field:
        return _pick(body, id_field)
    if isinstance(body, dict):
        for key in ("id", "Id"):
            if key in body:
                return body[key]
        for wrap in ("data", "result"):
            if isinstance(body.get(wrap), dict) and "id" in body[wrap]:
                return body[wrap]["id"]
    return None


def _call(client, step: dict, vars: dict):
    path = _subst(step["path"].replace("{id}", "${id}"), vars)
    body = _subst(step.get("body"), vars) if "body" in step else None
    params = _subst(step.get("params"), vars) if "params" in step else None
    return client.request(step["method"], path, json=body, params=params)


def run_write_scenario(sc: dict, client, base_vars: dict | None = None) -> None:
    sid = f"{sc['feature']}:{sc['name']}"
    vars = dict(base_vars or {})

    # 1. prerequisites — discover real parent ids
    for p in sc.get("prereqs", []):
        r = client.get(p["get"], params=p.get("params"))
        assert r.status_code == 200, f"[{sid}] prereq {p['get']} -> {r.status_code}"
        vars[p["as"]] = _pick(r.json(), p["pick"])
        assert vars[p["as"]] is not None, f"[{sid}] prereq '{p['as']}' not found via {p['pick']}"

    # 2. create
    r = _call(client, sc["create"], vars)
    assert r.status_code in (200, 201), f"[{sid}] create -> {r.status_code}: {r.text[:200]}"
    new_id = _extract_id(r.json() if r.content else {}, sc.get("id_field"))
    assert new_id is not None, f"[{sid}] no id in create response: {r.text[:200]}"
    vars["id"] = new_id
    log.info("[%s] created id=%s", sid, new_id)

    try:
        # 3. optional update
        if "update" in sc:
            ur = _call(client, sc["update"], vars)
            assert ur.status_code in (200, 204), f"[{sid}] update -> {ur.status_code}: {ur.text[:200]}"
    finally:
        # 4. delete (cleanup) — always
        dr = _call(client, sc["delete"], vars)
        assert dr.status_code in (200, 204), f"[{sid}] delete -> {dr.status_code}: {dr.text[:200]}"
        log.info("[%s] deleted id=%s", sid, new_id)
