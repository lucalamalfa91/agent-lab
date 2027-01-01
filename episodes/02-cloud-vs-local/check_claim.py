"""Inspect one public case and try your own policy sentence, offline."""
import argparse
from analyze import read, amount
from rotate import rotate
from guard import contains_amount, supports, applicable


def inspect_case(id_, alternative=None):
    r = next(r for r in read('results.json')['rows'] if r['id'] == id_)
    prompt = r['prompt']
    _, policy, question, _, _ = prompt.splitlines()
    policy = policy.split(': ', 1)[1]
    question = question.removeprefix('Question: ')
    print(prompt)
    answer = amount(prompt, r['local'])
    print('Key:',amount(prompt, r['gold']))
    print('Local 0.5B:',answer)
    print('Local 0.5B after rotation:',amount(rotate(prompt), r['rotated']))
    print('Local 3B:',amount(prompt, r['other']))
    print('Cloud:',amount(prompt, r['cloud']))
    if alternative is not None:
        policy = alternative
        print('Testing the SAME recorded local claim against this replacement text:',policy)
    if question.startswith('What is the '):
        print('Amount present:',contains_amount(policy, answer))
        print('Matching scope:',supports(policy, question, answer))
        print('Rules alone:',applicable(policy, question) or 'Review')
    else:
        print('Arithmetic lies outside the direct-cap guard.')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('case',type=int,choices=range(1,101),metavar='1–100',nargs='?',default=5)
    cli.add_argument('--policy',help='Replace the text for the guard only. Does not re-run inference.')
    args = cli.parse_args()
    inspect_case(f'TP-{args.case:03d}',args.policy)
