"""Build the offline explorer from the paired benchmark. Python 3.9+, no packages."""
from argparse import ArgumentParser
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKER = '<script id="data" type="application/json">DATA</script>'


def validate(report):
    rows = report['rows']
    if len(rows) != 100 or len({item['id'] for item in rows}) != 100:
        raise ValueError('Expected 100 unique case IDs')
    if {item['kind'] for item in rows} != {'Lookup', 'Revision', 'Exception', 'Calculation', 'Missing'}:
        raise ValueError('Unexpected question types')
    for item in rows:
        if item['gold'] not in set('ABCDE') or (item['kind'] == 'Missing') != (item['gold'] == 'E'):
            raise ValueError('Gold label mismatch for ' + item['id'])
        if len(item['prompt'].splitlines()) != 5:
            raise ValueError('Unsupported policy format for ' + item['id'])
    if sum(r['gold'] == 'E' for r in rows) != 20:
        raise ValueError('Expected 20 policies with missing information')
    for side in ('local', 'cloud'):
        if any(r[side] not in set('ABCDE?') for r in rows):
            raise ValueError('Unexpected output letter for ' + side)
        correct = sum(r[side] == r['gold'] for r in rows)
        wrong = sum(r[side] in 'ABCD' and r[side] != r['gold'] for r in rows)
        unsupported = sum(r[side] in 'ABCD' and r['gold'] == 'E' for r in rows)
        expected = dict(correct=correct, wrong=wrong, review=len(rows) - correct - wrong,
                        unsupported=unsupported)
        for name, value in expected.items():
            if report[side][name] != value:
                raise ValueError(f'Inconsistent summary for {side}.{name}, expected {value}')
    rotation = dict(changed=0, stableCorrect=0, stableWrong=0, stableReview=0, firstId=None)
    previous = dict(zip('ABCDE?', 'DABCE?'))
    for r in rows:
        if r['rotated'] not in previous:
            raise ValueError('Unexpected retest answer for ' + r['id'])
        if r['local'] != previous[r['rotated']]:
            rotation['changed'] += 1
            rotation['firstId'] = rotation['firstId'] or r['id']
        elif r['local'] == r['gold']:
            rotation['stableCorrect'] += 1
        elif r['local'] in 'ABCD':
            rotation['stableWrong'] += 1
        else:
            rotation['stableReview'] += 1
    if any(report['rotation'][k] != v for k, v in rotation.items()):
        raise ValueError('Retest summary is inconsistent with rotated answers')
    evidence = report['local']['evidence']
    direct = [r for r in rows if r['kind'] != 'Calculation']
    if evidence['cases'] != len(direct) or evidence['numeric'] != sum(r['local'] in 'ABCD' for r in direct):
        raise ValueError('Check scope differs from direct cap questions')
    for key in ('found', 'bound'):
        if not 0 <= evidence['wrong' + key.capitalize()] <= evidence[key] <= evidence['numeric']:
            raise ValueError('Invalid evidence count for ' + key)


def build(source, template, output):
    report = json.loads(source.read_text(encoding='utf-8'))
    validate(report)
    text = template.read_text(encoding='utf-8')
    if text.count(MARKER) != 1:
        raise ValueError('Use lab.template as the source')
    # Prevent any embedded HTML in a question from closing the script tag.
    raw = json.dumps(report, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
    embedded = MARKER.replace('>DATA<', '>' + raw.replace('<', r'\u003c') + '<')
    output.write_text(text.replace(MARKER, embedded), encoding='utf-8')
    print(f'Built {output} with {len(report["rows"])} paired cases.')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=HERE / 'results.json')
    parser.add_argument('--template', type=Path, default=HERE / 'lab.template')
    parser.add_argument('--output', type=Path, default=HERE / 'lab.html')
    args = parser.parse_args()
    build(args.source, args.template, args.output)
