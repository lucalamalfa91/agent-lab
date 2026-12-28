import os,json
from pathlib import Path
from playwright.sync_api import sync_playwright
events=[json.loads(line)for line in Path('recorded.ndjson').read_text().splitlines()]
assert events[-1]['step']=='recovered'
assert len(next(row['data']['probes']for row in events if row['step']=='gate'))==36
assert all(x['actual']==x['expected']for row in events if row['step']=='gate'for x in row['data']['probes'])
assert 'options' not in next(row['data']['input']for row in events if row['step']=='model')
p=[row['data']for row in events if row['step']=='proposal'][-1]
assert Path('artifacts/Pricing.cs').read_text().splitlines()[p['line']-1].strip()==p['replacement']
assert Path('artifacts/Regression.csx').read_text().splitlines()==[p['regression'],p['discount']]
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
 for w in [390,1280]:
  pg=b.new_page(viewport={'width':w,'height':920})
  pg.on('pageerror',lambda e: print('error',e))
  pg.goto(Path('AgentLab-Repair-Replay.html').resolve().as_uri())
  pg.set_default_timeout(10000)
  pg.click('#skip');pg.wait_for_function('window.finished===true')
  assert pg.inner_text('#phase')=='HEALTHY',pg.inner_text('body')
  assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
  pg.click('#coupon');assert pg.inner_text('#amount')=='€70'
  pg.click('#reset');assert pg.inner_text('#amount')=='€80'
  pg.evaluate('window.setTimeout=((fn)=>((f,ms,...a)=>fn(f,Math.min(ms,2),...a)))(window.setTimeout.bind(window))')
  pg.click('#negative');pg.wait_for_function('window.finished===true')
  assert pg.inner_text('#phase')=='ROLLBACK'
  assert pg.inner_text('#amount')=='€80'
  print(w,'OK')
 b.close()
