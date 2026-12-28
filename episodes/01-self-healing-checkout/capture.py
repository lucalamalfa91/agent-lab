import os,time,json,urllib.request as req
from playwright.sync_api import sync_playwright
from pathlib import Path
url='http://127.0.0.1:5182'
def post(path):
 return req.urlopen(req.Request(url+path,headers={'X-Lab':'1'},method='POST')).read()
post('/reset')
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
 p=b.new_page(viewport={'width':720,'height':900},device_scale_factor=1.5)
 p.on('pageerror',lambda e: print('ERROR',e,flush=True))
 p.goto(url+'/?film');p.evaluate('document.fonts.ready')
 print(p.evaluate('document.body.scrollHeight'),flush=True)
 box=p.locator('#break').bounding_box();x,y=box['x']+box['width']*.75,box['y']+30
 Path('frames').mkdir(exist_ok=True)
 start=time.monotonic();state=0;finish=0;meta=[];previous=''
 while True:
  t=time.monotonic()-start
  if t>720: raise TimeoutError()
  if state==0:
   p.mouse.move(x+145*max(0,1-t),y+130*max(0,1-t))
   if t>1.1:p.mouse.down();state=1
  elif state==1 and t>1.27:p.mouse.up();state=2;p.mouse.move(714,850)
  status,finished=p.evaluate('[document.getElementById("phase").textContent,!!window.finished]')
  if previous!=status: print(round(t,2),status,flush=True);previous=status
  if state==2 and finished:
   finish=t;state=3
   rows=p.evaluate('events')
   Path('recorded.ndjson').write_text(''.join(json.dumps(a)+'\n' for a in rows))
   assert rows[-1]['step']=='recovered'
  if state==3 and t-finish>2.65:p.mouse.move(x,y);p.mouse.down();state=4
  if state==4 and t-finish>3.1:p.mouse.up();state=5;p.mouse.move(715,855)
  if state==5 and t-finish>7.5:break
  meta.append([t,status]);p.screenshot(path='frames/%05d.jpg'%len(meta),quality=91,type='jpeg',timeout=15000)
  time.sleep(max(0,t+.091-(time.monotonic()-start)))
 Path('times.json').write_text(json.dumps(meta))
 assert p.inner_text('#amount')=='€70'
 print('frames',len(meta),flush=True);b.close()
