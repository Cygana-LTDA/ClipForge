"""Local image reading and writing through FFmpeg (no imaging library here)."""
import subprocess, numpy as np
def size(p):
    o = subprocess.run(['ffprobe','-v','error','-show_entries','stream=width,height','-of','csv=p=0',p],capture_output=True,text=True,check=True).stdout.strip().split(',')
    return int(o[0]), int(o[1])
def read(p, fmt='rgb24'):
    w,h = size(p); n = 3 if fmt=='rgb24' else 1
    b = subprocess.run(['ffmpeg','-v','error','-i',p,'-frames:v','1','-f','rawvideo','-pix_fmt',fmt,'-'],capture_output=True,check=True).stdout
    a = np.frombuffer(b,np.uint8).reshape(h,w,n).astype(np.float32)/255
    return a if n==3 else a[...,0]
def write(p, a, up=1):
    a = np.clip(np.round(a*255),0,255).astype(np.uint8) if a.dtype!=np.uint8 else a
    if a.ndim==2: a = np.repeat(a[...,None],3,2)
    if up>1: a = a.repeat(up,0).repeat(up,1)
    h,w = a.shape[:2]
    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-i','-',p],input=a.tobytes(),check=True)
