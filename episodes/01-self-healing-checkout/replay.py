from pathlib import Path
import json
s=Path('ui.html').read_text()
s=s.replace('<button id="skip">Fast replay</button>','<button id="skip">Fast replay</button><button id="negative">See rollback</button>')
s=s.replace('if(saved){for(let row of saved)await event(row)}','if(saved){for(let row of (negative?rollback:saved))await event(row)}')
s=s.replace('async function run(quick=false){','async function run(quick=false,negative=false){')
s=s.replace("if(!live){set('mode'", """const rollback=ROLLBACK_ROWS
$('negative').onclick=()=>run(false,true)
if(!live){set('mode'""").replace('ROLLBACK_ROWS',json.dumps([json.loads(l)for l in Path('evidence/rollback.ndjson').read_text().splitlines()]))
s=s.replace("attempt===1?'Qwen gets", "negativeMode?'This run had no null-safety reminder. Three failed attempts trigger rollback.':attempt===1?'Qwen gets")
s=s.replace("let running=false","let negativeMode=false,running=false").replace("reset();fast=quick","reset();negativeMode=negative;fast=quick")
s=s.replace("if(hold)await wait(fast?1:hold)","if(hold)await wait(fast?1:negativeMode?hold*.35:hold)")
s=s.replace('The model and .NET compiler run only in the live package.', 'The model and .NET compiler run only in the live package. See rollback shows an earlier run without the null-safety reminder. Its three rejected outputs restored the baseline.')
s=s.replace('</style>', '.tools{flex-wrap:wrap}.tools button{min-width:120px}#code code{font-family:monospace}#history{overflow-wrap:anywhere}</style>')
exec(Path('make.py').read_text().replace("Path('ui.html').read_text()","s").replace("build('offline' in sys.argv)","build(True)"))
