from pathlib import Path
import cv2 as cv, numpy as np, subprocess as sp
out=Path(__file__).resolve().parent
src=out.parents[1]/'clips/SH001-seedance-R02.mp4'
# output frame, input frame, local speed
keys=[(22,22,1),(32,31,.63),(42,36,.49),(50,41,.81),(59,51,1.38),(78,78,1)]
def original(i):
 for (l,a,u),(r,b,v) in zip(keys,keys[1:]):
  if l<i<r:
   z=(i-l)/(r-l)
   return a+(b-a)*z*z*(3-2*z)+(r-l)*z*(1-z)*((1-z)*u-z*v)
 for k,s,_ in keys:
  if k==i:return s
 return i
flow=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM)
grid=np.mgrid[:720,:1280][::-1].transpose(1,2,0).astype('float32')
def interp(a,b,t):
 if t<.001:return a
 x,y=[cv.cvtColor(im,cv.COLOR_BGR2GRAY) for im in (a,b)]
 f=flow.calc(x,y,None);g=flow.calc(y,x,None)
 def warp(im,d):return cv.remap(im,grid-d,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
 return cv.addWeighted(warp(a,t*f),1-t,warp(b,(1-t)*g),t,0)
v=cv.VideoCapture(str(src))
frames={}
cmd=['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','bgr24','-s','1280x720','-r','24','-i','-','-i',str(src),'-map','0:v','-map','1:a:0','-c:a','copy','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-preset','fast','-movflags','+faststart','-t','8',str(out/'B-R03.mp4')]
j=-1
with sp.Popen(cmd,stdin=sp.PIPE) as enc:
 for i in range(192):
  n=original(i);k=int(n)
  while j<k+1:
   j+=1;ok,frames[j]=v.read();assert ok
  enc.stdin.write(interp(frames[k],frames[k+1],n-k).tobytes())
  for key in list(frames):
   if key<k:del frames[key]
assert enc.returncode==0
