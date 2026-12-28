from pathlib import Path
import subprocess as sp, numpy as np, json, wave
out=Path(__file__).resolve().parent
a,b=[out.parent/'episodes'/e/'audio' for e in ('S01E01','S01E02')]
rate=48000
def read(name,fx='anull'):
 assert (a/name).read_bytes()==(b/name).read_bytes()
 return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(a/name),'-af',fx,'-ar','48000','-ac','2','-f','f32le','-']),'<f4').reshape(-1,2).astype(float)
def save(name,x):
 assert abs(x).max()<.999
 with wave.open(str(out/name),'wb') as w:
  w.setparams((2,2,rate,0,'NONE',''))
  w.writeframes(np.rint(x*32768).astype('<i2').tobytes())
rows=json.loads((out/'SH001-mix-v01-inputs.json').read_text())
assert rows[1]['file']=='VO01-v02.wav'
v=read(rows[1]['file'],'highpass=f=72,equalizer=f=225:t=q:w=1.05:g=2.2,acompressor=threshold=0.145:ratio=1.7:attack=12:release=95:makeup=1.25')
# Stereo wall reflections and a short, diffuse tail, darkened with distance.
n=int(.29*rate)
t=np.arange(n)/rate
rng=np.random.default_rng(27)
wet=np.zeros((len(v)+n-1,2))
for i,taps in enumerate([[(.023,.12),(.047,.072),(.071,-.05)],[(.031,.11),(.042,-.068),(.063,.055)]]):
 h=rng.normal(size=n)*np.exp(-t/.052)*np.clip((t-.034)/.019,0,1)
 h*=.105/np.linalg.norm(h)
 for d,g in taps:h[round(d*rate)]+=g
 h=np.convolve(h,[.08,.17,.25,.25,.17,.08],'same')
 h-=np.convolve(h,np.ones(180)/180,'same')
 wet[:,i]=np.fft.irfft(np.fft.rfft(v[:,i],65536)*np.fft.rfft(h,65536),65536)[:len(wet)]
wet[:len(v)]+=v
wet*=10**(-2.1/20)
mix=np.zeros((8*rate,2))
for i,r in enumerate(rows):
 x=wet if i==1 else read(r['file'])*10**(r['db']/20)
 start=int(rate*r['start'])
 mix[start:start+len(x)]+=x
print(abs(mix).max())
save('SH001-mix-v02.wav',mix)
save('SH001-VO01-treated-v02.wav',wet)
with wave.open(str(out/'SH001-mix-v01.wav')) as w:
 old=np.frombuffer(w.readframes(8*rate),'<i2').reshape(-1,2)/32768
assert np.max(abs(old[:168000]-mix[:168000]))<.00004 and np.max(abs(old[240000:]-mix[240000:]))<.00004
cut=slice(3*rate,6*rate)
edge=np.ones((3*rate,1))
edge[:960,0]=np.linspace(0,1,960)
edge[-7200:,0]=np.linspace(1,0,7200)
save('SH001-mix-compare-v01-v02.wav',np.vstack([old[cut]*edge,np.zeros((24000,2)),mix[cut]*edge]))
