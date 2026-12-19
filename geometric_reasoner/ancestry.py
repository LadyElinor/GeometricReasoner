"""Review-only dated ancestry ledger: shared roots are not independent votes.

Inputs declare provenance and completeness; no identities are merged, no
evidence is authenticated, and no proof/authority or ranking is changed.
"""
from dataclasses import dataclass
from datetime import date
import argparse
import json


@dataclass(frozen=True)
class Record:
    identifier: str
    admitted: date
    parents: tuple[str, ...]
    root: str | None
    complete: bool
    basis: str


def record(raw):
    if set(raw) != {"id","admitted","parents","root","complete","basis"}:
        raise ValueError("unexpected ancestry record fields")
    def name(v):
        return type(v) is str and bool(v.strip()) and v == v.strip()
    if not (name(raw["id"]) and name(raw["basis"]) and type(raw["parents"]) is list
            and all(name(x) for x in raw["parents"]) and len(set(raw["parents"]))==len(raw["parents"])
            and (raw["root"] is None or name(raw["root"])) and type(raw["complete"]) is bool):
        raise ValueError("malformed ancestry record")
    if raw["root"] is not None and raw["parents"]:
        raise ValueError("root cannot also claim parents")
    return Record(raw["id"],date.fromisoformat(raw["admitted"]),tuple(raw["parents"]),
                  raw["root"],raw["complete"],raw["basis"])


def trace(records, subject, through):
    index={}
    for item in records:
        if item.identifier in index:
            raise ValueError("duplicate ancestry record")
        index[item.identifier]=item
    roots, unresolved, visited, active, bases=set(),set(),set(),set(),set()
    def walk(identifier):
        if identifier in active:
            unresolved.add("cycle:"+identifier)
            return
        if identifier in visited:
            return
        visited.add(identifier)
        r=index.get(identifier)
        if r is None or r.admitted>through:
            unresolved.add("unavailable:"+identifier)
            return
        active.add(identifier)
        bases.add((identifier,r.basis))
        if not r.complete:
            unresolved.add("incomplete:"+identifier)
        if r.root is not None:
            roots.add(r.root)
        elif not r.parents:
            unresolved.add("root-unknown:"+identifier)
        for parent in r.parents:
            walk(parent)
        active.remove(identifier)
    walk(subject)
    return {"roots":sorted(roots),"unresolved":sorted(unresolved),
            "bases":[list(x) for x in sorted(bases)]}


def compare(records, left, right, through):
    a,b=trace(records,left,through),trace(records,right,through)
    shared=sorted(set(a["roots"]) & set(b["roots"]))
    if shared:
        verdict="shared-declared-root"
    elif a["unresolved"] or b["unresolved"]:
        verdict="unresolved"
    else:
        verdict="disjoint-declared-roots"
    return {"verdict":verdict,"shared":shared,"left":a,"right":b,
            "independence_established":False,"review_only":True}


def audit(packet):
    through=date.fromisoformat(packet["through"])
    left,right=packet["pair"]
    return {axis:compare([record(x) for x in packet[axis]],left,right,through)
            for axis in ("evidence","control")}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("packet")
    args=parser.parse_args()
    with open(args.packet,encoding="utf8") as f:
        print(json.dumps(audit(json.load(f)),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
