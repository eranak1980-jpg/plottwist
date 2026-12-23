"""Opt-in lobby portraits. Originals stay in the bounded worker queue only."""
import base64, io, os, secrets, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_pool = ThreadPoolExecutor(2, thread_name_prefix='portrait')
_slots = threading.BoundedSemaphore(48)
_lock = threading.Lock()
_model = None
SIZE = 96
LIMIT = 4

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS lobby_avatars(
        player_id BIGINT PRIMARY KEY, game_id BIGINT, ticket TEXT UNIQUE,
        created DOUBLE PRECISION, picture TEXT DEFAULT '', elapsed DOUBLE PRECISION DEFAULT 0)""")
    c.execute('CREATE INDEX IF NOT EXISTS lobby_room ON lobby_avatars(game_id)')
    purge(c)

def purge(c):
    c.execute('DELETE FROM lobby_avatars WHERE created<?',(time.time()-21600,))

def load():
    global _model
    with _lock:
        if _model is None:
            import onnx, onnxruntime as rt
            graph=onnx.load(str(Path(__file__).parent/'models/u2netp.onnx'))
            for node in [*graph.graph.input,*graph.graph.output]:
                for dim in node.type.tensor_type.shape.dim[2:]:
                    dim.dim_value=SIZE
            opts=rt.SessionOptions()
            opts.intra_op_num_threads=opts.inter_op_num_threads=1
            opts.enable_cpu_mem_arena=False
            _model=rt.InferenceSession(graph.SerializeToString(),opts,providers=['CPUExecutionProvider'])
        return _model

def portrait(raw, pid):
    from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageDraw
    import numpy as np
    with Image.open(io.BytesIO(raw),formats=['JPEG']) as im:
        if max(im.size)>512:raise ValueError
        rgb=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(256,256))
    model=load()
    x=np.asarray(rgb.resize((SIZE,SIZE)),dtype=np.float32)/255
    x=(x-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
    mask=model.run([model.get_outputs()[0].name],{model.get_inputs()[0].name:x.transpose(2,0,1)[None]})[0][0,0]
    if np.ptp(mask)<0.05:raise ValueError
    mask=(mask-mask.min())/np.ptp(mask)
    if not .04<(mask>.5).mean()<.96:raise ValueError
    alpha=Image.fromarray(np.uint8(np.clip((mask-.26)*2.1,0,1)*255)).resize(rgb.size)
    base=Image.new('RGB',rgb.size,['#7140dd','#187d85','#b43870','#415fc7'][pid%4])
    draw=ImageDraw.Draw(base)
    draw.ellipse((26,26,230,230),fill=['#ffba48','#a4f2c5','#ffb3bf','#a7e5ff'][pid%4])
    for i in range(0,256,16):
        for j in range(0,256,16):draw.ellipse((i,j,i+2,j+2),fill='#fff6c4')
    base.paste('white',(0,0,256,256),alpha.filter(ImageFilter.MaxFilter(9)))
    base.paste(ImageOps.posterize(ImageEnhance.Color(rgb).enhance(1.3),5),(0,0),alpha)
    out=io.BytesIO()
    base.save(out,'JPEG',quality=86)
    return base64.b64encode(out.getvalue()).decode()

def _render(connect, ticket, raw, pid, began):
    result=''
    try:
        if time.monotonic()-began<LIMIT:result=portrait(raw,pid)
    except Exception as exc:
        print('avatar fallback',type(exc).__name__,flush=True)
    finally:
        seconds=time.monotonic()-began
        _slots.release()
    with connect() as c:
        c.execute('UPDATE lobby_avatars SET picture=?, elapsed=? WHERE ticket=?',
                  (result if seconds<LIMIT else '',seconds,ticket))

def submit(connect,game,player,data):
    if not isinstance(data,str) or len(data)>250000 or not data.startswith('data:image/jpeg;base64,'):
        return 400
    try:raw=base64.b64decode(data.split(',')[1],validate=True)
    except ValueError:return 400
    if not _slots.acquire(False):return 429
    ticket=secrets.token_urlsafe(24)
    began=time.monotonic()
    submitted=False
    try:
        with connect() as c:
            cur=c.execute("""INSERT INTO lobby_avatars(player_id,game_id,ticket,created)
              SELECT id,game_id,?,? FROM players WHERE id=? AND active=1 AND game_id=?
              AND EXISTS(SELECT 1 FROM games WHERE id=? AND status='lobby' AND image_run=?)
              ON CONFLICT DO NOTHING""",(ticket,time.time(),player,game['id'],game['id'],game['image_run']))
            if not cur.rowcount:return 409
        _pool.submit(_render,connect,ticket,raw,player,began)
        submitted=True
        return 202
    finally:
        if not submitted:_slots.release()

def state(c,gid):
    rows=c.execute("""SELECT player_id,ticket,created,elapsed,length(picture) AS size
        FROM lobby_avatars WHERE game_id=? AND created>?""",(gid,time.time()-21600)).fetchall()
    return {r['player_id']:('/portrait/'+r['ticket'] if r['size'] else
            'fallback' if r['elapsed'] or time.time()-r['created']>=LIMIT else 'pending') for r in rows}

def maintain(connect):
    try:load()
    except Exception as e:print('Avatar runtime unavailable',type(e).__name__)
    while True:
        time.sleep(60)
        try:
            with connect() as c:
                purge(c)
                c.execute('DELETE FROM event_inquiries WHERE created<?',(time.time()-90*86400,))
        except Exception as e:print('Avatar cleanup failed',type(e).__name__)

