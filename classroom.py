"""Local-only classroom workspace at one stable address."""
from pathlib import Path
import sys,os,webbrowser,http.client,time
from urllib.parse import urlsplit
BASE=Path(__file__).resolve().parent
PORT=18796
URL=f'http://127.0.0.1:{PORT}/'
if sys.stdout is None:
    (BASE/'renders').mkdir(exist_ok=True)
    sys.stdout=sys.stderr=(BASE/'renders/live.log').open('a',encoding='utf8',buffering=1)

def running():
    conn=http.client.HTTPConnection('127.0.0.1',PORT,timeout=2)
    try:
        conn.request('GET','/health')
        return conn.getresponse().read(64)==b'SingFlow-live-v1'
    except (OSError,http.client.HTTPException):return False
    finally:conn.close()

if __name__=='__main__' and '--open' in sys.argv and running():
    webbrowser.open(URL,new=2)
    sys.exit()

import studio
def make_page():
    page=(BASE/'studio.html').read_text(encoding='utf8')
    page=page.replace('id="name" maxlength','id="name" value="趁早" maxlength').replace('id="artist" maxlength','id="artist" value="张惠妹" maxlength')
    page=page.replace('<option value="zh">普通话','<option selected value="zh">普通话')
    page=page.replace('<label>沿用设置','<label hidden>沿用设置')
    page=page.replace('歌词识别 · 本机处理','歌词识别').replace('从一段清唱开始','导入清唱').replace('选择伴奏，写下想说的话。','拖入视频，选择伴奏，再生成预览。')
    page=page.replace('</style>',"""@media(min-width:760px){body.empty header{padding-block:10px}.empty #welcome{display:none}.empty main{max-width:960px;padding-top:6px}.empty #upload{padding:16px 24px}.empty #dropZone{padding:14px}.empty #upload label{margin:5px 0}.empty #upload .pair label,.empty #upload .copyBox{display:flex;align-items:center;gap:16px;white-space:nowrap}.empty #upload .pair label>* ,.empty #upload .copyBox textarea{flex:1;min-width:0}.empty #upload .track{grid-template-columns:80px 1fr 55px}.empty #copyText{height:64px}.empty #uploadStatus{min-height:12px}.empty #scoreUrl{margin:4px 0}} .empty footer{display:none}#uploadStatus{font-weight:600}</style>""")
    page=page.replace("load().catch(e=>msg(e.message))","""if(location.protocol==='file:'){
 document.body.classList.add('empty');$('upload').hidden=false;$('project').hidden=true
 $('submit').disabled=true
 msg('请双击同一文件夹中的「课堂展示.cmd」启动本地处理服务。')
}else load().catch(e=>msg(e.message))
document.addEventListener('dragover',e=>e.preventDefault())
document.addEventListener('drop',e=>{e.preventDefault();if(!zone.contains(e.target)&&!$('upload').hidden)zone.ondrop(e)})
""")
    page=page.replace("projects=await api('list');", """const ids=JSON.parse(sessionStorage.getItem('liveProjects')||'[]')
 if(id&&!ids.includes(id)){ids.push(id);sessionStorage.setItem('liveProjects',JSON.stringify(ids))}
 if(!id)id=sessionStorage.getItem('liveCurrent')
 projects=ids.length?(await api('list')).filter(x=>ids.includes(x.id)):[];
 """).replace("$('duration').textContent=", "sessionStorage.setItem('liveCurrent',d.id);$('duration').textContent=")
    page=page.replace("setInterval(()=>fetch('ping').catch(()=>{}),20000)", """
let processing=false,disconnected=false
const health=document.createElement('small')
document.querySelector('.brand').append(health)
async function check(){
 try{
  const r=await fetch('health',{cache:'no-store',signal:AbortSignal.timeout(4000)})
  if(await r.text()!=='SingFlow-live-v1')throw Error()
  health.textContent='● 本机已连接'
  if(disconnected)msg('已重新连接，可以继续操作')
  disconnected=false
 }catch{
  disconnected=true;health.textContent='● 连接中断'
  msg('请双击「课堂展示.cmd」重启服务，本页会自动重连。')
 }
}
check();setInterval(check,6000)
""").replace("async function task(fn){","async function task(fn){if(processing)return;processing=true;").replace("finally{document.querySelector('main')","finally{processing=false;document.querySelector('main')").replace("if(dirty){e.preventDefault()", "if(dirty||processing){e.preventDefault()")
    page=page.replace("if(dirty||processing){e.preventDefault()","if(dirty||processing||fileInput.files.length){e.preventDefault()")
    return page

class Handler(studio.Handler):
    def route(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'):return None
        if self.command=='POST' and self.headers.get('Origin') not in (None,'http://'+self.headers['Host']):return None
        return urlsplit(self.path).path.lstrip('/')
    def end_headers(self):
        self.send_header('X-Frame-Options','SAMEORIGIN')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        super().end_headers()
    def do_GET(self):
        route=self.route()
        if route not in ('','show','health'):return super().do_GET()
        data=b'SingFlow-live-v1' if route=='health' else make_page().encode()
        self.send_response(200)
        self.send_header('Content-Type','text/plain' if route=='health' else 'text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        self.wfile.write(data)

if __name__=='__main__':
    studio.ROOT=BASE/'renders'/'live'/'workspace'
    studio.ROOT.mkdir(exist_ok=True,parents=True)
    try:
        server=studio.ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    except OSError:
        if '--open' in sys.argv:
            if running():webbrowser.open(URL,new=2)
            else:
                import ctypes
                ctypes.windll.user32.MessageBoxW(0,'本机端口 18796 正被占用，请关闭占用它的程序后重试。','清唱手记',16)
            sys.exit()
        raise
    print(URL,flush=True)
    if '--open' in sys.argv:webbrowser.open(URL,new=2)
    with server:server.serve_forever()
