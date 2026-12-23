"""Shared timeline for the SingFlow notes template. Times use the source clock."""
import re

def clean(s):
    return re.sub(r'[{}\\\r\n]','',s).strip()

def wrap(s):
    lines=[]
    while len(s)>13:
        candidates=[m.end() for m in re.finditer(r'[，。！？、；,!? ]|工作流|合成|变暖|的时候|的话|因为|所以',s) if 5<=m.end()<=13]
        cut=min(candidates,key=lambda n:abs(n-len(s)/2)) if candidates else min(12,(len(s)+1)//2)
        lines.append(s[:cut])
        s=s[cut:].strip()
    if s:lines.append(s)
    return lines

def timeline(d):
    start=2.65 if d.get('cover') else .25
    end=d['seconds']-.36
    phrases=[]
    for para in d.get('notes','').splitlines():
        for sentence in re.split(r'(?<=[。！？!?；])',clean(para)):
            lines=wrap(sentence.strip())
            for i in range(0,len(lines),2):
                phrases.append(lines[i:i+2])
    if not phrases:return []
    if end-start<1.35*len(phrases):raise ValueError('碎碎念太多，请精简几句，让每句至少显示 1.35 秒')
    weights=[min(24,sum(map(len,x))) for x in phrases]
    factor=(end-start-1.35*len(phrases))/sum(weights)
    events=[]
    for w,lines in zip(weights,phrases):
        stop=start+1.35+factor*w
        events.append([round(start,2),round(stop-.06,2),lines])
        start=stop
    return events

def overlays(d,stamp):
    events=[]
    def add(a,b,attrs,text):
        events.append(f'Dialogue: 2,{stamp(a)},{stamp(b)},Line,,0,0,0,,{{{attrs}}}{text}\n')
    common=r'\an5\bord1.3\shad1.8\3c&H211E1B&\3a&H69&\4a&H50&'
    gold=r'\1c&HABDEFF&'
    if d.get('cover'):
        title=clean(d.get('song','')) or clean(d['title'].split('·')[0])
        by=clean(d.get('author',''))
        dur=min(2.48,d['seconds'])
        add(0,dur,r'\an7\pos(0,0)\bord0\shad0\1c&H110F11&\1a&H95&\fad(0,320)\p1','m 0 0 l 720 0 720 1280 0 1280')
        header=common+r'\fad(0,320)'
        fs=min(131,round(590/max(1,len(title))))
        add(0,dur,header+rf'\pos(360,394)\fnSTKaiti\fs{fs}\fsp5\b1\1c&HF3FAFF&',title)
        if by:
            size=min(39,round(730/max(1,len(by))))
            add(0,dur,header+gold+rf'\pos(360,502)\fnMicrosoft YaHei\fs{size}\fsp1',by)
    for a,b,lines in timeline(d):
        attrs=common+gold+r'\fnKaiTi\fs41\fsp1\move(360,382,360,367,0,340)\fad(215,195)'
        add(a,b,attrs,r'\N'.join(lines))
    return ''.join(events)
