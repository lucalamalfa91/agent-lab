"""Rotate A–D amounts one position forward, leaving E and the question intact."""

import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CHOICES = re.compile(
    r"A (\$[0-9]+) \| B (\$[0-9]+) \| C (\$[0-9]+) \| D (\$[0-9]+) \| E Not stated"
)


def rotate(prompt):
    head, options, tail = prompt.rsplit("\n", 2)
    match = CHOICES.fullmatch(options)
    if not match or len(set(match.groups())) != 4:
        raise ValueError(f"Expected four distinct amounts and E Not stated in {options!r}")
    a, b, c, d = match.groups()
    return f"{head}\nA {d} | B {a} | C {b} | D {c} | E Not stated\n{tail}"


def generate(cases):
    for case in cases:
        if set(case) != {"id", "prompt"}:
            raise ValueError("Use the unlabelled prompts file with id and prompt only")
        yield {"id": case["id"], "prompt": rotate(case["prompt"])}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, nargs="?", default=ROOT / "prompts.json")
    cli.add_argument("output", type=Path, nargs="?", default=ROOT / "rotated-prompts.json")
    args = cli.parse_args()
    if args.source.resolve() == args.output.resolve():
        cli.error("Choose an output path distinct from the source")
    rows = list(generate(json.loads(args.source.read_text(encoding="utf-8"))))
    args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
