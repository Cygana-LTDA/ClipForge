"""O FFmpeg para o som: rodar, ler qualquer áudio e gravar uma voz. Ele é um programa de fora: o que devolve é conferido antes de usar."""
import os,subprocess,wave
import numpy as np
from audio.base.erros import Erro
from audio.base.sinal import SR
BAIXA=dict(creationflags=0x4000) if os.name=='nt' else {}
def roda(*c,entrada=None):
    r=subprocess.run(c,input=entrada,stdin=subprocess.DEVNULL if entrada is None else None,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**BAIXA)
    if r.returncode: raise Erro(f'{c[0]} falhou: '+r.stderr.decode('utf-8','replace').strip()[-400:])
    return r
def le_som(a,canais=1):
    """Qualquer áudio que o FFmpeg abra, em 48 kHz: (amostras, canais)."""
    x=np.frombuffer(roda('ffmpeg','-v','error','-i',a,'-vn','-f','f32le','-ac',str(canais),'-ar',str(SR),'-').stdout,np.float32).reshape(-1,canais)
    if not len(x) or not np.isfinite(x).all(): raise Erro(f'{a}: sem áudio que se possa ler')
    return x
def grava_mono(a,x):
    with open(a,'xb') as f, wave.open(f,'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x,-1,1)*32767).round().astype('<i2').tobytes())
