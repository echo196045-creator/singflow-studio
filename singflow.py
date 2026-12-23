"""Local monophonic vocal to accompaniment prototype."""
import argparse, json, subprocess
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import find_peaks, resample_poly
from imageio_ffmpeg import get_ffmpeg_exe

SR = 44100
NAMES = "C C# D D# E F F# G G# A A# B".split()
TYPES = {"": [0,4,7], "m":[0,3,7], "7":[0,4,7,10],
         "maj7":[0,4,7,11], "m7":[0,3,7,10]}
DEMO = [[57,"Am"],[60,"C"],[64,"C"],[67,"C"],[69,"F"],
        [65,"F"],[62,"Dm"],[67,"G7"],[71,"G7"],[72,"C"],[69,"Am"]]

def hz(n):
    return 440 * 2**((n-69)/12)

def save(path, x):
    wavfile.write(path, SR, (32767*np.clip(x,-1,1)).astype(np.int16))

def fixture(path):
    parts = [np.zeros(SR//4)]
    for (note,_), duration in zip(DEMO[1:-1],[.5,.4,.8,.48,.6,.7,.4,.54,1.2]):
        t = np.arange(round(duration*SR))/SR
        phase = 2*np.pi*hz(note+3)*t + .15*np.sin(32*t)
        parts.extend([.28*(np.sin(phase)+.24*np.sin(2*phase))*np.minimum(1,60*np.minimum(t,duration-t)),
                      np.zeros(round(SR*(.8 if note==65 else .06)))])
    save(path,np.concatenate(parts))

def decode(path):
    raw = subprocess.check_output([get_ffmpeg_exe(),"-v","error","-i",str(path),
        "-vn","-ac","1","-ar",str(SR),"-f","f32le","-"],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return np.frombuffer(raw,"<f4")

def melody(audio):
    x = resample_poly(audio, 80,441)
    floor = max(.0003, np.percentile(abs(x),95)*.065)
    frames = []
    for i in range(0,len(x)-480,80):
        y = x[i:i+480].astype(float)
        y -= y.mean()
        if np.std(y)<floor:
            continue
        ac = np.fft.irfft(abs(np.fft.rfft(y,1024))**2)[:117]
        peaks = find_peaks(ac,height=.48*ac[0])[0]
        peaks = peaks[peaks>=8]
        if not len(peaks):
            continue
        k = peaks[ac[peaks]>=.91*max(ac[peaks])][0]
        a,b,c = ac[k-1:k+2]
        lag = k+.5*(a-c)/(a-2*b+c)
        frames.append((i/8000+.03,69+12*np.log2(8000/lag/440)))
    return np.array(frames)

def align(frames, score):
    # Open ends allow the singer to start and stop inside the chart.
    if len(frames)<25:
        raise ValueError("有效歌声不足")
    ref = np.array([n for n,_ in score])
    best = None
    for shift in range(-12,13):
        cost = np.minimum(abs(frames[:,1,None]-ref-shift),4)
        d = cost[0].copy()
        trace = []
        for row in cost[1:]:
            moves = np.stack([d,np.r_[np.inf,d[:-1]],np.r_[np.inf,np.inf,d[:-2]+5][:len(d)]])
            trace.append(moves.argmin(axis=0))
            d = row+moves.min(axis=0)
        if best is None or d.min()<best[0]:
            j = int(d.argmin())
            route = [j]
            for step in reversed(trace):
                j -= int(step[j])
                route.append(j)
            best = d.min(),shift,np.array(route[::-1])
    loss,shift,route = best
    events = []
    for i,(time,_) in enumerate(frames):
        chord = score[route[i]][1]
        if not events or chord!=events[-1]["source"] or time-frames[i-1,0]>.32:
            root = chord[:2] if chord[1:2]=="#" else chord[:1]
            key = (NAMES.index(root)+shift)%12
            suffix = chord[len(root):]
            events.append(dict(start=round(time,3),source=chord,chord=NAMES[key]+suffix,
                               notes=[48+key+n for n in TYPES[suffix]]))
        events[-1]["end"] = round(time+.01,3)
    return dict(shift=shift,error=round(loss/len(route),3),first=int(route[0]),
                last=int(route[-1]),events=events)

def render(plan,length,style):
    out = np.zeros(length)
    rng = np.random.default_rng(23)
    def play(start,duration,note,gain,decay):
        i = round(start*SR)
        section = out[i:i+round(duration*SR)]
        t = np.arange(len(section))/SR
        p = 2*np.pi*hz(note)*t
        wave = sum(np.sin(p*k)*np.exp(-t*k*.9)/k**1.5 for k in range(1,7))
        section += gain*wave*np.exp(-decay*t)*np.minimum(1,t*180)*np.clip((duration-t)*18,0,1)
    for e in plan["events"]:
        s = e["start"]
        span = e["end"]-s
        notes = e["notes"]
        beats = max(1,round(span/.55))
        step = span/beats
        play(s,span+.12,notes[0]-12,.13,1.9)
        for b in range(beats):
            at = s+b*step
            if style=="picked":
                for j,k in enumerate([0,2,1,2]):
                    play(at+j*step/4,min(.72,span-b*step-j*step/4+.15),notes[k],.105,4)
            else:
                for j,n in enumerate(notes):
                    play(at+j*.009,step+.12,n+12,.068,2.5)
            if span>.27:
                i = round(at*SR)
                drum = out[i:i+4410]
                t = np.arange(len(drum))/SR
                drum += (.095*np.sin(2*np.pi*(78*t-130*t*t))+.018*rng.normal(size=len(t)))*np.exp(-40*t)
    return out

def run():
    p = argparse.ArgumentParser()
    p.add_argument("media",nargs="?")
    p.add_argument("--score",type=Path)
    p.add_argument("--out",type=Path,default=Path("renders"))
    p.add_argument("--voice",type=float,default=1)
    p.add_argument("--band",type=float,default=.65)
    args = p.parse_args()
    out = args.out
    out.mkdir(exist_ok=True,parents=True)
    if args.media:
        if not args.score:
            p.error("请用 --score 指定参考谱")
        score = json.loads(args.score.read_text(encoding="utf-8-sig"))
    else:
        score = DEMO
        args.media = out/"fixture.wav"
        fixture(args.media)
        (out/"example.json").write_text(json.dumps(score))
    voice = decode(args.media)
    plan = align(melody(voice),score)
    print(plan)
    (out/"timeline.json").write_text(json.dumps(plan,indent=2))
    for style in ("picked","keys"):
        band = render(plan,len(voice),style)
        save(out/(style+".wav"),band)
        mix = args.voice*voice+args.band*band
        save(out/(style+"-mix.wav"),mix/max(1,np.max(abs(mix))/.98))

if __name__=="__main__":
    run()

