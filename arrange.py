"""Sparse acoustic accompaniment for short vocal takes."""
from singflow import NAMES, TYPES, SR, decode, melody
from pathlib import Path
from scipy.signal import butter, sosfilt
import numpy as np


def draft(voice):
    frames = melody(voice)
    if len(frames)<40:
        raise ValueError("未识别到足够的单声部旋律")
    times, pitches = frames.T
    pcs = np.rint(pitches).astype(int)%12
    scale = np.array([0,2,4,5,7,9,11])
    key = max(range(12),key=lambda k: np.mean(np.isin((pcs-k)%12,scale))+
              .04*np.mean((pcs[-30:]-k)%12==0))
    palette = [(int((key+n)%12),suffix) for n,suffix in zip(scale,["","m","m","","","m"])]
    rows=[]
    # Prefer phrase boundaries. Divide long held phrases only at a pitch change.
    for phrase in np.split(np.arange(len(times)),np.where(np.diff(times)>.28)[0]+1):
        if len(phrase)<16: continue
        start=0
        for i in range(1,len(phrase)+1):
            if i<len(phrase) and (times[phrase[i]]-times[phrase[start]]<1.85 or
                pcs[phrase[i]]==pcs[phrase[i-1]] or len(phrase)-i<40): continue
            ix=phrase[start:i]
            def fit(pair):
                r,q=pair
                rel=(pcs[ix]-r)%12
                return np.mean(np.isin(rel,TYPES[q]))+.14*np.mean(rel==0)+.045*(r==key)
            r,q=max(palette,key=fit)
            rows.append([round(float(times[ix[0]]),2),NAMES[r]+q,round(float(times[ix[-1]])+.02,2)])
            start=i
    if not rows: raise ValueError("没有找到连续乐句")
    return rows


def arrange(voice,rows,style):
    inst='guitar-nylon' if style=='nylon' else 'piano'
    guitar=style=='nylon'
    bank={}
    for key,midi in zip('E2 Fs2 A2 C3 E3 G3 A3 C4 E4 G4'.split(),[40,42,45,48,52,55,57,60,64,67]):
        p=Path(__file__).resolve().parent/'assets/tones'/(inst+key+'.mp3')
        if p.exists():
            z=decode(p)
            bank[midi]=z[max(0,np.argmax(abs(z)>.08*max(abs(z)))-400):]
    if not bank: raise ValueError("缺少乐器采样")
    y=np.zeros((len(voice),2))
    def note(time,n,amp,dur):
        base=min(bank,key=lambda k:abs(n-k))
        z=bank[base]
        i=round(time*SR)
        dest=y[i:i+round(dur*SR)]
        t=np.arange(len(dest))/SR
        pitch=n-base
        pos=t*SR*2**(pitch/12)
        a=np.interp(pos,np.arange(len(z)),z,right=0)
        # Gentle strokes lose more upper harmonics.
        cutoff=(610+1120*amp) if guitar else (510+940*amp)
        a=sosfilt(butter(2,cutoff,fs=SR,output='sos'),a)
        a/=np.std(a[:14000])+.0001
        attack=.026-.022*amp
        release=min(dur*.48,.32 if guitar else .55)
        env=np.sin(np.pi/2*np.clip((dur-t)/release,0,1))**2
        pan=np.clip((n-52)*.009,-.16,.16)
        dest[:]+= (amp*a*np.minimum(1,t/attack)*env)[:,None]*[1-pan,1+pan]


    for j,(start,label,end) in enumerate(rows):
        root=label[:2] if label[1:2]=='#' else label[0]
        r=NAMES.index(root)
        shape=TYPES[label[len(root):]]
        bass=(40 if guitar else 35)+(r-(40 if guitar else 35))%12
        mid=50+(r+shape[1]-50)%12
        top=mid+shape[2]-shape[1]
        span=end-start
        if span<.08: continue
        weight=.68+.22*np.tanh(np.std(voice[int(start*SR):int(end*SR)])*18)
        note(start,bass,.63*weight,span+.18)
        delay=min(.18 if guitar else .046,span*.24)
        note(start+delay,mid,.48*weight,span+.23-delay)
        if span>.36:
            dt=min(.72,span*.42) if guitar else .09
            note(start+dt,top,.41*weight,span+.23-dt)
        if span>2.35:
            note(start+span*.68,mid,.23,span*.32+.2)
    # Short room reflections on the instruments only.
    dry=y.copy()
    for ms,vol in [(17,.083),(29,.062),(43,.048),(71,.032),(98,.019)]:
        lag=round(ms*SR/1000)
        y[lag:]+=vol*dry[:-lag,::-1]
    y[-SR:]*=np.linspace(1,0,SR)[:,None]
    if np.std(y)<1e-8: raise ValueError("请保留至少一个有效和弦")
    y*=np.std(voice)*.255/np.std(y)
    return y

