from pathlib import Path
import json,base64,sys
def trace(file):
 return [json.loads(l)for l in Path(file).read_text().splitlines() if l.startswith('{')]
def build(offline):
 fonts=''.join('@font-face{font-family:Space;font-weight:'+w+';src:url(data:font/ttf;base64,'+base64.b64encode(next(Path('fonts').glob('*'+w+'*.ttf')).read_bytes()).decode()+')}' for w in ['400','700'])
 data=json.dumps(trace('recorded.ndjson')) if offline else 'null'
 Path('AgentLab-Repair-Replay.html' if offline else 'live.html').write_text(Path('ui.html').read_text().replace('/*FONTS*/',fonts).replace('/*DATA*/null',data)+'<!--'+Path('fonts/OFL.txt').read_text()+'-->')
build('offline' in sys.argv)
