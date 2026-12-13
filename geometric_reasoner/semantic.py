"""Typed statements, source-aware proof paths and time windows for one case."""
from datetime import date, datetime
from fractions import Fraction
from math import isfinite

from .graph import Rule, evidence, propagate, verify_closure
from .model import default_model

KINDS = {"assertion", "evidence", "authority", "time", "disposition", "outcome"}


def _ground(claims, template):
    """Unify one or two typed frames. Only declared conclusions are queryable."""
    head, *patterns = template
    if len(patterns) not in (1, 2) or any(
        not isinstance(frame, (tuple, list)) or len(frame) != 4 or frame[0] not in KINDS
        or not all(isinstance(field, str) and field for field in frame)
        for frame in template
    ):
        raise ValueError("expected one or two typed premises")
    variables = {v for frame in patterns for v in frame if v.startswith("$")}
    if head[0] != "evidence" or any(v.startswith("$") and v not in variables for v in head):
        raise ValueError("a template must yield evidence with bound variables")
    lookup = {tuple(frame): key for key, frame in claims.items()}

    def join(body, bindings):
        if len(body) == len(patterns):
            key = lookup.get(tuple(bindings.get(v, v) for v in head))
            if key is not None:
                yield key, body
            return
        pattern = patterns[len(body)]
        for key, frame in claims.items():
            env = bindings.copy()
            for expected, actual in zip(pattern, frame, strict=True):
                if expected.startswith("$"):
                    expected = env.setdefault(expected, actual)
                if expected != actual:
                    break
            else:
                yield from join((*body, key), env)

    yield from join((), {})


def _clock(value):
    if not isinstance(value, str):
        raise ValueError("time requires an ISO date or offset timestamp")
    if "T" not in value:
        return date.fromisoformat(value)
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("timestamp requires a UTC offset")
    return stamp


def _window(spec, values, supported):
    start, end = spec["start"], spec["end"]
    unit = spec["unit"]
    if unit not in ("days", "minutes"):
        raise ValueError("unknown time unit")
    duration = spec.get("duration")
    if duration is not None and (type(duration) is not int or duration < 0):
        raise ValueError("duration must be a nonnegative integer")
    result = {"unit": unit, "elapsed": None, "fits": None, "status": "Unknown"}
    if not all(supported(k) for k in spec.get("requires", [])):
        return result
    if any(len(values[k]) > 1 for k in (start, end)):
        return {**result, "status": "Conflict"}
    if not all(supported(k) and values[k] for k in (start, end)):
        return result
    a, b = (next(iter(values[k])) for k in (start, end))
    expected = date if unit == "days" else datetime
    if type(a) is not expected or type(b) is not expected:
        raise ValueError("use dates for days and timestamps for minutes")
    if b < a:
        return {**result, "status": "Reversed"}
    elapsed = (b - a).days if unit == "days" else (b - a).total_seconds() / 60
    return {**result, "status": "Supported", "elapsed": elapsed,
            "fits": None if duration is None else duration <= elapsed}


