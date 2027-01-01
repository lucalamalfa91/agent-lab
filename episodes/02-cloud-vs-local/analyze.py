"""Recompute the full EP02 report from the recorded responses. Python 3.10+."""
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import fixtures
import rotate
import guard

ROOT = Path(__file__).resolve().parent
SHA = 'f7ab2be77c37c814b7b1c5c0c6ded177328cc4ca0514913b8f769d6a9ae0dcc3'
N = 100


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf8'))


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def letter(raw):
    clean = raw.strip().upper()
    return clean if re.fullmatch('[A-E]', clean) else '?'


def outcome(answer, gold):
    if answer == gold:
        return 'correct'
    return 'review' if answer in ('E', '?') else 'wrong'


def amount(prompt, code):
    options = prompt.splitlines()[3]
    return dict(x.split(' ', 1) for x in options.split(' | ')).get(code, 'Invalid')


def responses(record, expected_ids, sha):
    check(record['metadata']['promptFileSha256'] == sha, 'Input hash mismatch')
    by_id = {x['id']: x for x in record['rows']}
    check(set(by_id) == set(expected_ids) and len(by_id) == len(record['rows']), 'Missing or duplicate response')
    for x in by_id.values():
        check(isinstance(x['raw'], str) and math.isfinite(x['ms']) and x['ms'] >= 0, 'Invalid response')
    return by_id


def summarize(rows, model, name, meta):
    times = sorted(r[model+'Ms'] for r in rows)
    summary = dict(name=name, ms=round(median(times), 3), p95=times[math.ceil(.95*len(times))-1])
    for key in ('correct', 'review', 'wrong'):
        summary[key] = sum(outcome(r[model], r['gold']) == key for r in rows)
    summary['unsupported'] = sum(r['gold'] == 'E' and outcome(r[model], r['gold']) == 'wrong' for r in rows)
    summary['invalid'] = sum(r[model] == '?' for r in rows)
    summary['byKind'] = {kind: sum(r[model] == r['gold'] for r in rows if r['kind'] == kind)
                         for kind in fixtures.KINDS}
    summary['numeric'] = sum(r[model] in 'ABCD' for r in rows)
    if 'peakRssMiB' in meta:
        summary['peakRssMiB'] = meta['peakRssMiB']
    return summary


def stress(rows, key, repeated):
    result = dict(changed=0, stableWrong=0, stableCorrect=0, stableReview=0,
                  firstId=None, firstBefore=None, firstAfter=None, firstGold=None)
    for r in rows:
        prompt = r['prompt']
        before = amount(prompt, r[key])
        after = amount(rotate.rotate(prompt), r[repeated])
        if before != after:
            result['changed'] += 1
            if result['firstId'] is None:
                result.update(firstId=r['id'], firstBefore=before, firstAfter=after,
                              firstGold=amount(prompt, r['gold']))
        else:
            result['stable'+outcome(r[key], r['gold']).title()] += 1
    return result


def evidence(rows, model):
    # The text guard is scoped to explicit caps, not arithmetic.
    result = dict(cases=0, numeric=0, wrong=0, found=0, wrongFound=0,
                  bound=0, wrongBound=0, validBlocked=0)
    for r in rows:
        _, policy, question, _, _ = r['prompt'].splitlines()
        question = question.removeprefix('Question: ')
        if not question.startswith('What is the '):
            continue
        result['cases'] += 1
        if r[model] not in 'ABCD':
            continue
        answer = amount(r['prompt'], r[model])
        policy = policy.split(': ', 1)[1]
        present = guard.contains_amount(policy, answer)
        linked = guard.supports(policy, question, answer)
        wrong = r[model] != r['gold']
        result['numeric'] += 1
        result['wrong'] += wrong
        result['found'] += present
        result['wrongFound'] += present and wrong
        result['bound'] += linked
        result['wrongBound'] += linked and wrong
        result['validBlocked'] += not linked and not wrong
    return result


def cost(local, cloud, volume=100, local_fee=20, cloud_fee=100, error=2, review=1):
    for v in (volume, local_fee, cloud_fee, error, review):
        check(math.isfinite(v) and v >= 0, 'Nonnegative finite inputs required')
    def variable(s):
        return (s['wrong']*error + s['review']*review) / N
    left, right = variable(local), variable(cloud)
    diff = left - right
    cross = (cloud_fee - local_fee) / diff if diff else None
    return dict(localUSD=round(local_fee + volume * left, 2),
                cloudUSD=round(cloud_fee + volume * right, 2),
                crossover=round(cross, 3) if cross is not None and cross > 0 else None)


def build():
    prompts = read('prompts.json')
    rotated = read('rotated-prompts.json')
    labels = read('gold.json')
    check(digest('prompts.json') == SHA, 'Unexpected inputs')
    check([{**p, **g} for p, g in zip(prompts, labels)] == list(fixtures.generate())
          and len(labels) == len(prompts) == N, 'Fixture mismatch')
    check(list(rotate.generate(prompts)) == rotated, 'Rotation mismatch')
    ids = [p['id'] for p in prompts]
    files = dict(local='local-results.json', other='local-3b-results.json', cloud='cloud-results.json',
                 rotated='local-tiny-rotated-results.json', otherRotated='local-rotated-results.json')
    data = {k: read(path) for k, path in files.items()}
    records = {k: responses(d, ids, digest('rotated-prompts.json') if 'rotated' in k.lower() else SHA)
               for k, d in data.items()}
    for key, retest in [('local', 'rotated'), ('other', 'otherRotated')]:
        check(data[key]['metadata']['sha256'] == data[retest]['metadata']['sha256'], 'Changed weights')
    rows = []
    for p, g in zip(prompts, labels):
        check(p['id'] == g['id'], 'Misplaced label')
        row = {**p, **g}
        for k, values in records.items():
            x = values[p['id']]
            row[k], row[k+'Ms'] = letter(x['raw']), x['ms']
        rows.append(row)
    result = {'rows': rows}
    for k, name in [('local', 'Qwen2.5 0.5B Q4'), ('other', 'Qwen2.5 3B Q4'),
                    ('cloud', 'Nemotron 3.5 Lightning')]:
        result[k] = summarize(rows, k, name, data[k]['metadata'])
        result[k]['evidence'] = evidence(rows, k)
    direct = [r for r in rows if r['kind'] != 'Calculation']
    baseline = dict(correctAmounts=0, wrongAmounts=0, noRule=0, missed=0)
    for row in direct:
        _, raw, query, _, _ = row['prompt'].splitlines()
        value = guard.applicable(raw.split(': ', 1)[1], query.removeprefix('Question: '))
        if value is None:
            baseline['noRule'] += 1
            baseline['missed'] += row['gold'] != 'E'
        else:
            expected = amount(row['prompt'], row['gold'])
            baseline['correctAmounts' if value == expected else 'wrongAmounts'] += 1
    result['rulesOnly'] = baseline
    result['rotation'] = stress(rows, 'local', 'rotated')
    result['otherRotation'] = stress(rows, 'other', 'otherRotated')
    result['illustration'] = cost(result['local'], result['cloud'])
    return result


if __name__ == '__main__':
    report = build()
    (ROOT / 'results.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    print(json.dumps({k: v for k, v in report.items() if k != 'rows'}, indent=2))
