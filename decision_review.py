"""Compatibility entry point for the packaged evidence review."""
from geometric_reasoner.decision_review import EvidenceTests, example, interval, label, main, order, read_review, review

__all__ = ["EvidenceTests", "example", "interval", "label", "main", "order", "read_review", "review"]

if __name__ == "__main__":
    main()
