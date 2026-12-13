"""Export either case in the public semantic packet format without OCR."""
import argparse
import json

from .replay import packets

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["challenger", "papers"])
    args = parser.parse_args()
    challenger, papers = packets()
    print(json.dumps(challenger if args.case == "challenger" else papers, indent=2))
