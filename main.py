"""Command-line entry point for sample or custom proposal reviews."""

import argparse
import json
from pathlib import Path
from core.schemas import ProposalInput
from infra.graph import run_council


def main() -> None:
    parser = argparse.ArgumentParser(description="Review a funding proposal with Capital Lens.")
    parser.add_argument("--case", type=int, default=0, help="Sample case index (0, 1, or 2).")
    parser.add_argument("--input", type=Path, help="Optional JSON file containing a proposal.")
    parser.add_argument("--output", type=Path, help="Optional path to write the decision memo JSON.")
    args = parser.parse_args()
    if args.input:
        raw = json.loads(args.input.read_text(encoding="utf-8"))
    else:
        samples = json.loads((Path(__file__).parent / "data" / "sample_cases.json").read_text(encoding="utf-8"))
        if not 0 <= args.case < len(samples):
            parser.error(f"--case must be between 0 and {len(samples) - 1}")
        raw = samples[args.case]
    memo, _ = run_council(ProposalInput.model_validate(raw))
    rendered = memo.model_dump_json(indent=2)
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
