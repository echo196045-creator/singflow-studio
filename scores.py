"""Lookup by title only. Audio and lyric alignment stay local."""
import ctypes, difflib, html, json, re, time
from pathlib import Path
from urllib.parse import quote,urlsplit,unquote
from urllib.request import build_opener, HTTPRedirectHandler
import numpy as np
from singflow import NAMES,TYPES,melody

HAVEN='https://chords-haven.blogspot.com'
POLY='https://polygon.guitars/tabs/'
KNOWN={'富士山下':('陈奕迅',POLY+quote('陳奕迅-eason-chan-富士山下')),
       '趁早':('张惠妹',HAVEN+'/2013/03/blog-post_31.html')}
CACHE=Path(__file__).parent/'renders'/'scores'

def norm(s):
    if hasattr(ctypes,'windll') and s:
        buf=ctypes.create_unicode_buffer(len(s)*2+4)
        if ctypes.windll.kernel32.LCMapStringW(0x804,0x02000000,s,-1,buf,len(buf)):s=buf.value
    return ''.join(c for c in s.lower() if c.isalnum())

class Direct(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def fetch(url):
    with build_opener(Direct).open(url,timeout=6) as r:
        return r.read(3000000).decode('utf8','replace')

def lookup(song,artist='',url=''):
    song=norm(song)
    if not song:raise ValueError('请填写歌名')
    if url:
        if not re.fullmatch(r'https://(?:polygon\.guitars/tabs/[^?#/\s]+|chords-haven\.blogspot\.com/\d{4}/\d{2}/[\w.-]+\.html)',url):
            raise ValueError('请使用 Polygon 或 Chords Haven 的具体曲谱链接')
        return url
    if song in KNOWN and (not artist or norm(KNOWN[song][0]) in norm(artist)):
        return KNOWN[song][1]
    import hashlib
    CACHE.mkdir(exist_ok=True,parents=True)
    index=CACHE/(hashlib.sha256((song+'|'+norm(artist)).encode()).hexdigest()+'.url')
    if index.exists() and time.time()-index.stat().st_mtime<604800:
        return lookup(song,artist,index.read_text())
    page=fetch(HAVEN+'/search?q='+quote(song))
    hits=[]
    for path,title in re.findall(r"""<a href=['"]https?://chords-haven\.blogspot\.com(/\d{4}/\d{2}/[\w.-]+\.html)['"]>\s*([^<]+)</a>""",page):
        title=norm(html.unescape(title))
        if title.endswith(song) and (not artist or norm(artist) in title):hits.append(HAVEN+path)
    if len(set(hits))!=1:raise ValueError('没有找到唯一匹配的曲谱，可指定谱页链接')
    index.write_text(hits[0])
    return hits[0]

def parse(page):
    m=re.search(r'"content"\s*:\s*("(?:[^"\\]|\\.)*")',page)
    text='';marks=[]
    if m and '｜' in m[1]:
        lines=json.loads(m[1]).splitlines()
        for prev,line in zip(lines,lines[1:]):
            if not re.search('[一-鿿]',line) or not re.search('[|｜]',prev):continue
            chords=re.findall(r'(?<![a-zA-Z])[A-G][#b]?[a-z0-9/+A-G#]*',prev)
            for pos,ch in zip(re.finditer(r'\(',line),chords):
                marks.append([len(text)+len(norm(line[:pos.start()])),ch])
            text+=norm(line)
    else:
        raw=html.unescape(re.sub('<[^>]+>','',re.sub('(?i)<br[^>]*>','\n',page)))
        for line in raw.splitlines():
            if not re.search('[一-鿿]',line) or not re.search(r'\[[A-G]',line):continue
            parts=re.split(r'\[([A-G][^\]]{0,12})\]',line)
            text+=norm(parts[0])
            for ch,word in zip(parts[1::2],parts[2::2]):
                if norm(word):marks.append([len(text),ch])
                text+=norm(word)
    if len(marks)<2:raise ValueError('谱面格式不支持自动定位')
    return text,marks

def getchart(url):
    import hashlib
    CACHE.mkdir(exist_ok=True,parents=True)
    p=CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.json')
    if p.exists() and time.time()-p.stat().st_mtime<604800:return json.loads(p.read_text()),'缓存'
    try:chart=parse(fetch(url))
    except Exception:
        if p.exists():return json.loads(p.read_text()),'离线缓存'
        raise
    p.write_text(json.dumps(chart))
    return chart,'联网'

def chord(ch,shift):
    m=re.match('([A-G])([#b]?)(.*)',ch)
    root=(NAMES.index(m[1])+{'':0,'#':1,'b':-1}[m[2]]+shift)%12
    suffix=m[3].split('/')[0]
    if suffix not in TYPES:suffix='m' if suffix.startswith('m') and not suffix.startswith('maj') else ''
    return NAMES[root]+suffix

def match(chart,lyrics,x,manual=None):
    text,marks=chart
    words='';ts=[]
    for a,b,line in lyrics:
        line=norm(line)
        words+=line
        ts.extend(np.linspace(a,b,len(line),endpoint=False))
    matches=difflib.SequenceMatcher(None,text,words,autojunk=False).get_matching_blocks()
    anchors=[(m.a+i,m.b+i) for m in matches for i in range(m.size)]
    ratio=len(anchors)/max(1,len(words))
    if len(anchors)<5 or ratio<.35:raise ValueError('歌词匹配不足，请先校对歌词再匹配')
    ix,iy=np.array(anchors).T
    start=max(0,int(ix[0]-iy[0]))
    stop=int(ix[-1]+len(words)-iy[-1])
    if stop-start>len(words)*1.55:raise ValueError('匹配跨越多个段落，请核对歌词')
    points=[]
    for i,ch in marks:
        if i>=stop:break
        j=int(round(np.interp(i,ix,iy))) if ix[0]<=i<=ix[-1] else i-start if i<ix[0] else i-ix[-1]+iy[-1]
        if i<=start:points=[]
        points.append((round(float(ts[max(0,min(j,len(ts)-1))]),2),ch))
    if not points:raise ValueError('这一段没有可用和弦')
    if points[0][0]-ts[0]>.55:points.insert(0,(round(float(ts[0]),2),points[0][1]))
    if len(points)>1 and points[1][0]-points[0][0]<.48:
        points[1]=(points[0][0],points[1][1])
        points.pop(0)
    rows=[]
    for (t,c),(u,_) in zip(points,points[1:]+[(lyrics[-1][1],None)]):
        if u-t>=.12:rows.append([t,c,u])
    if len(rows)<2:raise ValueError('可定位的换和弦点不足')
    frames=melody(x)
    if not len(frames):raise ValueError('没有可用音高')
    def fit(k):
        result=[]
        for a,c,b in rows:
            name=chord(c,k)
            root=name[:2] if name[1:2]=='#' else name[:1]
            notes=np.array(TYPES[name[len(root):]])+NAMES.index(root)
            pitches=frames[(frames[:,0]>=a)&(frames[:,0]<b),1]
            dist=np.min(abs((pitches[:,None]-notes+6)%12-6),axis=1)
            result.extend(np.exp(-dist**2/.75))
        # A sustained final root helps distinguish adjacent keys on the circle of fifths.
        root=chord(rows[-1][1],k)
        end=frames[frames[:,0]>=rows[-1][0],1]
        cadence=0
        if root in NAMES and len(end)>35:
            cadence=.21*np.mean(abs((end-NAMES.index(root)+6)%12-6)<.55)
        return (np.mean(result) if result else 0)+cadence
    shift=max(range(-5,7),key=fit) if manual is None else int(manual)
    return [[a,chord(c,shift),b] for a,c,b in rows],dict(shift=shift,matched=round(100*ratio),offset=start)

def suggest(body,x):
    url=lookup(body['song'],body.get('artist',''),body.get('url','').strip())
    chart,origin=getchart(url)
    rows,info=match(chart,body['lyrics'],x,body.get('shift'))
    return dict(rows=rows,score=dict(url=url,origin=origin,**info))
