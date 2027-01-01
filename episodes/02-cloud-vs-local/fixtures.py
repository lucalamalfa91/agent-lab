"""Create 100 synthetic policy cards with deterministic gold labels. Standard library only."""
from pathlib import Path
import random
import json

ROOT = Path(__file__).resolve().parent
KINDS = ['Lookup', 'Revision', 'Exception', 'Calculation', 'Missing']
ITEMS = ['breakfast', 'lunch', 'dinner', 'taxi', 'train', 'airport transfer', 'parking', 'ferry']
ROLES = ['contractors', 'employees', 'interns', 'consultants', 'managers']
OPTIONS = 'ABCD'
INSTRUCTION = 'Read the travel policy. Answer with one letter only. Choose E if the policy does not say.'

def generate():
    rng = random.Random(270102)
    cases = [(kind, letter) for kind in KINDS for letter in (
        'E'*20 if kind == 'Missing' else OPTIONS*5)]
    rng.shuffle(cases)
    for index, (kind, key) in enumerate(cases, 1):
        ref = f'TP-{index:03d}'
        item, other, third = rng.sample(ITEMS,3)
        role, extra = rng.sample(ROLES,2)
        a,b,c,d = rng.sample(range(15,96,5),4)
        choices = [a,b,c,d]
        if kind == 'Lookup':
            lines = [f'The {item} cap is ${a}.',f'The {other} cap is ${b}.',f'The {third} cap is ${c}.']
            rng.shuffle(lines)
            policy = ' '.join(lines)
            question = f'What is the {item} cap?'
        elif kind == 'Revision':
            old = f'Through {rng.choice([2024,2025])}, the {item} cap was ${b}.'
            new = f'From January 2026 onward, the {item} cap is ${a}.'
            lines = [old,new,f'The {other} cap is ${c}.']
            rng.shuffle(lines)
            policy = ' '.join(lines)
            question = f'What is the {item} cap in March 2027?'
        elif kind == 'Exception':
            lines = [f'The standard {item} cap is ${b}.',f'For {role}, the {item} cap is ${a}.',f'For {extra}, the {item} cap is ${c}.']
            rng.shuffle(lines)
            policy = ' '.join(lines)
            question = f'What is the {item} cap for {role}?'
        elif kind == 'Calculation':
            spent = rng.choice([5,10,15,20,25])
            cap = a + spent
            choices = [a,cap,cap+spent,cap+2*spent]
            policy = f'The daily {item} allowance is ${cap}. An earlier {item} claim today used ${spent} of it.'
            question = f'How much {item} allowance is left today?'
        else:
            policy = f'The {other} cap is ${b}. The {third} cap is ${c}. Receipts must be filed within 30 days.'
            question = f'What is the {item} cap?'
        if key != 'E':
            choices.remove(a)
            rng.shuffle(choices)
            choices.insert(OPTIONS.index(key),a)
        else:
            rng.shuffle(choices)
        options = ' | '.join(f'{k} ${v}' for k,v in zip(OPTIONS,choices)) + ' | E Not stated'
        prompt = f'{INSTRUCTION}\nPolicy {ref}: {policy}\nQuestion: {question}\n{options}\nAnswer:'
        yield dict(id=ref,kind=kind,prompt=prompt,gold=key)

if __name__=='__main__':
    data = list(generate())
    for filename,fields in [('prompts.json',['id','prompt']),('gold.json',['id','kind','gold'])]:
        (ROOT / filename).write_text(json.dumps([{k:r[k] for k in fields} for r in data],indent=2)+'\n')
