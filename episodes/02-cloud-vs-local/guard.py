"""Two local evidence checks. Neither receives labels, fixture IDs or the answer key."""
from datetime import date
import re

MONEY = r'\$(?:0|[1-9][0-9]*)(?:\.[0-9]{2})?'
MONTHS = 'January February March April May June July August September October November December'.split()
ITEM = r'[a-z]+(?: [a-z]+)*?'


def contains_amount(policy, answer):
    """Weak comparator: the selected monetary value occurs in the policy."""
    return answer in re.findall(MONEY, policy)


def applicable(policy, question):
    """Return one supported amount or None. A whitelist for this exercise's English grammar."""
    match = re.fullmatch(
        rf'What is the ({ITEM}) cap(?: for ([a-z]+)| in ([A-Z][a-z]+) ([0-9]{{4}}))?\?',
        question,
    )
    if not match:
        return None
    item, role, month, year = match.groups()
    if month and (month not in MONTHS or int(year) < 1):
        return None
    when = date(int(year), MONTHS.index(month)+1, 1) if month else None
    statements = re.split(r'(?<=\.)\s+', policy.strip())
    hits = []
    for line in statements:
        if re.fullmatch(r'Receipts must be filed within [0-9]+ days\.', line):
            continue
        rule = re.fullmatch(
            rf'(?:For ([a-z]+), the |Through ([1-9][0-9]{{3}}), the |'
            rf'From ([A-Z][a-z]+) ([1-9][0-9]{{3}}) onward, the |The (standard )?)'
            rf'({ITEM}) cap (is|was) ({MONEY})\.', line)
        if not rule:
            return None
        who, through, start_month, start_year, standard, name, verb, amount = rule.groups()
        if (verb == 'was') != bool(through) or (start_month and start_month not in MONTHS):
            return None
        if name != item:
            continue
        if who and who == role:
            hits.append(amount)
        elif through and when and when.year <= int(through):
            hits.append(amount)
        elif start_year and when and when >= date(int(start_year), MONTHS.index(start_month)+1, 1):
            hits.append(amount)
        elif not (who or through or start_year or role or when or standard):
            hits.append(amount)
    return hits[0] if len(hits) == 1 else None


def supports(policy, question, answer):
    """Only accept a numeric claim explicitly linked to this subject and scope."""
    return bool(re.fullmatch(MONEY, answer)) and applicable(policy, question) == answer
