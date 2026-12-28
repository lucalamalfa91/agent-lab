from pathlib import Path
import numpy as np,json,wave,subprocess,itertools
frames=json.load(open('times.json'))
t=0;timeline=[];cues=[];prev='';elapsed=0
segments=[]
for name,group in itertools.groupby(range(len(frames)),key=lambda i:frames[i][1]):
 ids=list(group)
 segments.append((name,ids))
rows=[json.loads(line) for line in open('recorded.ndjson')]
diffs=iter([x['data']for x in rows if x['step']=='diff'])
filters=[]
for state,ids in segments:
 realend=frames[ids[-1]+1][0] if ids[-1]+1<len(frames) else frames[-1][0]+.08
 span=realend-frames[ids[0]][0]
 length=min(span,{'READING':2.1,'WRITING':3.3,'TESTS':3.1,'GENERATED':1.85,'HEALTHY':2.5,'VERIFIED':3.4}.get(state,span))
 if state=='COMPILED':
  d=next(diffs)
  if d['old']==d['replacement']:length=2.2
 if length>0:
  cues.append((t,state))
  if span-length>0.5 and state in ('READING','WRITING','TESTS'):
   filters.append("drawbox=x=570:y=17:w=500:h=65:color=0x10141d:t=fill:enable='between(t,%.3f,%.3f)',drawtext=fontfile=fonts/SpaceGrotesk_700Bold.ttf:text='SANDBOX    /    SPED UP':x=698:y=34:fontsize=28:fontcolor=0xc0f975:enable='between(t,%.3f,%.3f)'"%(t,t+length,t,t+length))
 for i in ids:
  dt=frames[i+1][0]-frames[i][0] if i<len(frames)-1 else .08
  t+=dt*length/span;timeline.append(t)
print(t,cues,flush=True)
sr=44100;out=np.zeros(int(sr*t))
rng=np.random.default_rng(1)
def hit(at,d,f,amp=.1,fade=4,slide=0,noise=0):
 x=np.arange(int(sr*d))/sr
 a=(np.sin(2*np.pi*(f*x+slide*x*x*.5))+noise*rng.normal(size=len(x)))*amp*np.minimum(x*350,1)*np.exp(-fade*x/d)*np.minimum((d-x)*250,1)
 i=int(at*sr)
 if i<len(out):out[i:i+len(x)]+=a[:len(out)-i]
for j in range(int(t*2)):
 u=j*.5;v=[146.83,174.61,130.81,164.81][j//8%4]
 if j%2==0:hit(u,.26,115,.16,6,-340);hit(u,.69,v/2,.095)
 if j%8 in (0,3,6):hit(u,.63,v*2,.034);hit(u,.66,v*3,.02)
 hit(u+.25,.047,4200,.011,5,0,1.3)
for u,name in cues:
 if name in ['ALERT','REJECTED','FAIL']:
  hit(u,.35,238,.135,3,-385);hit(u+.18,.22,132,.09)
 elif name in ['VERIFIED','HEALTHY','8 / 8']:
  for j,f in enumerate([660,880,1108.7]):hit(u+j*.105,.51,f,.071)
 elif name in ['WRITING','TESTS']:
  for x in range(10):hit(u+.22+x*.132,.04,rng.uniform(490,1200),.05,4,-550,1)
 else:hit(u,.13,540,.068,4,1250)
out[-sr:]*=np.linspace(1,0,sr)
with wave.open('mix.wav','wb') as w:
 w.setparams((1,2,sr,0,'NONE',''));w.writeframes((np.tanh(out*1.6)*30500).astype('<i2').tobytes())
f=subprocess.Popen('ffmpeg -loglevel error -y -f image2pipe -framerate 30 -vcodec mjpeg -i - -i mix.wav -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart AgentLab-Repair.mp4'.split()[:-1]+['-vf',','.join(filters) or 'null','AgentLab-Repair.mp4'],stdin=subprocess.PIPE)
for i in np.searchsorted(timeline,np.arange(0,t,1/30)):
 f.stdin.write(Path(f'frames/{i+1:05d}.jpg').read_bytes())
f.stdin.close();assert f.wait()==0
