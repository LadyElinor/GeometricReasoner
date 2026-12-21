"""Read-only decision evidence review. See DECISION_REVIEW.md for scope and limits."""
import argparse
import json
from pathlib import Path
import unittest

ACT, OPEN = [["reviewer","advised","chair"],["warning","caused","delay"]]


def example():
    return dict(claims={"observed": ACT, "inference": OPEN},
                reports=[dict(claim="observed", origin="witness-1", position="supports",
                              locator=where) for where in ("statement p1", "hearing p7 quoting statement")],
                receipt=None, decision=[4, 4])


def interval(value):
    if value is None:
        return None
    if (not isinstance(value, list) or len(value) != 2
            or any(type(x) is not int for x in value) or value[0] > value[1]):
        raise ValueError("Expected [earliest, latest] or null")
    return value


def order(receipt, decision):
    r, d = interval(receipt), interval(decision)
    if r is None or d is None:
        return "unknown"
    if r[1] < d[0]:
        return "prior opportunity only"
    if r[0] > d[1]:
        return "too late via this delivery"
    return "order unresolved"


def label(yes, no):
    if yes and no:
        return "conflict"
    if yes:
        return "support reported"
    return "opposition reported" if no else "unresolved"


def review(packet):
    if not isinstance(packet, dict) or not isinstance(packet.get("reports"), list):
        raise ValueError("Expected a case object with a report list")
    dated = "ancestry" in packet
    if dated:
        from .decision_ancestry import attach, prepare
        through, indices, admitted, excluded = prepare(packet)
    claims = packet["claims"]
    if not isinstance(claims, dict) or not claims:
        raise ValueError("Expected a nonempty claim map")
    groups = {}
    for key, triple in claims.items():
        if (not key.strip() or not isinstance(triple, list) or len(triple) != 3
                or any(not isinstance(x, str) or not x.strip() for x in triple)):
            raise ValueError("Each claim needs an ID and actor, action, object")
        groups[key] = {"supports": {}, "opposes": {}}
    for row in packet["reports"]:
        if not isinstance(row, dict):
            raise ValueError("Expected a report object")
        origin, locator = row["origin"], row["locator"]
        if not all(isinstance(x, str) and x.strip() for x in (origin, locator)):
            raise ValueError("Missing source origin or locator")
        groups[row["claim"]][row["position"]]  # Validate excluded rows too.
    for row in admitted if dated else packet["reports"]:
        bucket = groups[row["claim"]][row["position"]]
        bucket.setdefault(row["origin"].strip(), []).append(row["locator"])
    findings = {}
    for key, records in groups.items():
        yes, no = set(records["supports"]), set(records["opposes"])
        findings[key] = dict(proposition=claims[key], reports=records,
                             origins=len(yes | no), status=label(yes, no),
                             without={x: label(yes - {x}, no - {x})
                                      for x in sorted(yes | no)})
    result = dict(timing=order(packet["receipt"], packet["decision"]), findings=findings)
    if dated:
        result["ancestry_review"] = attach(findings, through, indices, admitted, excluded, label)
    return result


class EvidenceTests(unittest.TestCase):
    def test_repetition(self):
        result = review(example())["findings"]["observed"]
        self.assertEqual(result["origins"], 1)
        self.assertEqual(result["without"], {"witness-1": "unresolved"})

    def test_no_promotion(self):
        self.assertEqual(review(example())["findings"]["inference"]["status"], "unresolved")

    def test_conflict(self):
        p = example()
        p["reports"].append(dict(claim="observed", origin="dissent", position="opposes",
                                 locator="minority account p2"))
        result = review(p)["findings"]["observed"]
        self.assertEqual(result["status"], "conflict")
        self.assertEqual(result["without"]["witness-1"], "opposition reported")

    def test_timing(self):
        self.assertEqual(order(None, [2, 3]), "unknown")
        self.assertEqual(order([1, 2], [2, 3]), "order unresolved")
        self.assertEqual(order([1, 1], [2, 3]), "prior opportunity only")
        self.assertEqual(order([4, 5], [2, 3]), "too late via this delivery")

    def test_bad_evidence(self):
        with self.assertRaises(ValueError):
            order([5, 4], None)
        for field, value in (("origin", ""), ("locator", " "), ("claim", "other"),
                             ("position", "assume")):
            p = example()
            p["reports"][0][field] = value
            with self.assertRaises((ValueError, KeyError)):
                review(p)


def unique_fields(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Duplicate field: {key}")
        data[key] = value
    return data


def read_review(path):
    """Report what the supplied sources say. Never authorize a domain action."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique_fields)
        return review(data)
    except (TypeError, KeyError) as exc:
        raise ValueError(f"Invalid evidence packet: {exc}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--example", action="store_true")
    parser.add_argument("path", nargs="?")
    args = parser.parse_args()
    if args.test:
        unittest.main(module=__name__, argv=["decision_review"])
    elif args.example:
        print(json.dumps(example(), indent=2))
    elif args.path:
        try:
            print(json.dumps(read_review(args.path),
                             indent=2, sort_keys=True))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            parser.error(str(exc))
    else:
        parser.error("Supply --test, --example or a JSON file")


if __name__ == "__main__":
    main()
