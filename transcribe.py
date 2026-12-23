from pathlib import Path
from functools import lru_cache
import re
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

MODEL=Path(__file__).resolve().parent/'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'

@lru_cache(maxsize=1)
def engine(language):
    import sherpa_onnx
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),
        num_threads=3,language=language,use_itn=True)

def captions(result,start,end):
    rows=[]
    line=''
    first=last=start
    for token,ts in zip(result.tokens,result.timestamps):
        if token.startswith('<'):continue
        word=token.replace('▁',' ')
        if line and word.strip() in ('。','，','！','？','.',',','!','?'):
            if len(line)<36:line+=word.strip()
            last=min(end,max(last,round(start+ts,3)))
            continue
        now=min(end,max(last,round(start+ts,3)))
        candidate=(line+word).strip()
        boundary=word.startswith(' ') or re.search('[一-鿿]',word)
        if line and now>first and (now-last>.55 or len(candidate)>36 or
            (boundary and (len(candidate)>29 or now-first>4.2))):
            rows.append([first,min(now,round(last+.55,3)),line])
            line=''
        if not line:first=now
        line=(line+word).strip()
        last=now
    if line and first<end:rows.append([first,min(end,round(last+.8,3)),line])
    return rows

def recognize(path,language):
    if language not in ('auto','zh','en','yue'):raise ValueError('不支持该语言')
    sr,x=wavfile.read(path)
    if x.ndim>1:x=x.mean(axis=1)
    x=resample_poly(x.astype(np.float32)/32768,16000,sr)
    model=engine(language)
    rows=[]
    i=0
    while i<len(x):
        j=len(x)
        if j-i>26*16000:
            energy=np.abs(x[i+18*16000:i+25*16000]).reshape(-1,1600).mean(axis=1)
            j=i+18*16000+int(energy.argmin())*1600+800
        stream=model.create_stream()
        stream.accept_waveform(16000,x[i:j])
        model.decode_stream(stream)
        rows.extend(captions(stream.result,i/16000,round(j/16000,3)))
        i=j
    return rows[:200]

