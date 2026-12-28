from pathlib import Path
import subprocess as sp, numpy as np, json, wave
out=Path(__file__).resolve().parent
a,b=[out.parent/'episodes'/e/'audio' for e in ('S01E01','S01E02')]
rate=48000
def read(name,fx='anull'):
 src=out/name if name=='VO01-v03-1.wav' else a/name
 if src==a/name: assert src.read_bytes()==(b/name).read_bytes()
 return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(src),'-af',fx,'-ar','48000','-ac','2','-f','f32le','-']),'<f4').reshape(-1,2).astype(float)
def save(name,x):
 assert abs(x).max()<.999
 with wave.open(str(out/name),'wb') as w:
  w.setparams((2,2,rate,0,'NONE',''))
  w.writeframes(np.rint(x*32768).astype('<i2').tobytes())
rows=json.loads((out/'SH001-mix-v01-inputs.json').read_text())
assert rows[1]['file']=='VO01-v02.wav'
# Keep natural dynamics, soften close-mic presence, retain the leading /f/.
src=out.parent/'assets/audio/SH001-v01/VO01-v03/VO01-v03.wav'
# +80 cents, compensate duration before resampling, keep the unvoiced onset.
hz=round(rate*2**(.8/12))
fx=f'atempo={rate/hz},asetrate={hz},aresample=48000,apad,atrim=end_sample=48000'
y=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(src),'-af',fx,'-f','f32le','-']),'<f4').reshape(-1,2)
with wave.open(str(src)) as f:
 x=np.frombuffer(f.readframes(rate),'<i2').reshape(-1,2)/32768
g=np.clip((np.arange(rate)/rate-.13)/.04,0,1)[:,None]
y=x*(1-g)+y*g
y*=np.sqrt(np.mean(x*x)/np.mean(y*y))
save('VO01-v03-1.wav',y)
voice=read('VO01-v03-1.wav','highpass=f=78,equalizer=f=3150:t=q:w=0.9:g=-1.5,treble=g=-2.2:f=5900')
wind=read(rows[0]['file'])
piano=read(rows[2]['file'])
# A pair of asymmetric facade reflections, followed by scattered returns.
rng=np.random.default_rng(1123)
n=int(.56*rate)
t=np.arange(n)/rate
irs=[]
for taps in [[(13.2,.235),(22.6,.109),(33.2,-.078),(48.4,.063),(72.8,.044)],
             [(13.8,.096),(22.1,.21),(35.3,.091),(53.2,-.075),(68.1,.05)]]:
 h=rng.normal(size=n)*np.exp(-t/.091)*np.clip((t-.024)/.025,0,1)*np.clip((.56-t)/.05,0,1)
 h*=.215/np.linalg.norm(h)
 for ms,g in taps:h[round(ms*48)]+=g
 h=np.convolve(h,[.07,.24,.38,.24,.07],'same')
 h-=np.convolve(h,np.ones(240)/240,'same')
 irs.append(h)
def field(x,send):
 size=len(x)+n-1
 m=1<<(size-1).bit_length()
 y=np.stack([np.fft.irfft(np.fft.rfft(x[:,i],m)*np.fft.rfft(irs[i],m),m)[:size] for i in range(2)],axis=1)*send
 y[:len(x)]+=x
 return y
v=field(voice,1.12)*10**(-0.7/20)
w=field(wind,.32)[:len(wind)]*10**(3/20)
w[-4800:]*=np.linspace(1,0,4800)[:,None]
mix=np.zeros((8*rate,2))
for r,x in zip(rows,[w,v,piano*10**(-9/20)]):
 start=int(rate*r['start'])
 mix[start:start+len(x)]+=x
save('SH001-mix-v05.wav',mix)
