"""Open-world applicability of a single path. No conclusion about execution."""
from datetime import date, time


def meets_cutoff(day, clock, cutoff):
    """Compare in one local calendar. A day can straddle a strict cutoff."""
    if not day:
        return None
    actual = date.fromisoformat(day)
    limit = date.fromisoformat(cutoff["date"])
    if actual != limit:
        return actual < limit
    if cutoff["clock"] is None:
        return cutoff["inclusive"]
    if not clock:
        return None
    a, b = time.fromisoformat(clock), time.fromisoformat(cutoff["clock"])
    return a <= b if cutoff["inclusive"] else a < b


def applicability(guards, fits, *, scoped=True, positive=True):
    """Guards are conjunctions. Missing exception evidence cannot clear a guard."""
    states = []
    for g in guards:
        op, truth = g["operator"], g["truth"]
        if op not in ("requires", "unless", "until", "pending", "while"):
            raise ValueError("unknown operator")
        if truth not in ("Unknown", "Conflict", "True", "False"):
            raise ValueError("unknown truth value")
        if truth in ("Conflict", "Unknown"):
            states.append(truth)
        elif op in ("requires", "while"):
            states.append("Clear" if truth == "True" else "Blocked")
        elif truth == "True":
            states.append("Expired" if op in ("until", "pending") else "Suspended")
        else:
            states.append("Clear")
    status = next((s for s in ("Conflict", "Expired", "Suspended", "Blocked", "Unknown")
                   if s in states), "Active")
    if status == "Active" and not scoped:
        status = "Unknown"
    # An exception defeats this path only. It does not imply a global prohibition.
    usable = None
    if scoped and positive:
        if status == "Active":
            usable = fits
        elif status in ("Expired", "Suspended", "Blocked"):
            usable = False
    return {"status": status, "guards": states, "fits": fits, "usable": usable}


def remaining_days(start, end, duration, prerequisites):
    """Whole-day model. Each group lists alternative dates for one required act."""
    if type(duration) is not int or duration < 0 or any(not group for group in prerequisites):
        raise ValueError("expected a nonnegative duration and nonempty witness groups")
    ready = date.fromisoformat(start)
    for group in prerequisites:
        ready = max(ready, min(date.fromisoformat(d) for d in group))
    days = (date.fromisoformat(end) - ready).days
    return {"ready": ready.isoformat(), "days": days, "fits": days >= duration}
