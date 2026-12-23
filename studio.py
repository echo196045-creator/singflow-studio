from notes import timeline, overlays
import json, re, secrets, shutil, sys, threading, webbrowser, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from singflow import SR, save, decode, get_ffmpeg_exe, subprocess, np
from scipy.io import wavfile
from arrange import draft, arrange

import os
APP=Path(__file__).resolve().parent
ROOT=(Path(os.environ['LOCALAPPDATA'])/'SingFlow'/'Projects' if getattr(sys,'frozen',False) else APP/'renders/projects')
ROOT.mkdir(exist_ok=True,parents=True)
LINKS=[]
TOKEN=os.environ.pop('STUDIO_RESTART_TOKEN',None) or secrets.token_urlsafe(18)
LOCK=threading.Lock()
CREDIT='Instrument samples adapted from nbrosowsky/tonejs-instruments (https://github.com/nbrosowsky/tonejs-instruments), CC BY 3.0 https://creativecommons.org/licenses/by/3.0/ - pitched, filtered and arranged.'

def write(p,data):
    temp=p/'pending.json'
    temp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    temp.replace(p/'project.json')

def read(p):
    d=json.loads((p/'project.json').read_text(encoding='utf8'))
    d['slides']=timeline(d)
    return d

def ff(p,*args):
    subprocess.run([get_ffmpeg_exe(),'-v','error','-y',*args],cwd=p,check=True,timeout=200,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def prepare(p,title,source="default"):
    ff(p,'-protocol_whitelist','file,pipe','-f','mov','-i','input.mp4','-t','90','-map','0:v:0','-map','0:a:0',
       '-vf',"scale='min(1280,iw)':-2",'-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',
       '-map_metadata','-1','-movflags','+faststart','-ac','1','-ar','44100','-c:a','aac','preview.mp4')
    voice=decode(p/'preview.mp4')
    if len(voice)<SR: raise ValueError("视频太短")
    save(p/'voice.wav',voice)
    rows=draft(voice)
    tracks(p,voice,rows)
    data=dict(cover=True,song=title.split('·')[0].strip(),author=title.partition('·')[2].strip(),notes='',id=p.name,title=title,seconds=round(len(voice)/SR,3),style='piano',voice=100,band=100,
              template='white',lyrics=[],rows=rows)
    preset=read(ROOT/source) if source!="default" else data
    for key in ('style','voice','band','template','cover'):
        data[key]=preset[key]
    write(p,data)
    return data

def tracks(p,voice,rows):
    for mode in ['piano','nylon']:
        save(p/(mode+'.tmp.wav'),arrange(voice,rows,mode))
    for mode in ['piano','nylon']:
        (p/(mode+'.tmp.wav')).replace(p/(mode+'.wav'))

def update(p,body):
    d=read(p)
    assert body['style'] in ['piano','nylon'] and body['template'] in ['off','white','warm']
    assert all(0<=body[k]<=150 for k in ['voice','band'])
    assert len(body['lyrics'])<=200
    last=0
    for a,b,line in body['lyrics']:
        if not(last<=a<b<=d['seconds']+.05 and isinstance(line,str) and len(line)<=36):
            raise ValueError('检查歌词起止时间、重叠或字数（每句最多 36 字）')
        last=b
    for k,limit in [('song',22),('author',32),('notes',1800)]:
        value=body.get(k,d.get(k,''))
        if not isinstance(value,str) or len(value)>limit: raise ValueError('请缩短封面文字或碎碎念')
        d[k]=value
    d['cover']=bool(body.get('cover',d.get('cover',True)))
    d['slides']=timeline(d)
    d['score']=body.get('score')
    d['scoreHint']=str(body.get('scoreHint',''))[:160]
    if body['rows']!=d['rows']:
        if not d['rows'] or not body['rows']: raise ValueError('此曲使用固定分轨')
        last=0
        for a,ch,b in body['rows']:
            if not(last<=a<b<=d['seconds']+.05 and b-a>=.1 and re.fullmatch('[A-G]#?(m7|maj7|7|m)?',ch)):
                raise ValueError('请检查和弦名称和时间，避免重叠')
            last=b
        tracks(p,decode(p/'voice.wav'),body['rows'])
    for k in ['style','template','voice','band','lyrics','rows']: d[k]=body[k]
    write(p,d)
    return d

def stamp(t):
    n=round(t*100)
    return f'0:{n//6000:02}:{n//100%60:02}.{n%100:02}'

def export(p,d):
    warm=d['template']=='warm'
    color='&H00B8E7FF' if warm else '&H00FFFFFF'
    ass=f"""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Line,Microsoft YaHei,39,{color},&H0,&H70000000,&H60000000,0,0,0,0,100,100,2,0,1,1.4,1,2,24,24,260,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass+=overlays(d,stamp)
    for a,b,line in (d['lyrics'] if d['template']!='off' else []):
        safe=re.sub(r'[{}\\\r\n]','',line)
        ass+=f'Dialogue: 0,{stamp(a)},{stamp(b)},Line,,0,0,0,,{{\\fad(110,140)}}{safe}\n'
    (p/'captions.ass').write_text(ass,encoding='utf-8-sig')
    def audio(name):return wavfile.read(p/name)[1].astype(float)/32768
    mix=(audio('voice.wav')[:,None]*d['voice']+audio(d['style']+'.wav')*d['band'])/100
    save(p/'mix.wav',mix*min(2.6,.92/max(.001,np.max(abs(mix)))))
    opts=['-vf','ass=captions.ass','-c:v','libx264','-preset','veryfast','-crf','17'] if (d.get('cover') or timeline(d) or (d['template']!='off' and d['lyrics'])) else ['-c:v','copy']
    ff(p,'-i','preview.mp4','-i','mix.wav','-map','0:v','-map','1:a',*opts,'-metadata','comment='+CREDIT,
       '-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest','result.mp4')

    ff(p,'-i','result.mp4','-frames:v','1','-q:v','2','cover.jpg')

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,obj,code=200):
        data=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def route(self):
        path=urlsplit(self.path).path
        if not path.startswith('/'+TOKEN+'/'): return None
        return path[len(TOKEN)+2:]
    def do_GET(self):
        route=self.route()
        if route=='ping':
            if self.client_address[0]=='127.0.0.1':
                self.server.last_seen=__import__('time').monotonic()
            return self.reply(True)
        if route=='phones':
            return self.reply(LINKS if self.client_address[0]=='127.0.0.1' else [])
        if route=='list':
            return self.reply([read(p.parent) for p in sorted(ROOT.glob('*/project.json'),key=lambda p:p.stat().st_mtime,reverse=True) if re.fullmatch("[0-9a-f]{16}",p.parent.name)])
        if route=='': file=APP/'studio.html'
        elif route and re.fullmatch(r'([0-9a-f]{16})/(cover\.jpg|(preview|result|final)\.mp4|(nylon|piano|voice)\.wav)',route):
            file=ROOT/route
        else: return self.send_error(404)
        if not file.is_file(): return self.send_error(404)
        size=file.stat().st_size
        r=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
        a,b=(int(r[1]),min(size-1,int(r[2] or size-1))) if r else (0,size-1)
        if a>b:return self.send_error(416)
        self.send_response(206 if r else 200)
        if r:self.send_header('Content-Range',f'bytes {a}-{b}/{size}')
        self.send_header('Content-Type',{'.jpg':'image/jpeg','.html':'text/html; charset=utf-8','.mp4':'video/mp4','.wav':'audio/wav'}[file.suffix])
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Length',str(b-a+1))
        self.end_headers()
        with file.open('rb') as f:
            f.seek(a)
            while a<=b:
                chunk=f.read(min(65536,b-a+1))
                if not chunk:break
                try: self.wfile.write(chunk)
                except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError): return
                a+=len(chunk)
    def do_POST(self):
        route=self.route()
        if not route or self.headers.get('X-SingFlow')!='1':return self.send_error(403)
        n=int(self.headers.get('Content-Length',0))
        if not 0<n<=150*1024**2:return self.reply({'error':'文件需小于 150 MB'},413)
        try:
            with LOCK:
                if re.fullmatch('[0-9a-f]{16}/recognize',route):
                    from transcribe import recognize
                    language=json.loads(self.rfile.read(n))['language']
                    return self.reply(recognize(ROOT/route.split('/')[0]/'voice.wav',language))
                if re.fullmatch('[0-9a-f]{16}/score',route):
                    from scores import suggest
                    if n>200000:raise ValueError('歌词数据过长')
                    body=json.loads(self.rfile.read(n))
                    try:
                        return self.reply(suggest(body,decode(ROOT/route.split('/')[0]/'voice.wav')))
                    except OSError:
                        return self.reply({'error':'曲谱站暂时无法访问，检查网络或使用缓存曲谱'},400)
                if route=='slides':
                    return self.reply(timeline(json.loads(self.rfile.read(n))))
                if route=='new':
                    from urllib.parse import unquote
                    title=unquote(self.headers.get('X-Title',''))[:60]
                    p=ROOT/secrets.token_hex(8)
                    p.mkdir()
                    try:
                        (p/'input.mp4').write_bytes(self.rfile.read(n))
                        source=self.headers.get('X-Preset','default')
                        if not re.fullmatch('default|[0-9a-f]{16}',source):raise ValueError('模板无效')
                        d=prepare(p,title or '新清唱',source)
                    except Exception:
                        shutil.rmtree(p)
                        raise
                elif re.fullmatch('([0-9a-f]{16})/(save|export)',route):
                    p=ROOT/route.split('/')[0]
                    body=json.loads(self.rfile.read(n))
                    d=update(p,body)
                    if route.endswith('export'):export(p,d)
                else:return self.send_error(404)
            self.reply(d)
        except ValueError as e:self.reply({'error':str(e)},400)
        except Exception:
            import traceback
            traceback.print_exc()
            self.reply({'error':'处理失败，请检查视频音轨、时间或和弦'},400)

def phones(url):
    import ipaddress, segno
    for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
        addr=ipaddress.ip_address(ip)
        if addr.is_private and not addr.is_loopback and not addr.is_link_local:
            link=url.replace('127.0.0.1',ip)
            LINKS.append([link,segno.make(link,micro=False).svg_data_uri(scale=5)])

if __name__=='__main__':
    lan='--lan' in sys.argv
    server=ThreadingHTTPServer(('0.0.0.0' if lan else '127.0.0.1',8796),Handler)
    url=f'http://127.0.0.1:8796/{TOKEN}/'
    print(url,flush=True)
    if lan:phones(url)
    if '--open' in sys.argv:webbrowser.open(url)
    server.serve_forever()