def semantic(packet, *, omit_roles=(), omit_sources=(), model=None):
    """Rebuild from retained records. Only evidence conclusions may be inferred."""
    model = model or default_model()
    if isinstance(omit_roles, str) or isinstance(omit_sources, str):
        raise ValueError("use a collection of role or source identifiers")
    omit_roles, omit_sources = set(omit_roles), set(omit_sources)
    if (not isinstance(packet, dict) or not isinstance(packet.get("claims"), dict)
            or not isinstance(packet.get("records"), list)):
        raise ValueError("expected a claims dictionary and a records list")
    for key in ("windows", "follow_up"):
        if not isinstance(packet.get(key, {}), dict):
            raise ValueError(f"expected named {key} entries")
        for spec in packet.get(key, {}).values():
            required = {"start", "end", "unit"} if key == "windows" else {"requires", "outcome"}
            if (not isinstance(spec, dict) or not required <= spec.keys()
                    or not isinstance(spec.get("requires", []), list)
                    or any(k not in packet["claims"] for k in spec.get("requires", []))):
                raise ValueError(f"invalid {key} entry")
    claims = packet["claims"]
    for key, frame in claims.items():
        if (not isinstance(key, str) or not key or key.startswith(("-", "@"))
                or not isinstance(frame, (list, tuple)) or len(frame) != 4
                or not all(isinstance(s, str) and s.strip() for s in frame)
                or frame[0] not in KINDS):
            raise ValueError(f"invalid claim: {key}")
    if len(set(map(tuple, claims.values()))) != len(claims):
        raise ValueError("give each distinct semantic frame one identity")
    values = {k: set() for k in claims}
    rules, origins, rejected = [], [], []
    permissions = packet.get("issuers", {})
    if not isinstance(permissions, dict) or any(
            not isinstance(roles, list) or not all(isinstance(role, str) for role in roles)
            for roles in permissions.values()):
        raise ValueError("issuers must map claim ids to lists of roles")
    if set(permissions) - claims.keys():
        raise ValueError("unknown issuer constraint")

    def add(head, body, origin):
        if head not in claims or any(b not in claims for b in body):
            raise ValueError("unknown rule endpoint")
        if claims[head][0] != "evidence" or not body:
            raise ValueError("rules require premises and may derive evidence only")
        origins.append(origin)
        rules.append(Rule(head, tuple(body), len(origins)))

    for index, record in enumerate(packet["records"]):
        if not isinstance(record, dict):
            raise ValueError("invalid record")
        k, role, source = (record.get(s) for s in ("claim", "role", "source"))
        if k not in claims or not all(isinstance(x, str) and x for x in (source, role)):
            raise ValueError("invalid or unbound observation")
        spans = record.get("spans", [])
        if not isinstance(spans, list) or any(
                not isinstance(span, (list, tuple)) or len(span) not in (3, 4)
                or not isinstance(span[0], str) or not span[0]
                or any(type(i) is not int or i < 0 for i in span[1:])
                or span[-1] <= span[-2] or (len(span) == 4 and span[1] < 1)
                for span in spans):
            raise ValueError("invalid source span")
        if role in omit_roles or source in omit_sources or any(
                span[0] in omit_sources for span in spans):
            continue
        if k in permissions and role not in permissions[k]:
            rejected.append(index)
            continue
        positive = record.get("positive", True)
        if type(positive) is not bool:
            raise ValueError("expected a signed observation")
        if claims[k][0] == "time":
            if not positive:
                raise ValueError("supply observed times only")
            values[k].add(_clock(record.get("value")))
        elif "value" in record:
            value = record["value"]
            if type(value) not in (int, float) or (type(value) is float and not isfinite(value)) or not positive:
                raise ValueError("expected a finite measurement")
            values[k].add(Fraction(str(value)))
        origins.append({"record": index, "role": role, "source": source,
                        **{field: record[field] for field in ("spans", "value", "interpretation")
                           if field in record}})
        rules.append(Rule(k if positive else "-" + k, (), len(origins)))

    for index, rule in enumerate(packet.get("rules", [])):
        if not isinstance(rule, (tuple, list)) or len(rule) not in (2, 3):
            raise ValueError("expected a rule head and one or two premises")
        add(rule[0], rule[1:], {"rule": index})

    for index, template in enumerate(packet.get("templates", [])):
        for head, body in _ground(claims, template):
            add(head, body, {"template": index, "inputs": list(body)})

    # Conservative upper-bound test in a single unit specified by the adapter.
    for index, (head, estimate, error, limit) in enumerate(packet.get("bounds", [])):
        ids = (estimate, error, limit)
        if any(k not in claims or claims[k][0] != "evidence" for k in (*ids, head)):
            raise ValueError("bounds require evidence")
        if all(len(values[k]) == 1 for k in ids):
            x, delta, cutoff = (next(iter(values[k])) for k in ids)
            if delta < 0:
                raise ValueError("uncertainty must be nonnegative")
            if x + delta < cutoff:
                # Split a three-way join so all measurement sources stay in the proof.
                temp = f"@upper{index}"
                origins.append({"bound": index, "operation": "add uncertainty"})
                rules.append(Rule(temp, (estimate, error), len(origins)))
                origins.append({"bound": index, "operation": "strictly below"})
                rules.append(Rule(head, (temp, limit), len(origins)))

    def close(active):
        trace = propagate(active, model)
        verify_closure(active, trace)
        return trace

    full = close(rules)
    disputed = {k for k in claims if (k in full and "-" + k in full) or len(values[k]) > 1}
    clean = close([r for r in rules if r.head.lstrip("-") not in disputed])
    findings = {}
    for k in claims:
        goals = [s for s in (k, "-" + k) if s in full]
        answer = ("Conflict" if k in disputed else "Unknown" if not goals
                  else "True" if k in full else "False")
        status = (answer if answer in ("Conflict", "Unknown")
                  else "Supported" if goals[0] in clean else "Conditional")
        trace = clean if status == "Supported" else full
        steps = evidence(trace, goals)
        proof = [{"claim": s["claim"], **origins[s["premise"] - 1]} for s in steps]
        concerns = {step["claim"].lstrip("-") for step in steps} & disputed
        if concerns:
            # Keep both sides, including incompatible numeric or temporal observations.
            used = {step["premise"] for step in steps}
            proof.extend({"claim": rule.head, **origins[rule.line - 1]} for rule in rules
                         if not rule.body and rule.head.lstrip("-") in concerns and rule.line not in used)
        findings[k] = {"frame": list(claims[k]), "answer": answer, "status": status, "proof": proof,
                       "disputes": sorted(concerns)}

    def supported(k):
        if k not in claims:
            raise ValueError("unbound prerequisite")
        return k in clean

    windows = {}
    for label, spec in packet.get("windows", {}).items():
        if any(k not in claims or claims[k][0] != "time" for k in (spec["start"], spec["end"])):
            raise ValueError("window endpoints must be time claims")
        windows[label] = _window(spec, values, supported)
    follow_up = {}
    for name, spec in packet.get("follow_up", {}).items():
        outcome = spec["outcome"]
        if outcome not in claims or claims[outcome][0] != "outcome" or not spec.get("requires"):
            raise ValueError("follow-up requires a trigger and an outcome")
        active = all(supported(k) for k in spec["requires"])
        status = "Unknown"
        if active:
            status = "Answered" if findings[outcome]["status"] == "Supported" else "Open"
        follow_up[name] = {"status": status, "outcome": outcome,
                           "answer": findings[outcome]["answer"]}
    return {"findings": findings, "windows": windows, "follow_up": follow_up, "rejected": rejected,
            "model_sha256": model.digest}
