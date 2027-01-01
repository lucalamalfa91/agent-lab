"""Optional HTTP replay via the Vercel AI Gateway. Reads only the pinned synthetic fixture.
The published trace was collected via the gateway integration, not this HTTP client.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from analyze import SHA

MODEL = 'nvidia/nemotron-3.5-lightning-free'
API = 'https://ai-gateway.vercel.sh/v1/chat/completions'
HERE = Path(__file__).resolve().parent


def invoke(user_prompt, key):
    body = dict(model=MODEL, messages=[dict(role='user', content=user_prompt)],
                temperature=0, max_tokens=2048)
    req = Request(API, data=json.dumps(body).encode(),
                  headers={'Authorization': 'Bearer '+key, 'Content-Type': 'application/json'})
    for attempt in range(5):
        try:
            start = time.monotonic()
            with urlopen(req, timeout=150) as r:
                result = json.load(r)
            ms = round((time.monotonic()-start)*1000)
            break
        except HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            wait = e.headers.get('Retry-After','65')
            time.sleep(max(15, int(wait) if wait.isdecimal() else 65))
    v = result['choices'][0]
    usage = result.get('usage',{})
    raw = v['message'].get('content') or ''
    return dict(raw=raw, ms=ms, input=usage.get('prompt_tokens'), output=usage.get('completion_tokens'),
                cost=usage.get('cost'), finish=v.get('finish_reason'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--send-synthetic', action='store_true',
                     help='Confirm sharing 100 synthetic cases. Verify access, terms and current pricing first.')
    args = cli.parse_args()
    if not args.send_synthetic:
        cli.error('This command is opt-in. See --help and README.')
    payload = (HERE/'prompts.json').read_bytes()
    if hashlib.sha256(payload).hexdigest() != SHA:
        raise SystemExit('Only the original synthetic prompts may be sent.')
    path = HERE/'cloud-rerun.json'
    data = dict(metadata=dict(model=MODEL, promptFileSha256=SHA, temperature=0,
                              maxOutputTokens=2048, client='HTTP replay',
                              started=datetime.now(timezone.utc).isoformat()), rows=[])
    if path.exists():
        data = json.loads(path.read_text(encoding='utf8'))
        if data['metadata']['model'] != MODEL or data['metadata']['promptFileSha256'] != SHA:
            raise SystemExit('Existing checkpoint uses another model or dataset.')
    key = os.environ.get('AI_GATEWAY_API_KEY')
    if not key:
        raise SystemExit('Set AI_GATEWAY_API_KEY outside the repository.')
    for p in json.loads(payload):
        if any(r['id']==p['id'] for r in data['rows']):
            continue
        row = dict(id=p['id'], **invoke(p['prompt'], key))
        data['rows'].append(row)
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
        tmp.replace(path)
        print(row['id'], row['finish'], row['ms'], 'ms')
        if row['cost'] is not None and float(row['cost']) != 0:
            raise SystemExit('Nonzero charge reported. Stopping.')
        if len(data['rows']) < 100:
            time.sleep(14)


if __name__ == '__main__':
    main()
