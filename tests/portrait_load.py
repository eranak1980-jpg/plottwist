"""Real HTTP and bundled model. No external API calls or personal photos."""
import os,sys,tempfile,threading,time,io,base64,json,statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen,Request
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.pop('DATABASE_URL',None)
temp=tempfile.TemporaryDirectory()
os.environ.update(DATABASE_PATH=temp.name+'/test.db',MIPO_FREE_PLAY='1',MIPO_EVENTS='1')
import kyc_server as k
k.init()
k.ThreadingHTTPServer.request_queue_size=64
srv=k.ThreadingHTTPServer(('127.0.0.1',0),k.H)
threading.Thread(target=srv.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(srv.server_port)
def req(path,body=None):
    r=Request(url+path,data=json.dumps(body).encode() if body else None,headers={'Content-Type':'application/json'})
    with urlopen(r,timeout=15) as resp:return json.load(resp)
def fixture(name):
    with Image.open(k.STATIC/'mascot'/(name+'.webp')) as pic:
        pic.thumbnail((320,320))
        back=Image.new('RGB',pic.size,'white')
        pic=pic.convert('RGBA')
        back.paste(pic,mask=pic.getchannel('A'))
        out=io.BytesIO()
        back.save(out,'JPEG')
        return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()
pics=[fixture(x) for x in ['celebrate','smirk','wink','surprise']]
room=req('/api/create',dict(name='Host',event=dict(kind='team',name='Load',ai=True)))
code=room['code']
route='/api/'+code+'/'
people=[room]+[req('/api/join',dict(name='Guest '+str(i),code=code)) for i in range(23)]
def state():return req('/api/state/'+code+'?token='+room['token']+'&host='+room['host'])
start=time.monotonic()
k.mipo_avatars.load()
print('warmup',round(time.monotonic()-start,3),flush=True)
barrier=threading.Barrier(24)
def upload(i):
    barrier.wait()
    req(route+'portrait',dict(token=people[i]['token'],data_url=pics[i%4],consent=True))
start=time.monotonic()
with ThreadPoolExecutor(24) as pool:list(pool.map(upload,range(24)))
for _ in range(120):
    d=state()
    if all(p['photo_url'] for p in d['players']):break
    time.sleep(.05)
def read(p):
    if p['photo_url']:
        with urlopen(url+p['photo_url']) as raw:Image.open(raw).load()
        return time.monotonic()-start
with ThreadPoolExecutor(24) as pool:visible=list(filter(None,pool.map(read,d['players'])))
with k.cn() as c:
    rows=c.execute('SELECT elapsed,length(picture) AS size FROM lobby_avatars').fetchall()
    elapsed=[r['elapsed'] for r in rows if r['size']]
assert len(rows)==24
print('ready',len(visible),'mean_processing',round(statistics.mean(elapsed),3) if elapsed else None,'max_processing',round(max(elapsed,default=0),3),'last_loaded',round(max(visible,default=0),3))
for i in range(24,48):req('/api/join',dict(code=code,name='Extra '+str(i)))
req(route+'start',dict(host=room['host']))
d=state()
assert len(d['players'])==48 and len(d['options'])==48
req(route+'end-event',dict(host=room['host'],image_run=d['image_run'],round=0))
with k.cn() as c:assert not c.execute('SELECT player_id FROM lobby_avatars').fetchall()
print('48 seats, end, deletion OK')
srv.shutdown()

