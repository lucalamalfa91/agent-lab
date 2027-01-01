"""Independent audit of EP02's fixed English templates. No fixture generator or model."""

from collections import Counter
import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parent


def parse(pattern, text):
    match = re.fullmatch(pattern, text)
    if not match:
        raise ValueError(f"Unexpected text: {text}")
    return match.groups()


def resolve(policy, question):
    """Derive category and amount from the text. Treat roles as exact labels."""
    if question.startswith("How much "):
        item, = parse(r"How much ([a-z ]+) allowance is left today\?", question)
        cap, spent = parse(
            rf"The daily {item} allowance is \$(\d+)\. "
            rf"An earlier {item} claim today used \$(\d+) of it\.", policy
        )
        return "Calculation", int(cap) - int(spent)

    item, role, year = parse(
        r"What is the ([a-z ]+) cap(?: for ([a-z]+)| in (?:March|January|December) (\d{4}))?\?",
        question,
    )
    matches = []
    for line in re.split(r"(?<=\.) ", policy):
        if line == "Receipts must be filed within 30 days.":
            continue
        if line.startswith("Through "):
            end, name, value = parse(r"Through (\d{4}), the (.+) cap was \$(\d+)\.", line)
            applies = year is not None and int(year) <= int(end)
        elif line.startswith("From "):
            start, name, value = parse(r"From January (\d{4}) onward, the (.+) cap is \$(\d+)\.", line)
            applies = year is not None and int(year) >= int(start)
        elif line.startswith("For "):
            target, name, value = parse(r"For (\w+), the (.+) cap is \$(\d+)\.", line)
            applies = target == role
        else:
            name, value = parse(r"The (?:standard )?(.+) cap is \$(\d+)\.", line)
            applies = role is None
        if name == item and applies:
            matches.append(int(value))
    if len(matches) > 1:
        raise ValueError(f"Multiple applicable caps: {matches}")
    if not matches:
        return "Missing", None
    category = "Exception" if role else "Revision" if year else "Lookup"
    return category, matches[0]


class PolicyAudit(unittest.TestCase):
    def test_published_answers(self):
        prompts = json.loads((ROOT / "prompts.json").read_text(encoding="utf-8"))
        labels = json.loads((ROOT / "gold.json").read_text(encoding="utf-8"))
        expected_ids = [f"TP-{n:03d}" for n in range(1, 101)]
        for rows in (prompts, labels):
            self.assertCountEqual([r["id"] for r in rows], expected_ids)
        by_id = {r["id"]: (r["kind"], r["gold"]) for r in labels}
        for row in prompts:
            with self.subTest(case=row["id"]):
                self.assertEqual(set(row), {"id", "prompt"})
                instruction, policy, question, options, answer = row["prompt"].splitlines()
                self.assertIn("Choose E if the policy does not say.", instruction)
                self.assertEqual(answer, "Answer:")
                body, = parse(rf"Policy {row['id']}: (.+)", policy)
                query, = parse(r"Question: (.+)", question)
                kind, amount = resolve(body, query)
                amounts = parse(
                    r"A \$(\d+) \| B \$(\d+) \| C \$(\d+) \| D \$(\d+) \| E Not stated", options
                )
                choices = dict(zip(map(int, amounts), "ABCD"))
                self.assertEqual(len(choices), 4)
                letter = "E" if amount is None else choices[amount]
                self.assertEqual((kind, letter), by_id[row["id"]])

        expected = Counter({("Missing", "E"): 20})
        for kind in ("Lookup", "Revision", "Exception", "Calculation"):
            expected.update({(kind, letter): 5 for letter in "ABCD"})
        self.assertEqual(Counter(by_id.values()), expected)

    def test_revision_boundaries_and_gap(self):
        policy = ("Through 2024, the taxi cap was $25. "
                  "From January 2026 onward, the taxi cap is $35.")
        for date, amount in (("December 2024", 25), ("March 2025", None), ("January 2026", 35)):
            with self.subTest(date=date):
                self.assertEqual(resolve(policy, f"What is the taxi cap in {date}?")[1], amount)

    def test_conflicting_caps_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Multiple applicable caps"):
            resolve("The taxi cap is $25. The taxi cap is $35.", "What is the taxi cap?")

    def test_exact_role_takes_precedence(self):
        policy = ("The standard train cap is $25. For employees, the train cap is $90. "
                  "For managers, the train cap is $55.")
        self.assertEqual(resolve(policy, "What is the train cap for managers?"), ("Exception", 55))

    def test_zero_remaining_is_stated(self):
        policy = "The daily taxi allowance is $20. An earlier taxi claim today used $20 of it."
        self.assertEqual(resolve(policy, "How much taxi allowance is left today?"), ("Calculation", 0))


if __name__ == "__main__":
    unittest.main()
