"""Repeatability under identical input vs. stability under equivalent choice orders."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from analyze import responses, digest, read, amount, letter
from rotate import generate

def compare(path, reference, prompts):
    data = json.loads(Path(path).read_text(encoding='utf8'))
    ids = [p['id'] for p in prompts]
    sha = digest('prompts.json')
    original = responses(read(reference), ids, sha)
    actual = responses(data, ids, sha)
    return [i for i in ids if original[i]['raw'] != actual[i]['raw']]


def stability():
    prompts = read('prompts.json')
    labels = {r['id']: r['gold'] for r in read('gold.json')}
    sequences = {p['id']: [] for p in prompts}
    keys = {p['id']: amount(p['prompt'],labels[p['id']]) for p in prompts}
    report = {}
    for name, ref, repeated in [('0.5B','local-results.json','local-repeat.json'),
                                ('3B','local-3b-results.json','local-3b-repeat.json')]:
        report[name + ' repeat differences'] = compare(Path(__file__).parent/repeated, ref, prompts)
    files = ['local-results.json','local-tiny-rotated-results.json','local-spin2.json','local-spin3.json']
    correct = []
    for path in files:
        data = read(path)
        if data['metadata']['sha256'] != read('local-results.json')['metadata']['sha256']:
            raise ValueError('Changed model')
        h = hashlib.sha256((json.dumps(prompts, indent=2)+'\n').encode('utf8')).hexdigest()
        trace = responses(data, sequences, h)
        for p in prompts:
            key = p['id']
            sequences[key].append(amount(p['prompt'], letter(trace[key]['raw'])))
        correct.append(sum(keys[i] == seq[-1] for i,seq in sequences.items()))
        prompts = list(generate(prompts))
    if prompts != read('prompts.json'):
        raise ValueError('Four rotations did not restore the input')
    report['0.5B correct by order'] = correct
    report['0.5B changed across four orders'] = sum(len(set(x))>1 for x in sequences.values())
    report['0.5B correct in every order'] = sum(set(x)=={keys[i]} for i,x in sequences.items())
    report['0.5B same wrong outcome in every order'] = sum(
        len(set(x))==1 and x[0]!=keys[i] for i,x in sequences.items())
    report['0.5B number of orders correct per question'] = dict(sorted(Counter(
        seq.count(keys[k]) for k,seq in sequences.items()).items()))
    return report


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', nargs=2, metavar=('RERUN','REFERENCE'),
                        help='Compare exact text by case ID on the original 100 prompts')
    args = parser.parse_args()
    if args.compare:
        print('Different response IDs:', compare(*args.compare,read('prompts.json')))
    else:
        print(json.dumps(stability(),indent=2))
