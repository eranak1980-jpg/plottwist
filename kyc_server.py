import json,os,random,secrets,sqlite3,mimetypes,time
PREVIEW_MODE=os.getenv('IS_PULL_REQUEST','').strip().lower()=='true'
if PREVIEW_MODE:
 os.environ.pop('DATABASE_URL',None)
 os.environ.pop('DATABASE_PATH',None)
 os.environ.pop('OPENAI_API_KEY',None)
from threading import Thread,Lock,local
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from kyc_questions import GENERAL,EVERYDAY_CORE,TOPICS,SPICY,BOLD_COMEDY,SOCIAL_SPARK
from kyc_visuals import generate_many,decode_image,MODEL,warm_image_runtime
import kyc_image_jobs as image_jobs
import kyc_budget as budget
import kyc_instant as instant
import mipo_commerce as commerce
from mipo_release import free_play, portal_name, portal_card_ok
import mipo_analytics as analytics
from kyc_ai import generate_pack
from mipo_gender import gender_card
from mipo_playtest import PERSONAL_HE, personality_pack, editorial_ok, canonical_key, semantic_family, paced_candidates, PERSONAL_EN
from kyc_locales import normalize_language,direction,topic_labels,general_pack,spicy_pack,other_label,callback_copy,match_prompt,SUPPORTED_LANGUAGES,TOPIC_LABELS,ui_copy,last_resort
LEGACY_INSTANT_IMAGES=os.getenv('PLOT_LEGACY_INSTANT_IMAGES','0').strip()=='1'
BASE=Path(__file__).parent;DB=Path(os.getenv('DATABASE_PATH',BASE/('kyc-preview.db' if PREVIEW_MODE else 'kyc.db')));DATABASE_URL=os.getenv('DATABASE_URL','').strip();USE_PG=DATABASE_URL.startswith(('postgres://','postgresql://'));STATIC=BASE/'static';TOTAL=12;PRESENCE_TIMEOUT=40;ADULT_TOPICS={'אינטימיות למבוגרים','Adult / Intimacy (18+)','דייטים','Dating'};THEME_ONLY={'מה היית עושה אם…','דילמות','מביך אבל מצחיק','מי הכי…','סודות והרגלים','נוסטלגיה','טיולים וחופשות','חלומות ופנטזיות','כסף מטורף'};CHAT_REACTIONS=('❤️','😂','😭','😈');VISUAL_POOL=ThreadPoolExecutor(max_workers=1);VISUAL_TASKS=set();VISUAL_TASKS_LOCK=Lock();_DB_LOCAL=local()
def now():return datetime.now(timezone.utc).isoformat()
def retention_cleanup(c):
 """Remove personal gameplay payloads after 30 days; keep minimal room rows."""
 game_cutoff=(datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
 analytics_cutoff=(datetime.now(timezone.utc)-timedelta(days=426)).isoformat()
 old=[r['id'] for r in c.execute('SELECT id FROM games WHERE created<?',(game_cutoff,)).fetchall()]
 for gid in old:
  c.execute("UPDATE games SET answer='',event_data='',round_card='',memory='[]',custom_context='',custom_questions='[]',prize='' WHERE id=?",(gid,))
  c.execute("UPDATE players SET photo_data='',name='Player ' || id WHERE game_id=?",(gid,))
  for table in ('response_times','guesses','hero_scenes','instant_scenes','image_jobs','chat_messages','match_answers','question_feedback'):
   c.execute('DELETE FROM '+table+' WHERE game_id=?',(gid,))
 c.execute('DELETE FROM analytics_events WHERE created<?',(analytics_cutoff,))
def adult_required(ts,spice=1):return int(spice or 1)>=3 or bool(ADULT_TOPICS.intersection(set(ts or [])))
def crazygames_room(c,g):
 if g['access_kind']=='crazygames':return True
 try:
  rows=c.execute('SELECT client_id FROM players WHERE game_id=?',(g['id'],)).fetchall()
  return any(str(row['client_id'] or '').startswith('cg:') for row in rows)
 except Exception:return False
def recently_seen(p,timeout=PRESENCE_TIMEOUT):
 raw=(p['last_seen'] if 'last_seen' in p.keys() else '') or (p['joined'] if 'joined' in p.keys() else '')
 if not raw:return False
 try:
  dt=datetime.fromisoformat(str(raw).replace('Z','+00:00'));return (datetime.now(timezone.utc)-dt).total_seconds()<=timeout
 except:return False
class CompatConn:
 def __init__(self,raw,pg=False,borrowed=False):self.raw=raw;self.pg=pg;self.borrowed=borrowed
 def __enter__(self):
  if not self.borrowed:self.raw.__enter__()
  return self
 def __exit__(self,exc_type,exc,tb):
  if self.borrowed:
   # The request scope owns the transaction; nested helpers must not commit a
   # row-locking start/join/reset half way through the operation.
   if exc_type:self.raw.rollback()
   return False
  try:return self.raw.__exit__(exc_type,exc,tb)
  finally:
   # sqlite's connection context manager commits/rolls back but does not close.
   if not self.pg:self.raw.close()
 def execute(self,sql,params=()):
  if self.pg:
   if sql.startswith('INSERT OR REPLACE INTO guesses'):
    sql='INSERT INTO guesses(game_id,round_no,player_id,guess) VALUES(%s,%s,%s,%s) ON CONFLICT(game_id,round_no,player_id) DO UPDATE SET guess=EXCLUDED.guess'
   elif sql.startswith('INSERT OR REPLACE INTO hero_scenes'):
    sql='INSERT INTO hero_scenes(game_id,round_no,image_data,created) VALUES(%s,%s,%s,%s) ON CONFLICT(game_id,round_no) DO UPDATE SET image_data=EXCLUDED.image_data,created=EXCLUDED.created'
   else:sql=sql.replace('?','%s')
  return self.raw.execute(sql,params)
def cn():
 shared=getattr(_DB_LOCAL,'connection',None)
 if shared:return CompatConn(shared[0],shared[1],True)
 if USE_PG:
  import psycopg
  from psycopg.rows import dict_row
  return CompatConn(psycopg.connect(DATABASE_URL,row_factory=dict_row,connect_timeout=10),True)
 c=sqlite3.connect(DB,timeout=30);c.row_factory=sqlite3.Row;c.execute('PRAGMA busy_timeout=30000');return CompatConn(c,False)
import mipo_events, mipo_avatars
if USE_PG:
 from psycopg_pool import ConnectionPool
 from psycopg.rows import dict_row
 request_pool=ConnectionPool(DATABASE_URL,min_size=0,max_size=10,timeout=8,max_idle=60,
    kwargs={'row_factory':dict_row,'connect_timeout':6},check=ConnectionPool.check_connection)
class request_connection:
 """Reuse one physical DB connection for all small queries in an HTTP request."""
 def __enter__(self):
  if getattr(_DB_LOCAL,'connection',None):self.owner=False;return self
  self.owner=True
  if USE_PG:
   import psycopg
   from psycopg.rows import dict_row
   raw=request_pool.getconn();pg=True
  else:
   raw=sqlite3.connect(DB,timeout=30);raw.row_factory=sqlite3.Row;raw.execute('PRAGMA busy_timeout=30000');pg=False
  _DB_LOCAL.connection=(raw,pg);return self
 def __exit__(self,*_):
  if self.owner:
   raw,_pg=_DB_LOCAL.connection
   try:
    if _ and _[0]:raw.rollback()
    else:raw.commit()
   finally:
    delattr(_DB_LOCAL,'connection')
    if _pg:request_pool.putconn(raw)
    else:raw.close()
AVATARS=('😎','🦊','🐼','🦁','🐸','🦄','🐯','🐨','🤖','👽','🐙','🐧')
def init_round_features(c):
 mipo_avatars.init(c)
 mipo_events.init(c)
 c.execute("CREATE TABLE IF NOT EXISTS response_times(game_id BIGINT,image_run INTEGER,round_no INTEGER,player_id BIGINT,remaining DOUBLE PRECISION,PRIMARY KEY(game_id,image_run,round_no,player_id))")
 if c.pg:c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS event_data TEXT DEFAULT ''")
 elif 'event_data' not in {r['name'] for r in c.execute('PRAGMA table_info(games)').fetchall()}:c.execute("ALTER TABLE games ADD COLUMN event_data TEXT DEFAULT ''")
 c.execute("CREATE TABLE IF NOT EXISTS round_clocks(game_id BIGINT,image_run INTEGER,round_no INTEGER,deadline DOUBLE PRECISION,PRIMARY KEY(game_id,image_run,round_no))")
def round_deadline(g):
 if g['status']!='playing':return None
 with cn() as c:
  existing=c.execute('SELECT deadline FROM round_clocks WHERE game_id=? AND image_run=? AND round_no=?',(g['id'],g['image_run'],g['round_no'])).fetchone()
  if existing:return existing['deadline']
  c.execute('INSERT INTO round_clocks(game_id,image_run,round_no,deadline) VALUES(?,?,?,?) ON CONFLICT(game_id,image_run,round_no) DO NOTHING',(g['id'],g['image_run'],g['round_no'],time.time()+15))
  row=c.execute('SELECT deadline FROM round_clocks WHERE game_id=? AND image_run=? AND round_no=?',(g['id'],g['image_run'],g['round_no'])).fetchone()
 return row['deadline']
def capture_speed(c,g,pid,remaining=None):
 if remaining is None:
  row=c.execute('SELECT deadline FROM round_clocks WHERE game_id=? AND image_run=? AND round_no=?',(g['id'],g['image_run'],g['round_no'])).fetchone()
  remaining=row['deadline']-time.time() if row else 0
 c.execute('INSERT INTO response_times VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING',(g['id'],g['image_run'],g['round_no'],pid,max(0,min(15,remaining))))

def is_bot(p):
 return p['token'].startswith('bot.')

def bot_moves(g,ps,sub,opts):
 if not opts or not sub or g['status']!='playing':return g
 bots=[p for p in active_players(ps) if is_bot(p)]
 if not bots:return g
 deadline=round_deadline(g)
 if not deadline or deadline<=time.time():return g
 with cn() as c:
  if not USE_PG and not c.raw.in_transaction:c.execute('BEGIN IMMEDIATE')
  live=c.execute("SELECT * FROM games WHERE id=?"+(" FOR UPDATE" if USE_PG else ""),(g['id'],)).fetchone()
  if live['status']!='playing' or (live['image_run'],live['round_no'])!=(g['image_run'],g['round_no']):return g
  for bot in bots:
   pick=secrets.choice(opts)
   if bot['id']==sub['id']:
    if live['answer']:continue
    c.execute("UPDATE games SET answer=? WHERE id=?",(pick,g['id']))
    g=dict(g,answer=pick)
   else:
    if not c.execute("INSERT INTO guesses VALUES(?,?,?,?) ON CONFLICT DO NOTHING",(g['id'],g['round_no'],bot['id'],pick)).rowcount:continue
   capture_speed(c,g,bot['id'],9)
 return g

def round_expired(g):
 deadline=round_deadline(g)
 return deadline is not None and time.time()>=deadline
def round_points(g):
 tb=tie_data(g)
 if tb and int(g['round_no'])>=int(tb.get('start',9999)):return 1
 return 3 if (int(g['round_no'])+1)%5==0 else 1
def init_feedback(c):
 if getattr(c,'pg',False):c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS round_card TEXT DEFAULT ''")
 elif 'round_card' not in {r['name'] for r in c.execute('PRAGMA table_info(games)').fetchall()}:c.execute("ALTER TABLE games ADD COLUMN round_card TEXT DEFAULT ''")
 c.execute("""CREATE TABLE IF NOT EXISTS question_feedback(game_id BIGINT,image_run INTEGER,round_no INTEGER,reason TEXT,question_key TEXT,question TEXT,options TEXT,language TEXT,created TEXT,UNIQUE(game_id,image_run,round_no,reason))""")

def feedback_text(text,ps):
 # Keep useful editorial copy without keeping participants' names in reports.
 import re
 for name in sorted({str(p['name']) for p in ps},key=len,reverse=True):
  if name:text=re.sub(r'(?<!\w)'+re.escape(name)+r'(?!\w)','{player}',str(text),flags=re.I)
 return str(text)[:500]

def init():
 if USE_PG:
  with cn() as c:
   c.execute("""CREATE TABLE IF NOT EXISTS games(id BIGSERIAL PRIMARY KEY,code TEXT UNIQUE,host TEXT,status TEXT DEFAULT 'lobby',round_no INTEGER DEFAULT 0,answer TEXT DEFAULT '',memory TEXT DEFAULT '[]',topics TEXT DEFAULT '[]',custom_context TEXT DEFAULT '',spice INTEGER DEFAULT 1,custom_questions TEXT DEFAULT '[]',prize TEXT DEFAULT '',rounds INTEGER DEFAULT 12,adults_confirmed INTEGER DEFAULT 0,language TEXT DEFAULT 'en',created TEXT)""")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS adults_confirmed INTEGER DEFAULT 0")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS language TEXT DEFAULT 'he'")
   c.execute("""CREATE TABLE IF NOT EXISTS players(id BIGSERIAL PRIMARY KEY,game_id BIGINT,name TEXT,token TEXT UNIQUE,score INTEGER DEFAULT 0,joined TEXT,photo_data TEXT DEFAULT '',photo_consent INTEGER DEFAULT 0,active INTEGER DEFAULT 1,last_seen TEXT DEFAULT '',client_id TEXT DEFAULT '')""")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS adult_confirmed INTEGER DEFAULT 0")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS photo_revision INTEGER NOT NULL DEFAULT 0")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS active INTEGER DEFAULT 1")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS last_seen TEXT DEFAULT ''")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS client_id TEXT DEFAULT ''")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS gender TEXT DEFAULT 'unspecified'")
   c.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS avatar TEXT DEFAULT '😎'")
   c.execute("""CREATE TABLE IF NOT EXISTS guesses(game_id BIGINT,round_no INTEGER,player_id BIGINT,guess TEXT,UNIQUE(game_id,round_no,player_id))""")
   c.execute("""CREATE TABLE IF NOT EXISTS hero_scenes(game_id BIGINT,round_no INTEGER,image_data TEXT,created TEXT,UNIQUE(game_id,round_no))""")
   c.execute("""CREATE TABLE IF NOT EXISTS round_scores(game_id BIGINT,round_no INTEGER,created TEXT,UNIQUE(game_id,round_no))""")
   c.execute("""CREATE TABLE IF NOT EXISTS topic_votes(game_id BIGINT,player_id BIGINT,topic TEXT,UNIQUE(game_id,player_id,topic))""")
   c.execute("""CREATE TABLE IF NOT EXISTS question_history(crew_key TEXT,question_key TEXT,question TEXT,used TEXT,UNIQUE(crew_key,question_key))""")
   c.execute("""CREATE TABLE IF NOT EXISTS match_answers(game_id BIGINT,round_no INTEGER,player_id BIGINT,answer TEXT,created TEXT,UNIQUE(game_id,round_no,player_id))""")
   c.execute("""CREATE TABLE IF NOT EXISTS match_scores(game_id BIGINT,round_no INTEGER,matched INTEGER,created TEXT,UNIQUE(game_id,round_no))""")
   c.execute("""CREATE TABLE IF NOT EXISTS chat_messages(id BIGSERIAL PRIMARY KEY,game_id BIGINT,player_id BIGINT,kind TEXT,body TEXT,client_msg_id TEXT DEFAULT '',created TEXT)""")
   c.execute("CREATE INDEX IF NOT EXISTS chat_messages_game_id ON chat_messages(game_id,id)")
   c.execute("CREATE UNIQUE INDEX IF NOT EXISTS chat_messages_idempotency ON chat_messages(game_id,player_id,client_msg_id) WHERE client_msg_id<>''")
   c.execute("DELETE FROM players a USING players b WHERE a.game_id=b.game_id AND LOWER(TRIM(a.name))=LOWER(TRIM(b.name)) AND a.id>b.id")
   c.execute("CREATE UNIQUE INDEX IF NOT EXISTS players_game_name_ci ON players(game_id,LOWER(TRIM(name)))")
   c.execute("CREATE UNIQUE INDEX IF NOT EXISTS players_game_client_id ON players(game_id,client_id) WHERE client_id<>''")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS ai_images_enabled INTEGER DEFAULT 1")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS image_run INTEGER DEFAULT 0")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS tiebreak TEXT DEFAULT '{}'")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS owner_key TEXT DEFAULT ''")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS access_kind TEXT DEFAULT 'pilot'")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS entitlement_id TEXT DEFAULT ''")
   c.execute("ALTER TABLE games ADD COLUMN IF NOT EXISTS max_rounds INTEGER DEFAULT 30")
   init_round_features(c);init_feedback(c);image_jobs.init_jobs(c);instant.init(c);budget.init(c);commerce.init(c);analytics.init(c);retention_cleanup(c)
  return
 DB.parent.mkdir(parents=True,exist_ok=True)
 with cn() as c:
  c.raw.executescript("""CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY,code TEXT UNIQUE,host TEXT,status TEXT DEFAULT 'lobby',round_no INTEGER DEFAULT 0,answer TEXT DEFAULT '',memory TEXT DEFAULT '[]',topics TEXT DEFAULT '[]',custom_context TEXT DEFAULT '',spice INTEGER DEFAULT 1,custom_questions TEXT DEFAULT '[]',prize TEXT DEFAULT '',rounds INTEGER DEFAULT 12,adults_confirmed INTEGER DEFAULT 0,language TEXT DEFAULT 'en',created TEXT);CREATE TABLE IF NOT EXISTS players(id INTEGER PRIMARY KEY,game_id INTEGER,name TEXT,token TEXT UNIQUE,score INTEGER DEFAULT 0,joined TEXT,client_id TEXT DEFAULT '');CREATE TABLE IF NOT EXISTS guesses(game_id INTEGER,round_no INTEGER,player_id INTEGER,guess TEXT,UNIQUE(game_id,round_no,player_id));CREATE TABLE IF NOT EXISTS hero_scenes(game_id INTEGER,round_no INTEGER,image_data TEXT,created TEXT,UNIQUE(game_id,round_no));CREATE TABLE IF NOT EXISTS round_scores(game_id INTEGER,round_no INTEGER,created TEXT,UNIQUE(game_id,round_no));CREATE TABLE IF NOT EXISTS topic_votes(game_id INTEGER,player_id INTEGER,topic TEXT,UNIQUE(game_id,player_id,topic));CREATE TABLE IF NOT EXISTS question_history(crew_key TEXT,question_key TEXT,question TEXT,used TEXT,UNIQUE(crew_key,question_key));CREATE TABLE IF NOT EXISTS match_answers(game_id INTEGER,round_no INTEGER,player_id INTEGER,answer TEXT,created TEXT,UNIQUE(game_id,round_no,player_id));CREATE TABLE IF NOT EXISTS match_scores(game_id INTEGER,round_no INTEGER,matched INTEGER,created TEXT,UNIQUE(game_id,round_no));CREATE TABLE IF NOT EXISTS chat_messages(id INTEGER PRIMARY KEY,game_id INTEGER,player_id INTEGER,kind TEXT,body TEXT,client_msg_id TEXT DEFAULT '',created TEXT);CREATE INDEX IF NOT EXISTS chat_messages_game_id ON chat_messages(game_id,id);CREATE UNIQUE INDEX IF NOT EXISTS chat_messages_idempotency ON chat_messages(game_id,player_id,client_msg_id) WHERE client_msg_id<>'';""")
  gc={r['name'] for r in c.execute('PRAGMA table_info(games)')}
  for n,d in [('ai_images_enabled','INTEGER DEFAULT 1'),('topics',"TEXT DEFAULT '[]'"),('custom_context',"TEXT DEFAULT ''"),('spice','INTEGER DEFAULT 1'),('custom_questions',"TEXT DEFAULT '[]'"),('prize',"TEXT DEFAULT ''"),('rounds','INTEGER DEFAULT 12'),('adults_confirmed','INTEGER DEFAULT 0'),('language',"TEXT DEFAULT 'he'"),('owner_key',"TEXT DEFAULT ''"),('access_kind',"TEXT DEFAULT 'pilot'"),('entitlement_id',"TEXT DEFAULT ''"),('max_rounds','INTEGER DEFAULT 30')]:
   if n not in gc:c.execute(f'ALTER TABLE games ADD COLUMN {n} {d}')
  if 'tiebreak' not in gc:c.execute("ALTER TABLE games ADD COLUMN tiebreak TEXT DEFAULT '{}'")
  if 'image_run' not in gc:c.execute('ALTER TABLE games ADD COLUMN image_run INTEGER DEFAULT 0')
  init_round_features(c);init_feedback(c);image_jobs.init_jobs(c);instant.init(c)
  pc={r['name'] for r in c.execute('PRAGMA table_info(players)')}
  for n,d in [('adult_confirmed','INTEGER DEFAULT 0'),('photo_data',"TEXT DEFAULT ''"),('photo_consent','INTEGER DEFAULT 0'),('photo_revision','INTEGER NOT NULL DEFAULT 0'),('active','INTEGER DEFAULT 1'),('last_seen',"TEXT DEFAULT ''"),('client_id',"TEXT DEFAULT ''"),('gender',"TEXT DEFAULT 'unspecified'"),('avatar',"TEXT DEFAULT '😎'")]:
   if n not in pc:c.execute(f'ALTER TABLE players ADD COLUMN {n} {d}')
  c.execute("DELETE FROM players WHERE id NOT IN (SELECT MIN(id) FROM players GROUP BY game_id,LOWER(TRIM(name)))")
  c.execute("CREATE UNIQUE INDEX IF NOT EXISTS players_game_name_ci ON players(game_id,LOWER(TRIM(name)))")
  c.execute("CREATE UNIQUE INDEX IF NOT EXISTS players_game_client_id ON players(game_id,client_id) WHERE client_id<>''")
  budget.init(c);commerce.init(c);analytics.init(c)
  retention_cleanup(c)
def game(code):
 with cn() as c:return c.execute('SELECT * FROM games WHERE code=?',(str(code or '').upper(),)).fetchone()
def _players(c,gid,include_photos=False):
 # State and lobby polling only need photo readiness. Returning a one-byte marker
 # keeps existing boolean callers compatible without copying multi-megabyte blobs.
 photo="photo_data" if include_photos else "CASE WHEN COALESCE(photo_data,'')<>'' AND COALESCE(photo_consent,0)=1 THEN '1' ELSE '' END AS photo_data"
 cols='id,game_id,name,token,score,joined,'+photo+',photo_consent,photo_revision,active,last_seen,client_id,adult_confirmed,gender,avatar'
 return c.execute('SELECT '+cols+' FROM players WHERE game_id=? ORDER BY id',(gid,)).fetchall()
def player_photo_url(code,player):
 if not player or not player['photo_data']:return ''
 return '/api/photo/'+code+'/'+str(player['id'])+'?v='+str(player['photo_revision'])

def players(gid,include_photos=False):
 with cn() as c:return _players(c,gid,include_photos)
def game_for_token(code,token=''):
 # A valid opaque player token is canonical even if an old, rotated code is
 # someday reused by another room.
 if token:
  with cn() as c:
   g=c.execute('SELECT g.* FROM games g JOIN players p ON p.game_id=g.id WHERE p.token=?',(str(token),)).fetchone()
   if g:return g
 return game(code)
def live_players(gid):
 return [p for p in players(gid) if int(p['active'] if p['active'] is not None else 1)==1]
def normalize_gender(value):
 return value if value in ('male','female','unspecified') else 'unspecified'
def _norm_name(x):
 return ' '.join(str(x or '').strip().lower().split())
def crew_key(ps):
 import hashlib
 names=sorted(_norm_name(p['name']) for p in ps if int(p['active'] if p['active'] is not None else 1)==1)
 return hashlib.sha256('|'.join(names).encode()).hexdigest()[:24] if names else ''
_QUESTION_ALIASES=None
def _question_normalize(text,ps):
 import re
 x=str(text or '').lower()
 for n in sorted({_norm_name(p['name']) for p in ps},key=len,reverse=True):
  if n:x=re.sub(r'(?<!\w)'+re.escape(n)+r'(?!\w)','{s}',x)
 return ' '.join(re.sub(r'[^\w\u0590-\u05ff{}]+',' ',x,flags=re.UNICODE).split())
def question_key(text,ps):
 global _QUESTION_ALIASES
 x=_question_normalize(text,ps)
 if _QUESTION_ALIASES is None:
  aliases={}
  for typ,template,options in PERSONAL_HE:
   raw=_question_normalize(template,[]);identity=canonical_key(raw) or raw
   aliases[raw]=identity
   for gender in ('male','female','unspecified'):
    person={'id':1,'name':'__spotlight__','gender':gender}
    rendered,_=gender_card(template.format(s=person['name']),options,typ,person,[person])
    aliases[_question_normalize(rendered,[person])]=identity
  _QUESTION_ALIASES=aliases
 return _QUESTION_ALIASES.get(x) or canonical_key(x) or x

def round_question_key(g,ps,text):
 try:
  card=json.loads(g['round_card'] or '{}')
  if card.get('key',[None,None])[:2]==[int(g['image_run']),int(g['round_no'])] and card.get('identity'):return card['identity']
 except (ValueError,TypeError,KeyError,IndexError):pass
 return question_key(text,ps)
def past_question_keys(ps):
 ck=crew_key(ps)
 if not ck:return set()
 with cn() as c:return {r['question_key'] for r in c.execute('SELECT question_key FROM question_history WHERE crew_key=?',(ck,)).fetchall()}
def too_similar(qk,used):
 if not qk:return True
 # Catch both exact/near-exact repeats and the same underlying prompt with small wording changes.
 # This is intentionally lexical and deterministic so it works without another AI call.
 stop={'מה','מי','אם','של','עם','את','על','או','זה','הכי','כאן','היה','הייתה','היה/תה','עושה','יעשה','תעשה','יכול','יכולה','צריך','צריכה','הוא','היא','לו','לה'}
 def toks(x):
  return {w for w in str(x or '').split() if len(w)>1 and w not in stop and w not in ('{s}','{','s','}')}
 try:
  from difflib import SequenceMatcher
  a=toks(qk)
  for u in used:
   if not u:continue
   if qk==u:return True
   family=semantic_family(qk)
   if family and family==semantic_family(u):return True
   if qk.startswith('crew-choice:') or str(u).startswith('crew-choice:'):continue
   if SequenceMatcher(None,qk,u).ratio()>=0.84:return True
   b=toks(u)
   if a and b and (len(a&b)>=5 and len(a&b)/max(1,min(len(a),len(b)))>=0.58):return True
  return False
 except:return qk in used
def remember_question(ps,text,identity=None):
 ck=crew_key(ps);qk=identity or question_key(text,ps)
 if not ck or not qk:return
 with cn() as c:
  if USE_PG:c.execute('INSERT INTO question_history(crew_key,question_key,question,used) VALUES(?,?,?,?) ON CONFLICT(crew_key,question_key) DO UPDATE SET used=EXCLUDED.used',(ck,qk,str(text)[:500],now()))
  else:c.execute('INSERT OR REPLACE INTO question_history(crew_key,question_key,question,used) VALUES(?,?,?,?)',(ck,qk,str(text)[:500],now()))
def code5():
 chars='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
 while True:
  x=''.join(random.choice(chars) for _ in range(5))
  if not game(x):return x
def mem(g):
 try:
  x=json.loads(g['memory'] or '[]');return x if isinstance(x,list) else []
 except:return []
def topics(g):
 try:t=json.loads(g['topics'] or '[]')
 except:t=[]
 txt=(g['custom_context'] or '').lower();h={'גייז / LGBTQ+':['גיי','gay','להט','lgbt','הומו','queer'],'דייטים':['דייט','dating','טינדר','גריינדר','grindr','tinder'],'זוגיות':['זוג','relationship'],'חיי לילה':['מסיבה','ברים','nightlife','party'],'נסיעות':['טיול','חופשה','travel'],'אינטימיות למבוגרים':['מיניות','סקס','sex','אינטימ']}
 for tag,keys in h.items():
  if any(k in txt for k in keys) and tag not in t:t.append(tag)
 return t
def topic_vote_data(g):
 with cn() as c:rows=c.execute('SELECT topic,COUNT(*) AS n FROM topic_votes WHERE game_id=? GROUP BY topic ORDER BY n DESC,topic',(g['id'],)).fetchall()
 return {r['topic']:r['n'] for r in rows}
def effective_topics(g):
 base=topics(g);votes=topic_vote_data(g)
 for t,n in sorted(votes.items(),key=lambda x:(-x[1],x[0])):
  if t not in base:base.append(t)
 return base[:10]
def player_topic_votes(gid,pid):
 if not pid:return []
 with cn() as c:return [r['topic'] for r in c.execute('SELECT topic FROM topic_votes WHERE game_id=? AND player_id=?',(gid,pid)).fetchall()]
def custom_questions(g):
 try:
  raw=json.loads(g['custom_questions'] or '[]')
  return [(x[0],x[1],x[2]) for x in raw if isinstance(x,list) and len(x)==3]
 except:return []
def pool(g):
 lang=game_language(g);x=custom_questions(g)
 if lang=='he':
  for t in effective_topics(g):x+=TOPICS.get(t,[])
  if int(g['spice'] or 1)>=3:x+=SPICY
  x+=GENERAL
 else:
  x+=general_pack(lang)
  if int(g['spice'] or 1)>=3:x+=spicy_pack(lang)
 return x
def tie_data(g):
 try:return json.loads(g['tiebreak'] or '{}')
 except (KeyError,IndexError,TypeError,ValueError):return {}
def active_players(ps):
 return [p for p in ps if int(p['active'] if p['active'] is not None else 1)==1]
def winners(g,ps):
 ids=tie_data(g).get('contenders',[])
 eligible=[p for p in active_players(ps) if not ids or p['id'] in ids]
 if not eligible:return []
 top=max(p['score'] for p in eligible)
 return [p for p in eligible if p['score']==top]
def final_image_eligible(g,ps):
 if free_play() or g['access_kind']=='crazygames' or not g['ai_images_enabled']:return False
 ws=winners(g,ps)
 active=active_players(ps)
 return bool(ws and all(p['photo_data'] and p['photo_consent'] for p in ws) and sum(bool(p['photo_data'] and p['photo_consent']) for p in active)<=16)
def can_tiebreak(g,ps):
 ws=winners(g,ps);active=[p for p in ps if p['active']]
 return bool(g['status']=='finished' and g['access_kind']!='trial' and len(ws)>1 and len(active)>=2 and
             all(p['active'] for p in ws) and tie_data(g).get('sets',0)<3 and
             total_rounds(g)+len(active)<99)
def total_rounds(g):
 try:return int(tie_data(g).get('end') or max(6,min(30,int(g['rounds'] or 12))))
 except:return 12
def record_game_completion(c,g):
 c.execute('DELETE FROM lobby_avatars WHERE game_id=?',(g['id'],))
 if mipo_events.settings(g).get('ai'):
  c.execute("UPDATE players SET photo_data='',photo_consent=0 WHERE game_id=?",(g['id'],))
 budget.complete(c,g['id'])
 analytics.record(c,'game_completed',g['owner_key'] or g['host'],g['id'],{'access':g['access_kind']})
 if g['access_kind']=='trial':analytics.record(c,'trial_completed',g['owner_key'],g['id'])
def apply_purchase_to_room(gid,order_id,client_id):
 # Applying a verified credit is atomic and idempotent. Redirect query strings
 # never authorize a purchase, and the caller separately proves host access.
 key=commerce.owner_key(client_id)
 with cn() as c:
  if not USE_PG:c.execute('BEGIN IMMEDIATE')
  g=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(gid,)).fetchone()
  order=c.execute('SELECT * FROM commerce_orders WHERE id=? AND owner_key=?',(str(order_id),key)).fetchone()
  if not g or g['owner_key']!=key or not order:raise commerce.CommerceError('forbidden',403)
  if order['target_game_id'] and order['target_game_id']!=gid:raise commerce.CommerceError('forbidden',403)
  if order['status']!='paid':raise commerce.CommerceError('payment_not_verified',409)
  if free_play():return {'ok':True,'code':g['code'],'applied':False,'free_play':True}
  if order['product']=='extension':return {'ok':True,'code':g['code'],'applied':False}
  ent=c.execute('SELECT * FROM commerce_entitlements WHERE order_id=? AND owner_key=?',(order['id'],key)).fetchone()
  if not ent:raise commerce.CommerceError('payment_not_verified',409)
  if g['entitlement_id']==ent['id'] or (g['access_kind']=='paid' and g['status']!='finished'):
   return {'ok':True,'code':g['code'],'applied':False}
  if g['status'] not in ('lobby','playing','finished'):raise commerce.CommerceError('not_allowed',409)
  changed=c.execute('UPDATE commerce_entitlements SET games_remaining=games_remaining-1 WHERE id=? AND games_remaining>0',(ent['id'],))
  if changed.rowcount!=1:raise commerce.CommerceError('payment_required',402)
  if not free_play() and g['access_kind']!='crazygames' and os.getenv('OPENAI_API_KEY','').strip():budget.admit(c,gid,fresh=True,access_kind='paid',entitlement_id=ent['id'])
  if g['status']=='finished':
   c.execute("UPDATE games SET status='lobby',round_no=0,answer='',memory='[]',custom_questions='[]',round_card='',tiebreak='{}',image_run=image_run+1 WHERE id=?",(gid,))
   c.execute('DELETE FROM players WHERE game_id=? AND active=0',(gid,))
   c.execute('UPDATE players SET score=0,last_seen=? WHERE game_id=?',(now(),gid))
   for table in ('guesses','round_scores','match_answers','match_scores','image_jobs','hero_scenes','instant_scenes'):
    c.execute('DELETE FROM '+table+' WHERE game_id=?',(gid,))
  rounds=min(18,int(g['rounds'])) if g['access_kind']=='pending_payment' else 18
  c.execute("UPDATE games SET access_kind='paid',entitlement_id=?,max_rounds=18,rounds=? WHERE id=?",(ent['id'],rounds,gid))
  return {'ok':True,'code':g['code'],'applied':True}

def game_language(g):
 try:return normalize_language(g['language'])
 except:return 'en'
def localized_smart_callback(g,ps,rn):
 m=[e for e in mem(g) if e.get('answer') and e.get('answer')!='SKIPPED'];total=total_rounds(g);marks=sorted(set([max(4,total//3),max(6,(total*2)//3),max(7,total-2)]))
 if rn not in marks or len(m)<3:return None
 names=[p['name'] for p in ps]
 room=[e for e in reversed(m) if e.get('answer') in names and e.get('answer')!=e.get('subject')]
 if room:
  e=room[0];sub=next((p for p in ps if p['name']==e.get('subject')),None)
  if sub:
   cb=callback_copy(game_language(g),'friend',sub['name'],friend=e.get('answer'));return (*cb,sub) if cb else None
 e=next((x for x in reversed(m) if x.get('subject')),None)
 if e:
  sub=next((p for p in ps if p['name']==e.get('subject')),None)
  if sub:
   cb=callback_copy(game_language(g),'old',sub['name'],old=e.get('answer',''));return (*cb,sub) if cb else None
 return None
def localized_duo_callback(g,ps,rn):
 m=[e for e in mem(g) if e.get('answer') and e.get('answer')!='SKIPPED']
 if len(ps)!=2 or rn<4 or rn not in (4,6,9,12,15,18,21,24,27) or len(m)<3:return None
 sub=ps[rn%2];mine=next((e for e in reversed(m) if e.get('subject')==sub['name']),None)
 if not mine:return None
 cb=callback_copy(game_language(g),'duo',sub['name'],old=mine.get('answer',''));return (*cb,sub) if cb else None
def novel_callback(cb,g,ps):
 """Allow callbacks to quote old answers while preventing callback-to-callback repeats."""
 if not cb:return None
 # A callback deliberately reuses earlier context, so comparing it with every
 # ordinary question rejects the useful callback itself. Compare it only with
 # callbacks already shown to this crew, including earlier games.
 used={e.get('question_key') or question_key(e.get('question',''),ps) for e in mem(g) if 'callback' in str(e.get('type',''))}
 used|={key for key in past_question_keys(ps) if 'plot twist' in key}
 return None if too_similar(question_key(cb[1],ps),used) else cb
def _callback_source_text(entry):
 """Return compact prior context so a callback is understandable on its own."""
 if 'callback' in str(entry.get('type','')):return None
 question=' '.join(str(entry.get('question') or '').split()).strip()
 answer=' '.join(str(entry.get('answer') or '').split()).strip()
 if not question or not answer or answer=='SKIPPED':return None
 # Callback cards must stay readable on a phone and must not quote malformed data.
 if len(question)>220 or len(answer)>90:return None
 return question,answer
def meaningful_callback(g,ps,rn,duo=False):
 """Build a new social decision from a real earlier choice, never a replay."""
 if game_language(g)!='he' or tie_data(g):return None
 total=total_rounds(g)
 marks=([max(4,total//2)] if total<=8 else [max(4,total//3),max(7,2*total//3)] if total<=12 else [max(4,total//4),max(8,total//2),max(12,3*total//4)])
 if rn not in marks:return None
 history=mem(g)
 if len(history)<3:return None
 used_sources={e.get('callback_source_round') for e in history if e.get('callback_source_round') is not None}
 # The source must give the sequel a specific consequence. Other prior
 # answers are deliberately ignored; generic callbacks were the complaint.
 for e in reversed(history):
  source=_callback_source_text(e)
  if not source or e.get('round') in used_sources:continue
  sub=next((p for p in ps if p['name']==e.get('subject')),None)
  if not sub:continue
  question,answer=source;q=question.lower();name=sub['name']
  if any('callback' in str(prior.get('type','')) and name in str(prior.get('question','')) and answer in str(prior.get('question','')) for prior in history):continue
  friend=answer if answer in [p['name'] for p in ps if p['id']!=sub['id']] else None
  if friend and ('שני מושבים' in q or 'רכב ספורט' in q):
   text=f'⚡ קודם {name} בחר/ה לקחת את {friend} ראשון/ה ברכב החדש. {friend} מעלה תמונה וכותב/ת: “הרכב שלנו!” איך {name} מגיב/ה?'
   options=['זורם/ת עם הבדיחה','מגיב/ה: “שלי, בעצם”','מעלה תמונה לבד עם הרכב','מבקש/ת למחוק את הכיתוב']
  elif friend and ('רפסודה' in q or 'כרישים' in q):
   text=f'⚡ קודם {name} משך/ה את {friend} ראשון/ה מהמים אל הרפסודה. על החוף {friend} מספר/ת לכולם שהוא/היא הציל/ה את {name}. מה התגובה?'
   options=['נותן/ת לו/לה את הקרדיט','מתקן/ת את הסיפור מול כולם','צוחק/ת ושואל/ת מי הבא בתור','מבקש/ת ממנו/ה לספר שוב']
  elif friend and ('כרטיס זוגי' in q or 'הופעה' in q):
   text=f'⚡ קודם {name} הזמין/ה את {friend} להופעה. {friend} רוצה למכור את הכרטיס שלו/ה ברווח ולהשאיר את {name} לבד. מה {name} עושה?'
   options=['הולך/ת לבד ונהנה/ית','מבקש/ת לבחור אורח/ת אחר/ת','מציע/ה להתחלק ברווח','מנסה לשכנע אותו/ה לבוא']
  elif friend and ('חופשה' in q or 'טיול' in q):
   text=f'⚡ קודם {name} בחר/ה את {friend} לחופשה. ביום הראשון {friend} רוצה להישאר במלון ו־{name} רוצה לצאת. מה {name} מציע/ה?'
   options=['יוצא/ת לבד','נשאר/ת עם החבר/ה','קובע/ת להיפגש בערב','משכנע/ת לעשר דקות בחוץ']
  elif 'תמונה לא מחמיאה' in q and answer in ('צוחק/ת ומגיב/ה','שולח/ת תמונה גרועה יותר','מתעלם/ת'):
   text=f'⚡ קודם {name} בחר/ה להגיב לתמונה הלא מחמיאה ב־“{answer}”. עכשיו מישהו שולח אותה לקבוצת המשפחה. מה עושים?'
   options=['מבקש/ת שימחקו','מעלה תמונה טובה לפיצוי','צוחק/ת עם המשפחה','שואל/ת מי שלח אותה']
  elif 'חשבון משותף' in q and answer in ('מתחלקים שווה','מחכה שמישהו יעלה את זה'):
   text=f'⚡ קודם {name} בחר/ה: “{answer}” בחשבון המסעדה. אחר כך חבר/ה שולח/ת לו/לה בקשה להחזיר כסף. מה התגובה?'
   options=['משלם/ת בלי ויכוח','מבקש/ת לחשב מחדש','שולח/ת צילום של החשבון','מציע/ה לשלם בפעם הבאה']
  else:continue
  cb=('duo_callback' if duo else 'callback',text,options,sub)
  if novel_callback(cb,g,ps):return cb
 return None
def smart_callback(g,ps,rn):
 return meaningful_callback(g,ps,rn)
def interactive_match_data(g,typ,text,sub):
 if tie_data(g) or 'callback' not in str(typ) or not sub:return None
 ps=players(g['id']);active=[p for p in ps if int(p['active'] if p['active'] is not None else 1)==1];by_name={p['name']:p for p in active}
 prior=next((e for e in reversed(mem(g)) if e.get('subject')==sub['name'] and e.get('answer') in by_name and e.get('answer')!=sub['name']),None)
 partner=by_name.get(prior.get('answer')) if prior else None
 # Duo has no "who in the room" answers, so the other player is automatically the Match partner.
 if not partner and len(active)==2:
  partner=next((p for p in active if p['id']!=sub['id']),None)
 if not partner or int(sub['active'] if sub['active'] is not None else 1)!=1:return None
 lang=game_language(g)
 # Pick a different secret prompt for each callback in the same game.  These
 # prompts are not regular questions, so they need their own repeat guard.
 prompt_index=sum(1 for e in mem(g) if 'callback' in str(e.get('type','')))
 if lang!='he':
  a,b=sub['name'],partner['name']
  extra={
   'en':[f'🍿 {a} and {b}: secretly type one snack you would both choose for tonight. Same answer = +1 point each.',f'📵 {a} and {b}: secretly type one thing you would do together on a day without phones. Same answer = +1 point each.'],
   'es':[f'🍿 {a} y {b}: escriban en secreto un snack que elegirían para esta noche. Misma respuesta = +1 punto para cada uno.',f'📵 {a} y {b}: escriban en secreto algo que harían juntos un día sin teléfonos. Misma respuesta = +1 punto para cada uno.'],
   'pt-BR':[f'🍿 {a} e {b}: escrevam em segredo um lanche que escolheriam para hoje. Mesma resposta = +1 ponto para cada um.',f'📵 {a} e {b}: escrevam em segredo algo que fariam juntos num dia sem celular. Mesma resposta = +1 ponto para cada um.'],
   'fr':[f'🍿 {a} et {b} : écrivez en secret un snack que vous choisiriez ce soir. Même réponse = +1 point chacun.',f'📵 {a} et {b} : écrivez en secret une activité à faire ensemble sans téléphone. Même réponse = +1 point chacun.'],
   'ja':[f'🍿 {a}と{b}：今夜2人で選ぶおやつを1つ、秘密で書いてください。同じ答えなら2人に1点。',f'📵 {a}と{b}：スマホなしの日に2人でしたいことを1つ、秘密で書いてください。同じ答えなら2人に1点。']
  }
  prompts=[match_prompt(lang,a,b)]+extra.get(lang,extra['en']);prompt=prompts[prompt_index%len(prompts)]
  return {'prompt':prompt,'player_ids':[sub['id'],partner['id']],'names':[a,b]}
 q=(text or '').lower()
 if any(k in q for k in ['טיול','טיסה','הרפתקה','חופשה','יעד']):
  prompts=[
   f'✈️ {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד יעד אחד שהייתם טסים אליו מחר. אם כתבתם אותו יעד — נקודה לשניכם.',
   f'🧳 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד דבר אחד שחייב להיכנס למזוודה המשותפת. אותה תשובה — נקודה לשניכם.',
   f'🏖️ {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד את הדבר הראשון שהייתם עושים בחופשה בלי תוכנית. אותה תשובה — נקודה לשניכם.'
  ];prompt=prompts[prompt_index%len(prompts)]
 elif any(k in q for k in ['דייט','קראש','היכרויות']):
  prompts=[
   f'😈 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד מקום אחד לדייט ספונטני. אם יצאתם על אותו רעיון — נקודה לשניכם.',
   f'💬 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד משפט פתיחה אחד שבאמת היה מצחיק את שניכם. אותה תשובה — נקודה לשניכם.',
   f'🍹 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד מה מזמינים קודם בדייט בלי תוכנית. אותה תשובה — נקודה לשניכם.'
  ];prompt=prompts[prompt_index%len(prompts)]
 elif any(k in q for k in ['50,000','כסף','תקציב','מיליון']):
  prompts=[
   f'💸 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד דבר אחד שהייתם מבזבזים עליו את הכסף. אותה תשובה — נקודה לשניכם.',
   f'🎁 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד מתנה מוגזמת אחת שהייתם קונים לקבוצה. אותה תשובה — נקודה לשניכם.',
   f'🎉 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד חוויה אחת ששווה לבזבז עליה הכול. אותה תשובה — נקודה לשניכם.'
  ];prompt=prompts[prompt_index%len(prompts)]
 elif any(k in q for k in ['משפחה','חג','ארוחה']):
  prompts=[
   f'🏠 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד פעילות אחת שהייתם בוחרים ליום משפחתי מושלם. אותה תשובה — נקודה לשניכם.',
   f'🍽️ {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד מאכל אחד שחייב להיות בארוחה משפחתית. אותה תשובה — נקודה לשניכם.',
   f'🎲 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד משחק אחד שהמשפחה באמת תסכים לשחק. אותה תשובה — נקודה לשניכם.'
  ];prompt=prompts[prompt_index%len(prompts)]
 else:
  prompts=[
   f'⚡ {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד דבר אחד שהייתם בוחרים לעשות יחד בסופ״ש חופשי. אותה תשובה — נקודה לשניכם.',
   f'🍿 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד בילוי אחד שמתאים לשניכם הערב. אותה תשובה — נקודה לשניכם.',
   f'😂 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד דבר אחד שתמיד מצחיק את שניכם. אותה תשובה — נקודה לשניכם.',
   f'📵 {sub["name"]} ו־{partner["name"]}: כל אחד כותב בסוד פעילות אחת שהייתם בוחרים ליום בלי טלפונים. אותה תשובה — נקודה לשניכם.'
  ];prompt=prompts[prompt_index%len(prompts)]
 return {'prompt':prompt,'player_ids':[sub['id'],partner['id']],'names':[sub['name'],partner['name']]}
def interactive_prompt(g,typ,text,answer,sub):
 d=interactive_match_data(g,typ,text,sub)
 return d['prompt'] if d else ''
def match_key(x):
 import re
 return re.sub(r'[^\w\u0590-\u05ff]+','',str(x or '').strip().lower(),flags=re.UNICODE)
def match_equal(a,b):
 ka,kb=match_key(a),match_key(b)
 if not ka or not kb:return False
 if ka==kb:return True
 try:
  from difflib import SequenceMatcher
  return SequenceMatcher(None,ka,kb).ratio()>=0.9
 except:return False
def duo_callback(g,ps,rn):
 return meaningful_callback(g,ps,rn,duo=True) if len(ps)==2 else None
def relationship_summary(g,ps):
 if g['status']!='finished':return []
 by_name={p['name']:p for p in ps};pairs={}
 history={e.get('round'):e for e in mem(g) if e.get('answer') and e.get('answer')!='SKIPPED'}
 with cn() as c:rows=c.execute('SELECT round_no,player_id,guess FROM guesses WHERE game_id=?',(g['id'],)).fetchall()
 for row in rows:
  entry=history.get(row['round_no']);subject=by_name.get(entry.get('subject')) if entry else None
  if not subject or row['player_id']==subject['id']:continue
  key=(row['player_id'],subject['id']);stat=pairs.setdefault(key,{'guesser_id':key[0],'subject_id':key[1],'correct':0,'attempts':0})
  stat['attempts']+=1;stat['correct']+=int(row['player_id'] in entry['correct_guesser_ids'] if 'correct_guesser_ids' in entry else row['guess']==entry['answer'])
 return sorted(pairs.values(),key=lambda x:(-x['correct']/x['attempts'],-x['attempts'],x['guesser_id'],x['subject_id']))

def round_insights(g):
 if g['status']!='finished':return []
 with cn() as c:rows=c.execute('SELECT round_no,player_id FROM guesses WHERE game_id=?',(g['id'],)).fetchall()
 counts={}
 for row in rows:counts[row['round_no']]=counts.get(row['round_no'],0)+1
 result=[]
 for entry in mem(g):
  attempts=counts.get(entry.get('round'),0)
  if not attempts or entry.get('answer') in ('',None,'SKIPPED') or 'correct_guesser_ids' not in entry:continue
  correct=len(entry['correct_guesser_ids'])
  if correct<attempts:result.append({'round':entry['round'],'subject':entry.get('subject',''),'question':entry.get('question',''),'answer':entry['answer'],'correct':correct,'attempts':attempts})
 return sorted(result,key=lambda x:(x['correct']/x['attempts'],-x['attempts'],x['round']))[:3]

def qdata(g,ps):
 # Membership changes must not change a card that players have already seen.
 try:card=json.loads(g['round_card'] or '{}')
 except (KeyError,IndexError,ValueError,TypeError):card={}
 key=[int(g['image_run']),int(g['round_no']),str(g['memory']),str(g['custom_questions'])]
 if card.get('key')==key:
  sub=next((p for p in ps if p['id']==card['subject']),None)
  if sub:return card['type'],card['text'],card['options'],sub
 typ,text,opts,sub=build_qdata(g,ps)
 identity=question_key(text,ps)
 if typ!='event' and sub and game_language(g)=='he':text,opts=gender_card(text,opts,typ,sub,ps)
 if sub and g['status']=='playing':
  card=dict(key=key,subject=sub['id'],type=typ,text=text,options=opts,identity=identity)
  with cn() as c:
   # CAS: a slow poll must not overwrite a later round or a room reset.
   c.execute("UPDATE games SET round_card=? WHERE id=? AND image_run=? AND round_no=? AND memory=?",(json.dumps(card,ensure_ascii=False),g['id'],g['image_run'],g['round_no'],g['memory']))
 return typ,text,opts,sub

def build_qdata(g,ps):
 # Removed/disconnected players stay in the room history, but must never be
 # selected as a future subject or answer option. Otherwise the room eventually
 # waits forever for a secret answer that the removed player cannot submit.
 ps=active_players(ps)
 rn=int(g['round_no']);tb=tie_data(g);order=tb.get('order',[])
 sub=next((p for p in ps if p['id']==order[(rn-tb['start'])%len(order)]),None) if order else (ps[rn%len(ps)] if ps else None)
 if not sub:sub=ps[rn%len(ps)] if ps else None
 lang=game_language(g)
 event=mipo_events.settings(g)
 if event and not tb and sub and g['status']=='playing':
  card=mipo_events.card(event,ps,rn,lang=='he')
  if card:return 'event',*card,sub
 used={e.get('question_key') or question_key(e.get('question',''),ps) for e in mem(g)}|past_question_keys(ps)
 seed=sum(ord(ch) for ch in str(g['code']))+rn*7
 if g['access_kind']=='crazygames':
  pool=(EVERYDAY_CORE+PERSONAL_HE) if lang=='he' else (PERSONAL_EN+general_pack(lang) if lang=='en' else general_pack(lang))
  safe=[q for q in pool if portal_card_ok(q) and editorial_ok(q,lang) and (len(ps)>2 or q[0]!='room')]
  for typ,text,opts in paced_candidates(safe,rn,total_rounds(g),mem(g),seed//7):
   formatted=text.format(s=sub['name'])
   if not too_similar(question_key(formatted,ps),used):return typ,formatted,[p['name'] for p in ps if p['id']!=sub['id']] if typ=='room' else list(opts),sub
  typ,text,opts=safe[seed%len(safe)]
  return typ,text.format(s=sub['name']),[p['name'] for p in ps if p['id']!=sub['id']] if typ=='room' else list(opts),sub
 if len(ps)>=2 and sub and not tb and rn%3==2:
  traits=personality_pack(lang,len(ps)>2)
  for typ,text,opts in paced_candidates(traits,rn,total_rounds(g),mem(g),seed//7):
   formatted=text.format(s=sub['name'])
   if not too_similar(question_key(formatted,ps),used):
    return typ,formatted,[p['name'] for p in ps if p['id']!=sub['id']] if typ=='room' else opts,sub
 if lang=='he' and not tb and g['access_kind']!='crazygames':
  cb=duo_callback(g,ps,rn) if len(ps)==2 else smart_callback(g,ps,rn)
  if cb:return cb
 selected=effective_topics(g);tailored=custom_questions(g)
 from mipo_content import opening_pack
 opening=opening_pack(lang,g['custom_context'],selected) if rn<2 and not tb and int(g['spice'] or 1)<3 else []
 if lang=='he':
  focused=[]
  for t in selected:focused+=TOPICS.get(t,[])
  def grounded(text):
   # Retire the remaining sketch-comedy fallbacks from live selection. The
   # question should be funny because of a recognizable social moment, not a
   # robot, celebrity, magic object or impossible stunt.
   bad=('כתם על החולצה','משאלה קטנה','חוק אחד שלא יחול','רובוט','מלפפון','מיליון','תוכי','קריין','גביע עובד','תפקיד קטן בסרט','פנקייק נחת','אדם מפורסם','כרטיס אשראי בלי הגבלה','דלת בבית שמובילה','שש פיצות','ורוד וזוהר','שלוש דקות למלא עגלה','יום אחד שבו אף החלטה','כפתור שמאפשר לחזור שעה','מוזיקת כניסה של נבל')
   return not any(word in str(text) for word in bad)
  focused=[q for q in focused if grounded(q[1]) and editorial_ok(q,lang)]
  if int(g['spice'] or 1)==2:
   broad=not selected or any(t in THEME_ONLY for t in selected)
   comic=[('know',text,opts) for topic,text,opts in BOLD_COMEDY if grounded(text) and (broad or topic in selected) and (topic not in ADULT_TOPICS or topic in selected)]
   if comic:focused=comic+focused
  if int(g['spice'] or 1)>=3:focused+=SPICY
  # Ground every game in recognizable daily moments. Topic packs add flavor,
  # but a narrow topic must not force the fallback into abstract or cartoonish
  # prompts when the curated everyday pack is available.
  themed=len(selected)==1 and selected[0] in THEME_ONLY
  general=[q for q in PERSONAL_HE+GENERAL if grounded(q[1]) and editorial_ok(q,lang)]
  base=tailored+PERSONAL_HE+focused
 else:
  native=general_pack(lang);spicy=spicy_pack(lang) if int(g['spice'] or 1)>=3 else []
  base=tailored+spicy+(PERSONAL_EN if lang=='en' else [])+native
 if len(ps)==2:
  base=[q for q in base if q[0]!='room' and len(q[2])>=3]
  if not base:base=[q for q in (GENERAL if lang=='he' else general_pack(lang)) if q[0]=='know']
 if lang=='he' and int(g['spice'] or 1)==2 and comic:
  preferred=[q for q in tailored+comic+PERSONAL_HE if len(ps)!=2 or q[0]!='room']
  if any(not too_similar(question_key(q[1].format(s=sub['name']),ps),used) for q in preferred):base=preferred
 base=[q for q in base if editorial_ok(q,lang)]
 chosen=None
 if opening:base=[q for q in opening if editorial_ok(q,lang)]+base
 for typ,text,opts in paced_candidates(base,rn,total_rounds(g),mem(g),seed):
  formatted=text.format(s=sub['name'])
  if not too_similar(question_key(formatted,ps),used):chosen=(typ,formatted,opts);break
 if chosen is None:
  fallback=[q for q in (general if lang=='he' else general_pack(lang)) if not (len(ps)==2 and q[0]=='room')]
  for q in fallback:
   typ,text,opts=q;formatted=text.format(s=sub['name'])
   if not too_similar(question_key(formatted,ps),used):chosen=(typ,formatted,opts);break
 if chosen is None:
  # Last-resort copy stays in the room language too.
  typ='know';formatted,opts=last_resort(lang,sub['name'],rn)
 else:typ,formatted,opts=chosen
 if typ=='room':opts=[p['name'] for p in ps if p['id']!=sub['id']]
 elif typ=='know':
  opts=[o for o in opts if str(o).strip().removeprefix('✏️').strip().casefold()!=other_label(lang).removeprefix('✏️').strip().casefold()]
  if str(g['answer']).startswith('OTHER::'):opts=list(opts)+[other_label(lang)]
 return typ,formatted,list(opts),sub
def _clean_pack(pack,language='en'):
 clean=[];seen=set()
 for q in pack or []:
  if not editorial_ok(q,language):continue
  key=str(q[1]).strip().lower()
  if key and key not in seen:seen.add(key);clean.append(q)
 return clean
def prepare_pack_async(gid,ts,ctx,spice,language='en'):
 if free_play():return
 with cn() as c:
  g=c.execute('SELECT access_kind FROM games WHERE id=?',(gid,)).fetchone()
  if g and g['access_kind']=='crazygames':return
 try:
  with budget.scope(cn,gid,'questions'):
   pack=_clean_pack(generate_pack(ts,ctx,spice,normalize_language(language)),normalize_language(language))
  if not pack:return
  with cn() as c:
   g=c.execute('SELECT status FROM games WHERE id=?',(gid,)).fetchone()
   if g and g['status']=='lobby':c.execute('UPDATE games SET custom_questions=? WHERE id=?',(json.dumps(pack,ensure_ascii=False),gid))
 except Exception as e:print('async pack failed',type(e).__name__,str(e)[:200],flush=True)
def hero_round(rn,total):
 # AI Reveal is a core game mechanic: create one on every round when the spotlight player supplied a photo.
 return 0 <= int(rn) < int(total)
def image_url(g,rn):
 return '/api/hero-image/'+g['code']+'/'+str(rn)+'?run='+str(g['image_run'])
def image_payload(g,ps,final=False):
 if free_play() or g['access_kind']=='crazygames' or not g['ai_images_enabled']:return None
 if final:
  ws=winners(g,ps)
  if not final_image_eligible(g,ps):return None
  winner_ids={p['id'] for p in ws}
  available=ws+[p for p in active_players(ps) if p['id'] not in winner_ids and p['photo_data'] and p['photo_consent']]
  prize=g['prize'] or 'bragging rights'
  names=[p['name'] for p in ws]
  return dict(items=[(p['name'],p['photo_data']) for p in available],
   question='Final cinematic ensemble winner poster. Prize: '+prize,
   answer=('Joint winners: ' if len(ws)>1 else 'Winner: ')+', '.join(names)+'. Prize for EACH winner: '+prize,
   focus=names[0],winners=names,selected='',final=True)
 typ,text,opts,sub=qdata(g,ps)
 if not sub or not sub['photo_data'] or not sub['photo_consent']:return None
 answer=str(g['answer']);answer=answer[7:] if answer.startswith('OTHER::') else answer
 # Exact selection, or an unambiguous whole-name mention in a free answer.
 import re
 related=[p for p in ps if p['id']!=sub['id'] and
          (p['name']==answer or re.search(r'(?<!\w)'+re.escape(p['name'])+r'(?!\w)',answer,re.I))]
 selected=related[0] if len(related)==1 else None
 cast=[sub]+([selected] if selected and selected['photo_data'] and selected['photo_consent'] else [])
 return dict(items=[(p['name'],p['photo_data']) for p in cast],question=text,answer=answer,
             focus=sub['name'],selected=selected['name'] if selected else '')
def prepare_hero_async(gid,rn,expected_run=None):
 # Reserve and snapshot quickly; only the durable worker performs the slow API call.
 with cn() as c:g=c.execute('SELECT * FROM games WHERE id=?',(gid,)).fetchone()
 if free_play() or (g and (g['access_kind']=='crazygames' or not g['ai_images_enabled'])):return 'disabled'
 if not g or (expected_run is not None and int(g['image_run'])!=int(expected_run)):return 'stale'
 final=int(rn)==99
 if final:
  if g['status']!='finished':return 'not_ready'
 elif g['status']!='playing' or int(g['round_no'])!=int(rn) or not g['answer']:return 'not_ready'
 ps=[dict(p) for p in players(gid)]
 if not final:
  _,_,_,spotlight=qdata(g,ps)
  if not spotlight:return 'not_ready'
  answer=str(g['answer'])
  import re
  selected_ids={p['id'] for p in ps if p['id']==spotlight['id'] or re.search(r'(?<!\w)'+re.escape(p['name'])+r'(?!\w)',answer,re.I)}
 else:selected_ids={p['id'] for p in ps if p['photo_data'] and p['photo_consent']}
 with cn() as c:
  for p in ps:
   p['photo_data']=c.execute('SELECT photo_data FROM players WHERE id=?',(p['id'],)).fetchone()['photo_data'] if p['id'] in selected_ids and p['photo_consent'] else ''
 if not final:
  # Start generation as soon as the spotlight player's secret answer exists.
  # Image generation takes tens of seconds, so waiting for every prediction means
  # the Reveal is usually over before the image is ready. Guesses are not needed
  # to build the visual payload and remain private from the image prompt.
  _,_,_,sub=qdata(g,ps)
  if not sub:return 'not_ready'
 payload=image_payload(g,ps,final)
 if not payload:return 'no_photo'
 # The current UI shows only completed AI images. Legacy collages also take a
 # game-row lock while composing, delaying later image jobs and game actions.
 # Keep them opt-in for older clients instead of doing invisible work every round.
 result=image_jobs.queue(cn,g,int(rn),payload,generate_many) if os.getenv('OPENAI_API_KEY','').strip() else 'unavailable'
 if LEGACY_INSTANT_IMAGES:
  try:instant.prepare(cn,g,int(rn),payload,ps)
  except Exception as e:print('instant visual failed',type(e).__name__,flush=True)
 return result
def _visual_worker(gid,rn,run,key):
 try:prepare_hero_async(gid,rn,run)
 except Exception as e:print('image scheduling failed',type(e).__name__,flush=True)
 finally:
  with VISUAL_TASKS_LOCK:VISUAL_TASKS.discard(key)
def schedule_image_after_action(gid):
 if free_play():return
 # Game actions must return immediately. Instant composition and Full AI queueing
 # run off the request thread so a slow image path can never block Join/Guess/State.
 try:
  with cn() as c:g=c.execute('SELECT status,round_no,image_run FROM games WHERE id=?',(gid,)).fetchone()
  if not g:return
  rn=99 if g['status']=='finished' else int(g['round_no']);run=int(g['image_run']);key=(int(gid),run,rn)
  with VISUAL_TASKS_LOCK:
   if key in VISUAL_TASKS:return
   VISUAL_TASKS.add(key)
  VISUAL_POOL.submit(_visual_worker,gid,rn,run,key)
 except Exception as e:print('image scheduling submit failed',type(e).__name__,flush=True)
def _portrait_worker(pid,data):
 try:
  with cn() as c:instant.save_portrait(c,pid,data)
 except Exception as e:print('portrait preprocess failed',type(e).__name__,flush=True)
def ensure_round_score(g,ps,guessed,sub=None):
 active=active_players(ps)
 if sub is None:
  _,_,_,sub=qdata(g,active)
 active_guessers=[p for p in active if not sub or p['id']!=sub['id']]
 if not g['answer'] or (not round_expired(g) and len([p for p in active_guessers if p['id'] in guessed])<len(active_guessers)):return False
 with cn() as c:
  if USE_PG:
   claimed=c.execute('INSERT INTO round_scores(game_id,round_no,created) VALUES(?,?,?) ON CONFLICT(game_id,round_no) DO NOTHING RETURNING round_no',(g['id'],g['round_no'],now())).fetchone()
   if not claimed:return False
  else:
   cur=c.execute('INSERT OR IGNORE INTO round_scores(game_id,round_no,created) VALUES(?,?,?)',(g['id'],g['round_no'],now()))
   if getattr(cur,'rowcount',0)!=1:return False
  actual=(other_label(game_language(g)) if str(g['answer']).startswith('OTHER::') else g['answer'])
  for pid,guess in guessed.items():
   if pid in {p['id'] for p in active_guessers} and guess==actual:c.execute('UPDATE players SET score=score+? WHERE id=?',(round_points(g),pid))
 return True
def decode_data_url(data):
 try:
  import base64
  head,payload=str(data).split(',',1)
  mime=head.split(';')[0].split(':',1)[1]
  return mime,base64.b64decode(payload)
 except:return None,None
class H(BaseHTTPRequestHandler):
 def J(self,x,s=200,cookie=None):
  b=json.dumps(x,ensure_ascii=False).encode();self.send_response(s);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(b)
 def B(self):
  try:return json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))) or b'{}')
  except:return {}
 def F(self,p):
  try:b=p.read_bytes()
  except:return self.send_error(404)
  if p.name=='kyc.html':b=b.replace(b'<head>',('<head><script>window.MIPO_CONFIG='+json.dumps({'freePlay':free_play(),**({'events':True} if free_play() and mipo_events.enabled() else {})})+';</script>').encode(),1)
  self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(str(p))[0] or 'text/plain');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if urlparse(self.path).path.startswith('/api/'):
   with request_connection():return self.get_impl()
  return self.get_impl()
 def get_impl(self):
  u=urlparse(self.path);p=u.path
  if p=='/health':return self.J({'free_play':free_play(),'release_version':'free-portal-v1','ok':True,'game':'know-your-crew-visuals','image_pipeline':'ai-prefetch-v2','release':'first-game-v1','image_model':MODEL,'storage':'postgres' if USE_PG else 'sqlite-ephemeral','ai_images':bool(not free_play() and os.getenv('OPENAI_API_KEY','').strip())})
  if p=='/api/pricing':
   try:return self.J(commerce.quote(int(parse_qs(u.query).get('rounds',['18'])[0]),int(parse_qs(u.query).get('games',['1'])[0])))
   except (ValueError,TypeError):return self.J({'error':'invalid_quote'},400)
  if p=='/api/access':
   with cn() as c:return self.J(commerce.available(c,parse_qs(u.query).get('client_id',[''])[0]))
  if p.startswith('/api/order/'):
   try:
    with cn() as c:return self.J(commerce.order_status(c,p.rsplit('/',1)[-1],parse_qs(u.query).get('client_id',[''])[0]))
   except commerce.CommerceError as e:return self.J({'error':e.code},e.status)
  if p.startswith('/api/costs/'):
   g=game(p.rsplit('/',1)[-1]);host=parse_qs(u.query).get('host',[''])[0]
   if not g or not host or not secrets.compare_digest(host,g['host']):return self.J({'error':'forbidden'},403)
   with cn() as c:return self.J(budget.report(c,g['id']))
  if p=='/crazygames':
   self.send_response(302);self.send_header('Location','/?cg=1');self.send_header('Content-Length','0');self.end_headers();return
  if free_play() and (p=='/pricing' or p=='/checkout' or p.startswith('/checkout/')):return self.F(STATIC/'landing.html')
  if p=='/pricing':return self.F(STATIC/'pricing.html')
  if p=='/play-mipo':return self.F(STATIC/'landing.html')
  if p=='/checkout' or p.startswith('/checkout/'):return self.F(STATIC/'checkout.html')
  if p=='/privacy':return self.F(STATIC/'privacy.html')
  if p.startswith('/portrait/'):
   import base64
   with cn() as c:
    row=c.execute('SELECT picture FROM lobby_avatars WHERE ticket=? AND created>?',(p.split('/')[-1],time.time()-21600)).fetchone()
   if not row or not row['picture']:return self.send_error(404)
   b=base64.b64decode(row['picture'])
   self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Cache-Control','private, no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();return self.wfile.write(b)
  if p=='/events':return self.F(STATIC/'events.html')
  if p.startswith('/event-logo/'):
   room=game(p.split('/')[-1])
   if not room:return self.send_error(404)
   import base64
   logo=mipo_events.settings(room).get('logo')
   if not logo:return self.send_error(404)
   b=base64.b64decode(logo.split(',')[1])
   self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Cache-Control','private,max-age=120');self.send_header('Content-Length',str(len(b)));self.end_headers();return self.wfile.write(b)
  if p.startswith('/event-qr/'):
   room=game(p.split('/')[-1])
   if not room or not room['event_data']:return self.send_error(404)
   b=mipo_events.invite_png(room['code'])
   self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Cache-Control','private,max-age=600');self.send_header('Content-Length',str(len(b)));self.end_headers();return self.wfile.write(b)
  if p=='/terms':return self.F(STATIC/'terms.html')
  if p=='/refund':return self.F(STATIC/'refund.html')
  if p=='/sw.js':return self.F(STATIC/'sw.js')
  if p in ('/','/index.html'):return self.F(STATIC/'kyc.html')
  if p.startswith('/static/'):return self.F(STATIC/p[8:])
  if p.startswith('/api/photo/'):
   a=p.strip('/').split('/')
   if len(a)!=4:return self.send_error(404)
   g=game(a[2])
   if not g:return self.send_error(404)
   try:pid=int(a[3])
   except:return self.send_error(404)
   with cn() as c:pl=c.execute('SELECT photo_data FROM players WHERE game_id=? AND id=?',(g['id'],pid)).fetchone()
   if not pl or not pl['photo_data']:return self.send_error(404)
   try:
    import base64
    head,data=pl['photo_data'].split(',',1);raw=base64.b64decode(data);mime=head.split(';')[0].split(':',1)[1]
    self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','private, no-cache');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
   except:return self.send_error(404)
  if p.startswith('/api/instant-image/'):
   a=p.strip('/').split('/')
   if len(a)!=4:return self.send_error(404)
   g=game(a[2])
   if not g:return self.send_error(404)
   try:rn=int(a[3]);run=int(parse_qs(u.query).get('run',['-1'])[0])
   except:return self.send_error(404)
   if run!=g['image_run']:return self.send_error(404)
   with cn() as c:row=c.execute('SELECT image_data FROM instant_scenes WHERE game_id=? AND image_run=? AND round_no=?',(g['id'],run,rn)).fetchone()
   if not row:return self.send_error(404)
   mime,raw=decode_data_url(row['image_data'])
   self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','private, max-age=86400, immutable');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
  if p.startswith('/api/hero-image/'):
   a=p.strip('/').split('/')
   if len(a)!=4:return self.send_error(404)
   g=game(a[2])
   if not g:return self.send_error(404)
   try:rn=int(a[3])
   except:return self.send_error(404)
   requested_run=parse_qs(u.query).get('run',[str(g['image_run'])])[0]
   if requested_run!=str(g['image_run']):return self.send_error(404)
   with cn() as c:row=c.execute('SELECT h.image_data FROM hero_scenes h JOIN games g ON g.id=h.game_id WHERE h.game_id=? AND h.round_no=? AND g.image_run=?',(g['id'],rn,g['image_run'])).fetchone()
   if not row or not row['image_data']:return self.send_error(404)
   mime,raw=decode_data_url(row['image_data'])
   if not raw:return self.send_error(404)
   # A completed image never changes within a run. Explicit run URLs can be
   # reused by preload, Reveal and history without another mobile download.
   # Unversioned legacy URLs must still revalidate after replay/tiebreak.
   cache='private, max-age=86400, immutable' if 'run' in parse_qs(u.query) else 'private, no-cache'
   self.send_response(200);self.send_header('Content-Type',mime or 'image/png');self.send_header('Cache-Control',cache);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
  if p=='/api/meta':
   q=parse_qs(u.query);lang=normalize_language(q.get('lang',['en'])[0]);return self.J({'language':lang,'direction':direction(lang),'languages':SUPPORTED_LANGUAGES,'topics':{k:topic_labels([k],lang)[0] for k in TOPIC_LABELS},'copy':ui_copy(lang)})
  if p.startswith('/api/chat/'):
   a=p.strip('/').split('/');q=parse_qs(u.query);tok=q.get('token',[''])[0]
   if len(a)!=3:return self.J({'error':'not_found'},404)
   g=game_for_token(a[2],tok)
   if not g:return self.J({'error':'room_not_found'},404)
   try:after=max(0,int(q.get('after',['0'])[0]))
   except:return self.J({'error':'invalid_after'},400)
   with cn() as c:
    me=c.execute('SELECT id,last_seen,joined FROM players WHERE game_id=? AND token=? AND active=1',(g['id'],tok)).fetchone()
    if not me:return self.J({'error':'forbidden'},403)
    if not recently_seen(me,5):c.execute('UPDATE players SET last_seen=? WHERE id=?',(now(),me['id']))
    if after:
     rows=c.execute("SELECT m.id,m.player_id,COALESCE(p.name,'') AS name,m.kind,m.body,m.created FROM chat_messages m LEFT JOIN players p ON p.id=m.player_id WHERE m.game_id=? AND m.id>? ORDER BY m.id LIMIT 100",(g['id'],after)).fetchall()
    else:
     rows=c.execute("SELECT m.id,m.player_id,COALESCE(p.name,'') AS name,m.kind,m.body,m.created FROM chat_messages m LEFT JOIN players p ON p.id=m.player_id WHERE m.game_id=? ORDER BY m.id DESC LIMIT 60",(g['id'],)).fetchall()[::-1]
   messages=[{'id':r['id'],'player_id':r['player_id'],'name':r['name'],'kind':r['kind'],'body':r['body'],'created':r['created']} for r in rows]
   return self.J({'code':g['code'],'messages':messages,'latest_id':messages[-1]['id'] if messages else after})
  if p.startswith('/api/state/'):
   q=parse_qs(u.query);tok=q.get('token',[''])[0];host=q.get('host',[''])[0];g=game_for_token(p.split('/')[-1],tok)
   if not g:return self.J({'error':'room_not_found'},404)
   ps=players(g['id']);me=next((x for x in ps if x['token']==tok),None);typ,text,opts,sub=qdata(g,ps)
   g=bot_moves(g,ps,sub,opts)
   if me and not recently_seen(me,5):
    try:
     with cn() as c:c.execute('UPDATE players SET last_seen=? WHERE id=?',(now(),me['id']))
    except:pass
   is_host=bool(host and secrets.compare_digest(host,g['host']))
   with cn() as c:
    feedback_reasons=[r['reason'] for r in c.execute('SELECT reason FROM question_feedback WHERE game_id=? AND image_run=? AND round_no=?',(g['id'],g['image_run'],g['round_no'])).fetchall()] if is_host else []
    gs=c.execute('SELECT player_id,guess FROM guesses WHERE game_id=? AND round_no=?',(g['id'],g['round_no'])).fetchall()
    hero_rounds={r['round_no'] for r in c.execute('SELECT round_no FROM hero_scenes WHERE game_id=? AND round_no IN (?,?,?)',(g['id'],g['round_no'],g['round_no']-1,99)).fetchall()}
    # Expire this run once, then read both current/final statuses together.
    image_jobs.expire_jobs(c,g['id'],g['image_run'])
    jobs={r['round_no']:r['status'] for r in c.execute('SELECT round_no,status FROM image_jobs WHERE game_id=? AND image_run=? AND round_no IN (?,?)',(g['id'],g['image_run'],g['round_no'],99)).fetchall()}
    visuals={r['round_no']:r['category'] for r in c.execute('SELECT round_no,category FROM instant_scenes WHERE game_id=? AND image_run=?',(g['id'],g['image_run'])).fetchall()}
    vote_rows=c.execute('SELECT topic,COUNT(*) AS n FROM topic_votes WHERE game_id=? GROUP BY topic ORDER BY n DESC,topic',(g['id'],)).fetchall();state_votes={r['topic']:r['n'] for r in vote_rows}
    my_votes=[r['topic'] for r in c.execute('SELECT topic FROM topic_votes WHERE game_id=? AND player_id=?',(g['id'],me['id'] if me else -1)).fetchall()] if me else []
   guessed={r['player_id']:r['guess'] for r in gs};active_ids={x['id'] for x in ps if int(x['active'] if x['active'] is not None else 1)==1};need=len([x for x in ps if sub and x['id']!=sub['id'] and x['id'] in active_ids]);ready=bool(g['answer']) and len([pid for pid in guessed if pid in active_ids and (not sub or pid!=sub['id'])])>=need
   deadline=round_deadline(g);paused=deadline is not None and deadline<0;expired=deadline is not None and not paused and time.time()>=deadline
   ready=ready or expired
   if ready and ensure_round_score(g,ps,guessed,sub):
    ps=players(g['id']);me=next((x for x in ps if x['token']==tok),None)
   hero=g['round_no'] in hero_rounds;finalhero=99 in hero_rounds
   hero_status='ready' if hero else jobs.get(g['round_no'],'idle');final_hero_status='ready' if finalhero else jobs.get(99,'idle')
   instant_url=lambda rn:'/api/instant-image/'+g['code']+'/'+str(rn)+'?run='+str(g['image_run']) if rn in visuals else None
   reveal=ready or g['status']=='finished';myguess=guessed.get(me['id']) if me else None;actual=(other_label(game_language(g)) if str(g['answer']).startswith('OTHER::') else g['answer']);shown=(str(g['answer'])[7:] if str(g['answer']).startswith('OTHER::') else g['answer']);iscorrect=bool(reveal and myguess is not None and myguess==actual)
   state_topics=topics(g)
   for topic,_count in sorted(state_votes.items(),key=lambda x:(-x[1],x[0])):
    if topic not in state_topics:state_topics.append(topic)
   state_topics=state_topics[:10]
   presence={x['id']:(True if is_bot(x) or (me and x['id']==me['id']) else recently_seen(x)) for x in ps}
   win_ids=[p['id'] for p in winners(g,ps)]
   ev=mipo_events.settings(g)
   allow_avatar=free_play() and g['access_kind']!='crazygames' and (not ev or ev.get('ai',False))
   portraits={}
   if allow_avatar and me and g['status']!='finished':
    with cn() as c:portraits=mipo_avatars.state(c,g['id'])
   def portrait_url(x):
    path=portraits.get(x['id'],'')
    if path:return path if path.startswith('/') else ''
    return player_photo_url(g['code'],x)
   speed={}
   if free_play() and g['status']=='finished':
    with cn() as c:
     speed={r['player_id']:r['total'] for r in c.execute('SELECT player_id,SUM(remaining) AS total FROM response_times WHERE game_id=? AND image_run=? GROUP BY player_id',(g['id'],g['image_run'])).fetchall()}
    ps=sorted(ps,key=lambda p:(-p['score'],-speed.get(p['id'],0),p['id']))
    win_ids=[p['id'] for p in ps if p['id'] in win_ids][:1]
   return self.J({
    'speed_ranked':free_play() and g['status']=='finished','deadline':deadline,'server_time':time.time(),'round_points':round_points(g),'timed_out':expired,'avatar_choices':AVATARS,
    'avatar_opt_in':allow_avatar,'avatar_state':portraits.get(me['id'],'') if me else '', 'paused':paused,'event_logo':'/event-logo/'+g['code'] if mipo_events.settings(g).get('logo') else '','event_name':mipo_events.settings(g).get('name',''),'code':g['code'],'status':g['status'],'round':g['round_no'],'total':total_rounds(g),'is_host':is_host,
    'adult_required':adult_required(state_topics,g['spice']),'adults_ready':all(x['adult_confirmed'] for x in ps if x['active']),
    'me':{'adult_confirmed':bool(me['adult_confirmed']),'id':me['id'],'name':me['name'],'gender':me['gender'],'avatar':me['avatar'],'score':me['score'],'has_photo':bool(me['photo_data'])} if me else None,
    'players':[{'id':x['id'],'name':x['name'],'gender':x['gender'],'avatar':x['avatar'],'score':x['score'],'active':bool(int(x['active'] if x['active'] is not None else 1)),'connected':bool(presence.get(x['id'])),'can_continue_without':bool(is_host and g['status']=='playing' and int(x['active'] if x['active'] is not None else 1)==1 and (not me or x['id']!=me['id']) and not presence.get(x['id'])),'has_photo':bool(x['photo_data']),'photo_url':portrait_url(x)} for x in ps],
    'photo_count':sum(1 for x in ps if x['photo_data']),
    'can_reopen':bool(is_host and g['status']=='playing' and int(g['round_no'])==0 and not mem(g)),
    'subject':{'id':sub['id'],'name':sub['name'],'gender':sub['gender'],'avatar':sub['avatar'],'has_photo':bool(sub['photo_data']),'photo_url':portrait_url(sub)} if sub else None,
    'type':typ,'question':text,'options':opts,'answer':shown if reveal else None,'feedback_reasons':feedback_reasons,
    # Match Twist secret answers were removed: Reveal chat/reactions are non-blocking.
    'interactive':'','interactive_match':None,
    'answered':bool(g['answer']),'my_guess':myguess,'my_correct':iscorrect,
    'all_guesses':[{'player_id':x['id'],'name':x['name'],'gender':x['gender'],'avatar':x['avatar'],'guess':guessed.get(x['id']),'correct':guessed.get(x['id'])==actual,'photo_url':portrait_url(x)} for x in ps if sub and x['id']!=sub['id'] and x['id'] in guessed] if reveal else [],
    'guessed':bool(me and me['id'] in guessed),'guess_count':len(guessed),'guess_need':need,
    'waiting_for':[x['name'] for x in ps if sub and x['id']!=sub['id'] and x['id'] in active_ids and x['id'] not in guessed],
    'reveal':reveal,'image_run':g['image_run'],'ai_images_enabled':bool(not free_play() and g['access_kind']!='crazygames' and g['ai_images_enabled']),'hero_eligible':bool(not free_play() and g['access_kind']!='crazygames' and g['ai_images_enabled'] and sub and sub['photo_data'] and sub['photo_consent']),
    'final_image_eligible':final_image_eligible(g,ps),'winner_ids':win_ids,
    'tiebreak':tie_data(g),'can_tiebreak':not free_play() and can_tiebreak(g,ps),'instant_visual':instant_url(g['round_no']),
    'instant_category':visuals.get(g['round_no']),'final_instant_visual':instant_url(99),
    'hero_status':hero_status,'final_hero_status':final_hero_status,
    'previous_hero':image_url(g,g['round_no']-1) if me and g['status']=='playing' and g['round_no']>0 and g['round_no']-1 in hero_rounds else None,
    'hero':image_url(g,g['round_no']) if hero and reveal else None,
    # Only players whose answer/guess is locked may download before Reveal.
    # Keep the actual Reveal URL hidden from everyone still choosing a guess.
    'hero_preload':image_url(g,g['round_no']) if hero and not reveal and g['status']=='playing' and me and g['answer'] and (me['id'] in guessed or (sub and me['id']==sub['id'])) else None,
    'final_hero':image_url(g,99) if finalhero and g['status']=='finished' else None,
    'topics':state_topics,'topics_display':topic_labels(state_topics,game_language(g)),'direction':direction(game_language(g)),
    'topic_votes':state_votes,'my_topic_votes':my_votes,'mode':'duo' if len(active_ids)==2 else 'group',
    'ai_images_ready':bool(not free_play() and g['access_kind']!='crazygames' and os.getenv('OPENAI_API_KEY','').strip()),'spice':g['spice'],'context':g['custom_context'],
    'prize':g['prize'],'rounds':total_rounds(g),'language':game_language(g),'access_kind':g['access_kind'],'max_rounds':int(g['max_rounds'] or 30),
    'relationships':relationship_summary(g,ps),'round_insights':round_insights(g),
    'history':mem(g)[-4:]
   })
  return self.J({'error':'not_found'},404)
 def do_POST(self):
  try:return self.post_impl()
  except budget.BudgetLimit as e:return self.J({'error':str(e)},429)
  except commerce.CommerceError as e:return self.J({'error':e.code},e.status)
 def post_impl(self):
  p=urlparse(self.path).path
  if p=='/api/event-inquiries':return mipo_events.inquiry(self,cn)
  if p in ('/checkout/success','/checkout/failure','/checkout/cancel'):
   # Provider redirects are navigation only. Never grant access from their data.
   raw=self.rfile.read(min(int(self.headers.get('Content-Length','0')),65536))
   try:
    data=json.loads(raw) if 'application/json' in self.headers.get('Content-Type','') else {k:v[0] for k,v in parse_qs(raw.decode('utf-8')).items()}
    order=str(commerce._walk(data,'more_info','order') or '')
   except Exception:order=''
   from urllib.parse import urlencode
   destination=p+('?' + urlencode({'order':order}) if order and len(order)<=160 else '')
   self.send_response(303);self.send_header('Location',destination);self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Length','0');self.end_headers();return
  if p=='/api/payplus/callback':
   raw=self.rfile.read(int(self.headers.get('Content-Length','0')))
   try:
    with cn() as c:
     result=commerce.process_callback(c,raw,self.headers)
     if result.get('status')=='paid':analytics.record(c,'purchase_completed',result.get('order_id'),metadata={'provider':'payplus'})
   except commerce.CommerceError as e:
    print(json.dumps({'event':'payplus_callback_rejected','code':e.code}),flush=True)
    raise
   print(json.dumps({'event':'payplus_callback_processed','status':result.get('status'),'idempotent':bool(result.get('idempotent'))}),flush=True)
   return self.J(result)
  d=self.B()
  if p=='/api/analytics':
   with cn() as c:ok=analytics.record(c,str(d.get('event','')),str(d.get('client_id','')),metadata=d.get('metadata') if isinstance(d.get('metadata'),dict) else {})
   return self.J({'ok':ok},200 if ok else 400)
  if p=='/api/checkout':
   target=None
   if d.get('product')=='extension' or d.get('code'):
    target=game(d.get('code'))
    if not target or not d.get('host') or not secrets.compare_digest(str(d.get('host')),str(target['host'])):raise commerce.CommerceError('forbidden',403)
   with cn() as c:
    result=commerce.create_checkout(c,str(d.get('product','')),d.get('client_id'),target)
    analytics.record(c,'checkout_started',d.get('client_id'),target['id'] if target else None,{'product':d.get('product')})
   cookie=None
   if target:
    token=commerce.checkout_return_token(result['order_id'],d.get('client_id'))
    cookie=f'{commerce.RETURN_COOKIE}={token}; Path=/api/checkout/resume; HttpOnly; Secure; SameSite=Lax; Max-Age={int(commerce.RETURN_AGE.total_seconds())}'
   return self.J(result,201,cookie)
  if p=='/api/checkout/resume':
   cookies=SimpleCookie(self.headers.get('Cookie',''))
   cookie=cookies.get(commerce.RETURN_COOKIE)
   order_id,client_id=commerce.read_checkout_return(cookie.value if cookie else '')
   if d.get('order') and d['order']!=order_id:raise commerce.CommerceError('checkout_session_unavailable',404)
   with cn() as c:
    order=commerce.order_status(c,order_id,client_id)
    if order['status']!='paid':return self.J({'status':order['status']})
    g=c.execute('SELECT * FROM games WHERE code=?',(order['room_code'],)).fetchone()
    if not g:raise commerce.CommerceError('checkout_session_unavailable',404)
    host=c.execute('SELECT token,name FROM players WHERE game_id=? AND client_id=? ORDER BY id LIMIT 1',(g['id'],client_id)).fetchone()
    if not host:raise commerce.CommerceError('checkout_session_unavailable',404)
   apply_purchase_to_room(g['id'],order_id,client_id)
   room={'code':g['code'],'host':g['host'],'token':host['token'],'name':host['name'],'language':g['language']}
   return self.J({'status':'paid','room':room,'client_id':client_id})
  if p=='/api/refund':
   auth=str(self.headers.get('Authorization',''))
   bearer=auth[7:] if auth.lower().startswith('bearer ') else ''
   with cn() as c:return self.J(commerce.refund(c,d.get('order_id'),bearer,d.get('amount_cents')))
  if p=='/api/create':
   ai_fallback_used=False
   name=str(d.get('name','')).strip()[:40]
   if not name:return self.J({'error':'name_required'},400)
   co=code5();ht=secrets.token_urlsafe(16);pt=secrets.token_urlsafe(16);ts=d.get('topics',[]);ts=ts if isinstance(ts,list) else [];ctx=str(d.get('context','')).strip()[:700];sp=max(1,min(3,int(d.get('spice',1) or 1)));prize=str(d.get('prize','')).strip()[:180];rounds=max(6,min(30,int(d.get('rounds',12) or 12)));client_id=str(d.get('client_id','')).strip()[:120];language=normalize_language(d.get('language','en'))
   if client_id.startswith('cg:'):name=portal_name(name);ts=[t for t in ts if t not in ADULT_TOPICS];ctx='';sp=1;prize=''
   event_data=''
   if d.get('event') is not None:
    if not free_play() or not mipo_events.enabled() or client_id.startswith('cg:'):return self.J({'error':'events_disabled'},403)
    try:event_data=mipo_events.validate(d['event'],rounds)
    except ValueError:return self.J({'error':'invalid_event'},400)
   adult=adult_required(ts,sp)
   if adult and not d.get('adults_confirmed'):return self.J({'error':'adults_confirmation_required'},400)
   with cn() as c:
    if USE_PG:gid=c.execute('INSERT INTO games(code,host,topics,custom_context,spice,prize,rounds,adults_confirmed,language,created) VALUES(?,?,?,?,?,?,?,?,?,?) RETURNING id',(co,ht,json.dumps(ts,ensure_ascii=False),ctx,sp,prize,rounds,1 if adult else 0,language,now())).fetchone()['id']
    else:gid=c.execute('INSERT INTO games(code,host,topics,custom_context,spice,prize,rounds,adults_confirmed,language,created) VALUES(?,?,?,?,?,?,?,?,?,?)',(co,ht,json.dumps(ts,ensure_ascii=False),ctx,sp,prize,rounds,1 if adult else 0,language,now())).lastrowid
    c.execute('UPDATE games SET ai_images_enabled=? WHERE id=?',(int(not free_play() and not client_id.startswith('cg:') and d.get('ai_images_enabled',False) is True),gid))
    if event_data:c.execute('UPDATE games SET event_data=? WHERE id=?',(event_data,gid))
    access={'access_kind':'free','max_rounds':30}
    if free_play() or client_id.startswith('cg:'):
     access={'owner_key':commerce.owner_key(('free:'+client_id).ljust(12,'_')),'access_kind':'crazygames' if client_id.startswith('cg:') else 'free','entitlement_id':'','max_rounds':30}
     c.execute('UPDATE games SET owner_key=?,access_kind=?,max_rounds=30 WHERE id=?',(access['owner_key'],access['access_kind'],gid))
    elif commerce.enabled(USE_PG):
     c.execute('SAVEPOINT room_access')
     try:access=commerce.allocate_new_game(c,client_id,d.get('access'),gid,d.get('qa_key'))
     except commerce.CommerceError as exc:
      c.execute('ROLLBACK TO SAVEPOINT room_access')
      if d.get('save_for_checkout') is not True or exc.code not in ('payment_required','trial_already_used'):raise
      access={'owner_key':commerce.owner_key(client_id),'access_kind':'pending_payment','max_rounds':18,'entitlement_id':''}
     finally:c.execute('RELEASE SAVEPOINT room_access')
     rounds=min(rounds,access['max_rounds']) if access['access_kind'] in ('paid','pending_payment','crazygames','free') else 8
     c.execute('UPDATE games SET owner_key=?,access_kind=?,entitlement_id=?,max_rounds=?,rounds=? WHERE id=?',(access['owner_key'],access['access_kind'],access['entitlement_id'],access['max_rounds'],rounds,gid))
    payment_required=commerce.enabled(USE_PG) and access['access_kind']=='pending_payment'
    if not free_play() and not client_id.startswith('cg:') and os.getenv('OPENAI_API_KEY','').strip() and not payment_required:
     c.execute('SAVEPOINT create_ai_admission')
     try:budget.admit(c,gid)
     except budget.BudgetLimit as exc:
      c.execute('ROLLBACK TO SAVEPOINT create_ai_admission')
      if str(exc)!='pilot_limit' or d.get('allow_ai_fallback') is not True:raise
      ai_fallback_used=True
      c.execute('UPDATE games SET ai_images_enabled=0 WHERE id=?',(gid,))
      budget.release_local_game_hold(c,gid)
     finally:c.execute('RELEASE SAVEPOINT create_ai_admission')
    c.execute('INSERT INTO players(game_id,name,token,joined,active,last_seen,client_id,gender) VALUES(?,?,?,?,1,?,?,?)',(gid,name,pt,now(),now(),client_id,normalize_gender(d.get('gender'))))
    analytics.record(c,'room_created',client_id,gid,{'language':language,'rounds':rounds,'photos_required':False})
   if adult:
    with cn() as c:c.execute('UPDATE players SET adult_confirmed=1 WHERE token=?',(pt,))
   if not ai_fallback_used and not payment_required:Thread(target=prepare_pack_async,args=(gid,effective_topics(game(co)),ctx,sp,language),daemon=True).start()
   result={'code':co,'host':ht,'token':pt,'name':name,'language':language,'ai_fallback_used':ai_fallback_used}
   if payment_required:result['payment_required']=True
   return self.J(result)
  if p=='/api/join':
   code=str(d.get('code','')).strip().upper();name=str(d.get('name','')).strip()[:40];client_id=str(d.get('client_id','')).strip()[:120]
   if not name:return self.J({'error':'name_required'},400)
   payload=None;status=200
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    g=c.execute('SELECT * FROM games WHERE code=?'+(' FOR UPDATE' if USE_PG else ''),(code,)).fetchone()
    if g and crazygames_room(c,g):name=portal_name(name)
    if not g:payload,status={'error':'not_found'},404
    else:
     room_players=_players(c,g['id']);existing=next((x for x in room_players if client_id and (x['client_id'] or '')==client_id),None) or next((x for x in room_players if _norm_name(x['name'])==_norm_name(name)),None)
     if client_id.startswith('cg:') and g['access_kind']!='crazygames':payload,status={'error':'room_not_available_on_crazygames'},403
     elif client_id.startswith('cg:') and any(x['photo_data'] and x['photo_consent'] for x in room_players):payload,status={'error':'photos_disabled_on_crazygames'},403
     elif existing and is_bot(existing):payload,status={'error':'name_taken'},409
     elif existing:
      if g['status']!='lobby' and int(existing['active'] if existing['active'] is not None else 1)==0:payload,status={'error':'removed_from_game'},409
      else:
       c.execute("UPDATE players SET active=1,last_seen=?,client_id=CASE WHEN client_id='' THEN ? ELSE client_id END WHERE id=?",(now(),client_id,existing['id']))
       payload={'code':g['code'],'token':existing['token'],'name':existing['name'],'recovered':True}
     elif g['status']!='lobby':payload,status={'error':'started'},409
     elif g['event_data'] and len(room_players)>=48:payload,status={'error':'room_full'},409
     elif g['access_kind']=='crazygames' and sum(int(x['active'] or 0)==1 for x in room_players)>=6:payload,status={'error':'room_full'},409
     else:
      tok=secrets.token_urlsafe(16)
      c.execute('INSERT INTO players(game_id,name,token,joined,active,last_seen,client_id,gender) VALUES(?,?,?,?,1,?,?,?)',(g['id'],name,tok,now(),now(),client_id,normalize_gender(d.get('gender'))))
      analytics.record(c,'player_joined',client_id,g['id'],{'players':len(room_players)+1})
      payload={'code':g['code'],'token':tok,'name':name}
   return self.J(payload,status)
  a=p.strip('/').split('/')
  if len(a)!=3 or a[0]!='api':return self.J({'error':'not_found'},404)
  act=a[2];tok=str(d.get('token',''))
  player_actions=('portrait','photo','answer','guess','chat','profile','topicvote','adultconfirm','matchanswer')
  g=game_for_token(a[1],tok) if act in player_actions else game(a[1])
  if not g:return self.J({'error':'room_not_found'},404)
  ps=players(g['id'])
  if act=='question-feedback':
   if not(d.get('host') and secrets.compare_digest(str(d['host']),g['host'])):return self.J({'error':'forbidden'},403)
   if g['status']!='playing':return self.J({'error':'not_playing'},409)
   if str(d.get('round'))!=str(g['round_no']) or str(d.get('image_run'))!=str(g['image_run']):return self.J({'error':'stale_round'},409)
   reason=d.get('reason')
   if reason not in ('weak_question','unrelated_options'):return self.J({'error':'invalid_reason'},400)
   typ,text,opts,sub=qdata(g,ps)
   with cn() as c:c.execute('INSERT INTO question_feedback(game_id,image_run,round_no,reason,question_key,question,options,language,created) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(game_id,image_run,round_no,reason) DO NOTHING',(g['id'],g['image_run'],g['round_no'],reason,question_key(text,ps),feedback_text(text,ps),json.dumps([feedback_text(o,ps) for o in opts],ensure_ascii=False),game_language(g),now()))
   return self.J({'ok':True})
  if act=='chat':
   me=next((x for x in ps if x['token']==tok and int(x['active'] if x['active'] is not None else 1)==1),None)
   if not me:return self.J({'error':'forbidden'},403)
   with cn() as c:cg_room=crazygames_room(c,g)
   if cg_room:return self.J({'error':'chat_disabled_on_crazygames'},403)
   kind=str(d.get('kind','text')).strip().lower();body=str(d.get('body',d.get('message',''))).strip();client_msg_id=str(d.get('client_msg_id','')).strip()[:80]
   if not client_msg_id:return self.J({'error':'client_msg_id_required'},400)
   if kind=='reaction':
    if body not in CHAT_REACTIONS:return self.J({'error':'invalid_reaction'},400)
   elif kind=='text':
    if not body:return self.J({'error':'message_required'},400)
    if len(body)>280:return self.J({'error':'message_too_long'},400)
   else:return self.J({'error':'invalid_kind'},400)
   created=now()
   with cn() as c:
    if USE_PG:
     inserted=c.execute('INSERT INTO chat_messages(game_id,player_id,kind,body,client_msg_id,created) VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id',(g['id'],me['id'],kind,body,client_msg_id,created)).fetchone()
     mid=inserted['id'] if inserted else None
    else:
     cur=c.execute('INSERT OR IGNORE INTO chat_messages(game_id,player_id,kind,body,client_msg_id,created) VALUES(?,?,?,?,?,?)',(g['id'],me['id'],kind,body,client_msg_id,created));mid=cur.lastrowid if getattr(cur,'rowcount',0)==1 else None
    if not mid:
     existing=c.execute('SELECT id FROM chat_messages WHERE game_id=? AND player_id=? AND client_msg_id=?',(g['id'],me['id'],client_msg_id)).fetchone();mid=existing['id'] if existing else None
    row=c.execute("SELECT m.id,m.player_id,COALESCE(p.name,'') AS name,m.kind,m.body,m.created FROM chat_messages m LEFT JOIN players p ON p.id=m.player_id WHERE m.id=? AND m.game_id=?",(mid,g['id'])).fetchone() if mid else None
   if not row:return self.J({'error':'chat_save_failed'},503)
   return self.J({'ok':True,'code':g['code'],'message':{'id':row['id'],'player_id':row['player_id'],'name':row['name'],'kind':row['kind'],'body':row['body'],'created':row['created']}})
  needs_question=act in ('reopen','drop','tiebreak','answer','guess','hero','finalhero','skip','next')
  typ,text,opts,sub=qdata(g,ps) if needs_question else (None,'',[],None)
  host_actions=('pause','resume','end-event','bots','applypurchase','image-settings','start','next','hero','finalhero','skip','settings','reopen','drop','replay','freshroom','tiebreak')
  if act in host_actions and not(d.get('host') and secrets.compare_digest(str(d['host']),g['host'])):return self.J({'error':'forbidden'},403)
  if act in ('pause','resume','end-event'):
   if not g['event_data'] or g['status']!='playing' or (d.get('image_run'),d.get('round'))!=(g['image_run'],g['round_no']):return self.J({'error':'invalid_event_state'},409)
   key=(g['id'],g['image_run'],g['round_no'])
   with cn() as c:
    if act=='end-event':
     changed=c.execute("UPDATE games SET status='finished',answer='' WHERE id=? AND image_run=? AND round_no=? AND status='playing'",key).rowcount
     if changed:record_game_completion(c,g)
    else:
     # A negative clock stores frozen seconds until the host resumes.
     t=time.time()
     changed=c.execute("UPDATE round_clocks SET deadline=?-deadline WHERE game_id=? AND image_run=? AND round_no=? AND "+("deadline>?" if act=='pause' else "deadline<0"),(t,*key,*([t] if act=='pause' else []))).rowcount
   return self.J({'ok':True} if changed else {'error':'stale_clock'},200 if changed else 409)
  if act in ('answer','guess','skip','next','hero'):
   if g['event_data'] and (round_deadline(g) or 0)<0:return self.J({'error':'paused'},409)
   if g['status']!='playing':return self.J({'error':'not_playing'},409)
   if d.get('image_run') is not None and str(d['image_run'])!=str(g['image_run']):return self.J({'error':'stale_image_run'},409)
   if d.get('round') is not None and str(d['round'])!=str(g['round_no']):return self.J({'error':'stale_round'},409)
  if act=='finalhero' and g['status']!='finished':return self.J({'error':'not_finished'},409)
  if act=='bots':
   if not free_play() or g['access_kind']=='crazygames':return self.J({'error':'disabled'},403)
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    live=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    room=_players(c,g['id'])
    if live['status']!='lobby' or len(room)!=1:return self.J({'error':'not_solo'},409)
    for i,name in enumerate(['נועה','דן'] if game_language(g)=='he' else ['Mia','Dan']):
     label='🤖 '+name
     if label==room[0]['name']:label+=' 2'
     c.execute("INSERT INTO players(game_id,name,token,joined,active,last_seen,adult_confirmed,avatar) VALUES(?,?,?,?,1,?,1,'🤖')",(g['id'],label,'bot.'+secrets.token_urlsafe(20),now(),now()))
   return self.J({'ok':True})
  if act=='applypurchase':
   return self.J(apply_purchase_to_room(g['id'],d.get('order_id'),d.get('client_id')))
  if act=='image-settings':
   if free_play() or g['access_kind']=='crazygames':return self.J({'error':'ai_images_disabled_in_free_game'},403)
   if g['status']!='lobby':return self.J({'error':'already_started'},409)
   with cn() as c:
    if d.get('enabled') is True and g['access_kind']!='pending_payment' and os.getenv('OPENAI_API_KEY','').strip():budget.admit(c,g['id'])
    c.execute('UPDATE games SET ai_images_enabled=? WHERE id=?',(int(d.get('enabled') is True),g['id']))
   return self.J({'ok':True})
  if act=='freshroom':
   old_code=g['code'];new_code=code5()
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    current=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    if not current or current['code']!=old_code:return self.J({'error':'stale_room'},409)
    if not secrets.compare_digest(str(d.get('host','')),current['host']):return self.J({'error':'forbidden'},403)
    entitlement=''
    if commerce.enabled(USE_PG) and current['access_kind']!='crazygames':entitlement=commerce.allocate_replay(c,current['owner_key'])
    if not free_play() and g['access_kind']!='crazygames' and os.getenv('OPENAI_API_KEY','').strip():budget.admit(c,g['id'],fresh=True,access_kind='paid' if entitlement else current['access_kind'],entitlement_id=entitlement)
    # A preserved room means the currently active crew. Players already removed
    # from the run stay removed; photos, tokens, profiles and consents remain.
    c.execute('DELETE FROM players WHERE game_id=? AND active=0',(g['id'],))
    c.execute('DELETE FROM lobby_avatars WHERE game_id=?',(g['id'],))
    c.execute("UPDATE games SET code=?,status='lobby',round_no=0,answer='',memory='[]',custom_questions='[]',tiebreak='{}',image_run=image_run+1,access_kind=CASE WHEN ?<>'' THEN 'paid' ELSE access_kind END,entitlement_id=CASE WHEN ?<>'' THEN ? ELSE entitlement_id END,max_rounds=CASE WHEN ?<>'' THEN 18 ELSE max_rounds END,rounds=CASE WHEN ?<>'' AND rounds>18 THEN 18 ELSE rounds END WHERE id=? AND code=?",(new_code,entitlement,entitlement,entitlement,entitlement,entitlement,g['id'],old_code))
    c.execute('UPDATE players SET score=0,last_seen=? WHERE game_id=?',(now(),g['id']))
    for table in ('guesses','round_scores','match_answers','match_scores','image_jobs','hero_scenes','instant_scenes','chat_messages'):
     c.execute('DELETE FROM '+table+' WHERE game_id=?',(g['id'],))
   fresh=game(new_code)
   Thread(target=prepare_pack_async,args=(g['id'],effective_topics(fresh),fresh['custom_context'],int(fresh['spice'] or 1),game_language(fresh)),daemon=True).start()
   return self.J({'ok':True,'code':new_code,'old_code':old_code,'preserved':True})
  if act=='reopen':
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    current=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    if current['status']!='playing' or int(current['round_no'])!=0 or mem(current):return self.J({'error':'too_late'},409)
    c.execute("UPDATE games SET status='lobby',round_no=0,answer='',round_card='',image_run=image_run+1 WHERE id=?",(g['id'],))
    c.execute('UPDATE players SET score=0 WHERE game_id=?',(g['id'],))
    for table in ('guesses','round_scores','image_jobs','hero_scenes','instant_scenes'):
     c.execute('DELETE FROM '+table+' WHERE game_id=?',(g['id'],))
   return self.J({'ok':True})
  if act=='drop':
   with request_connection():
    with cn() as locked:
     if not USE_PG:locked.execute('BEGIN IMMEDIATE')
     g=locked.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
     if g['status'] not in ('lobby','playing'):return self.J({'error':'not_playing'},409)
     ps=_players(locked,g['id']);typ,text,opts,sub=qdata(g,ps)
     if d.get('image_run') is not None and str(d['image_run'])!=str(g['image_run']):return self.J({'error':'stale_image_run'},409)
     if d.get('round') is not None and str(d['round'])!=str(g['round_no']):return self.J({'error':'stale_round'},409)
     try:pid=int(d.get('player_id',0))
     except:return self.J({'error':'invalid_player'},400)
     target=next((x for x in ps if x['id']==pid),None)
     if not target:return self.J({'error':'player_not_found'},404)
     if target['id']==ps[0]['id'] or target['token']==d.get('token'):return self.J({'error':'forbidden'},403)
     if not int(target['active'] if target['active'] is not None else 1):return self.J({'ok':True,'name':target['name']})
     active=[x for x in ps if int(x['active'] if x['active'] is not None else 1)==1]
     if g['status']=='lobby' and len(active)<=2:return self.J({'error':'need_2'},409)
     if g['status']=='playing' and len(active)<=2:
      with cn() as c:
       c.execute('UPDATE players SET active=0 WHERE id=? AND game_id=?',(pid,g['id']))
       c.execute("UPDATE games SET status='finished',answer='' WHERE id=?",(g['id'],))
       record_game_completion(c,g)
      return self.J({'ok':True,'name':target['name'],'finished':True})
     if g['status']=='playing' and sub and target['id']==sub['id'] and not g['answer']:
      mm=mem(g);mm.append({'round':g['round_no'],'subject':sub['name'],'question':text,'question_key':round_question_key(g,ps,text),'answer':'SKIPPED','type':'disconnect_skip'});rn=int(g['round_no'])+1;remember_question(ps,text,round_question_key(g,ps,text))
      with cn() as c:
       c.execute('UPDATE players SET active=0 WHERE id=? AND game_id=?',(pid,g['id']));c.execute('DELETE FROM guesses WHERE game_id=? AND round_no=?',(g['id'],g['round_no']));c.execute('DELETE FROM match_answers WHERE game_id=? AND round_no=?',(g['id'],g['round_no']));c.execute('DELETE FROM match_scores WHERE game_id=? AND round_no=?',(g['id'],g['round_no']))
       if rn>=total_rounds(g):
        c.execute("UPDATE games SET status='finished',answer='',memory=? WHERE id=?",(json.dumps(mm,ensure_ascii=False),g['id']));record_game_completion(c,g)
       else:c.execute("UPDATE games SET round_no=?,answer='',memory=? WHERE id=?",(rn,json.dumps(mm,ensure_ascii=False),g['id']))
      return self.J({'ok':True,'name':target['name'],'advanced':True})
     with cn() as c:
      if g['status']=='lobby':c.execute('DELETE FROM players WHERE id=? AND game_id=?',(pid,g['id']))
      else:c.execute('UPDATE players SET active=0 WHERE id=? AND game_id=?',(pid,g['id']))
     return self.J({'ok':True,'name':target['name']})
  if act=='tiebreak':
   # Serialize host retries and stale clicks. A complete subject cycle gives everyone
   # the same number of guesses; callbacks/bonus points are disabled for this cycle.
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    g=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    if not can_tiebreak(g,ps):return self.J({'error':'tiebreak_unavailable'},409)
    if str(d.get('image_run'))!=str(g['image_run']):return self.J({'error':'stale_image_run'},409)
    if not free_play() and g['access_kind']!='crazygames' and os.getenv('OPENAI_API_KEY','').strip():budget.resume(c,g['id'])
    active=[p for p in ps if p['active']];start=total_rounds(g)
    tb={'sets':tie_data(g).get('sets',0)+1,'start':start,'end':start+len(active),
        'order':[p['id'] for p in active],'contenders':[p['id'] for p in winners(g,ps)]}
    c.execute("UPDATE games SET status='playing',round_no=?,answer='',tiebreak=?,image_run=image_run+1 WHERE id=?",(start,json.dumps(tb),g['id']))
    c.execute('DELETE FROM image_jobs WHERE game_id=?',(g['id'],))
    c.execute('DELETE FROM hero_scenes WHERE game_id=?',(g['id'],))
    c.execute('DELETE FROM instant_scenes WHERE game_id=?',(g['id'],))
   return self.J({'ok':True})
  if act=='replay':
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    current=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    if not current or current['status']!='finished':return self.J({'error':'not_finished'},409)
    entitlement=''
    if commerce.enabled(USE_PG) and current['access_kind']!='crazygames':entitlement=commerce.allocate_replay(c,current['owner_key'])
    if not free_play() and g['access_kind']!='crazygames' and os.getenv('OPENAI_API_KEY','').strip():budget.admit(c,g['id'],fresh=True,access_kind='paid' if entitlement else current['access_kind'],entitlement_id=entitlement)
    c.execute("UPDATE games SET status='lobby',round_no=0,answer='',memory='[]',custom_questions='[]',tiebreak='{}',image_run=image_run+1,access_kind=CASE WHEN ?<>'' THEN 'paid' ELSE access_kind END,entitlement_id=CASE WHEN ?<>'' THEN ? ELSE entitlement_id END,max_rounds=CASE WHEN ?<>'' THEN 18 ELSE max_rounds END,rounds=CASE WHEN ?<>'' AND rounds>18 THEN 18 ELSE rounds END WHERE id=? AND status='finished'",(entitlement,entitlement,entitlement,entitlement,entitlement,g['id']))
    c.execute('DELETE FROM players WHERE game_id=? AND active=0',(g['id'],));c.execute('UPDATE players SET score=0,last_seen=? WHERE game_id=?',(now(),g['id']))
    for table in ('guesses','image_jobs','hero_scenes','instant_scenes','round_scores','match_answers','match_scores','chat_messages'):
     c.execute('DELETE FROM '+table+' WHERE game_id=?',(g['id'],))
   fresh=game(g['code'])
   Thread(target=prepare_pack_async,args=(g['id'],effective_topics(fresh),fresh['custom_context'],int(fresh['spice'] or 1),game_language(fresh)),daemon=True).start()
   return self.J({'ok':True})
  if act=='settings':
   if g['status']!='lobby':return self.J({'error':'already_started'},409)
   ts=d.get('topics',[])
   if not isinstance(ts,list):ts=[]
   ts=[str(x)[:60] for x in ts[:12]]
   ctx=str(d.get('context','')).strip()[:700];prize=str(d.get('prize','')).strip()[:180];round_limit=int(g['max_rounds'] or 30);rounds=max(6,min(round_limit,int(d.get('rounds',g['rounds']) or 12)));language=normalize_language(d.get('language',game_language(g)))
   try:sp=max(1,min(3,int(d.get('spice',g['spice']) or 1)))
   except:sp=int(g['spice'] or 1)
   with cn() as c:cg_room=crazygames_room(c,g)
   if cg_room:ts=[t for t in ts if t not in ADULT_TOPICS];ctx='';prize='';sp=1
   adult=adult_required(ts,sp)
   if adult and not d.get('adults_confirmed'):return self.J({'error':'adults_confirmation_required'},400)
   with cn() as c:c.execute('UPDATE games SET topics=?,custom_context=?,spice=?,prize=?,rounds=?,custom_questions=?,adults_confirmed=?,language=? WHERE id=?',(json.dumps(ts,ensure_ascii=False),ctx,sp,prize,rounds,'[]',1 if adult else 0,language,g['id']))
   fresh=game(g['code']);Thread(target=prepare_pack_async,args=(g['id'],effective_topics(fresh),ctx,sp,language),daemon=True).start();return self.J({'ok':True,'language':language})
  if act=='profile':
   me=next((x for x in ps if x['token']==d.get('token')),None)
   if not me:return self.J({'error':'player_not_found'},404)
   gender=d.get('gender',me['gender']);avatar=d.get('avatar',me['avatar'])
   if avatar not in AVATARS:return self.J({'error':'invalid_avatar'},400)
   if gender not in ('male','female','unspecified'):return self.J({'error':'invalid_gender'},400)
   with cn() as c:c.execute('UPDATE players SET gender=?,avatar=? WHERE id=?',(gender,avatar,me['id']))
   return self.J({'ok':True})
  if act=='portrait':
   me=next((x for x in ps if x['token']==tok and x['active']),None)
   ev=mipo_events.settings(g)
   if not me or not free_play() or g['access_kind']=='crazygames' or (ev and not ev.get('ai')):return self.J({'error':'unavailable'},403)
   if g['status']!='lobby' or d.get('consent') is not True:return self.J({'error':'lobby_consent_required'},400)
   status=mipo_avatars.submit(cn,g,me['id'],d.get('data_url'))
   return self.J({'ok':True} if status==202 else {'error':'portrait_unavailable'},status)
  if act=='photo':
   if mipo_events.settings(g).get('ai'):return self.J({'error':'portrait_only'},403)
   me=next((x for x in ps if x['token']==d.get('token')),None);data=d.get('data_url','')
   if not me:return self.J({'error':'player_not_found'},404)
   with cn() as c:cg_room=crazygames_room(c,g)
   if cg_room:return self.J({'error':'photos_disabled_on_crazygames'},403)
   if not d.get('consent'):return self.J({'error':'consent_required'},400)
   if not isinstance(data,str) or not data.startswith('data:image/'):return self.J({'error':'invalid_image'},400)
   if len(data)>5_600_000:return self.J({'error':'image_too_large'},400)
   try:decode_image(data)
   except Exception:return self.J({'error':'invalid_image'},400)
   try:
    # Save the original photo first and respond immediately. Portrait preprocessing
    # is best-effort background work and must never make the lobby or room unavailable.
    with cn() as c:c.execute('UPDATE players SET photo_data=?,photo_consent=1,photo_revision=photo_revision+1 WHERE id=?',(data,me['id']))
    if LEGACY_INSTANT_IMAGES:VISUAL_POOL.submit(_portrait_worker,me['id'],data)
   except Exception as e:
    print('photo save db error',type(e).__name__,flush=True);return self.J({'error':'photo_save_failed'},503)
   return self.J({'ok':True,'bytes':len(data),'photo_ready':True,'has_photo':True,'portrait':'processing' if LEGACY_INSTANT_IMAGES else 'not_needed'})
  if act=='topicvote':
   me=next((x for x in ps if x['token']==d.get('token')),None);topic=str(d.get('topic','')).strip()[:80]
   if not me or g['status']!='lobby':return self.J({'error':'not_allowed'},403)
   if topic not in TOPICS:return self.J({'error':'invalid_topic'},400)
   with cn() as c:cg_room=crazygames_room(c,g)
   if cg_room and topic in ADULT_TOPICS:return self.J({'error':'adult_content_disabled_on_crazygames'},403)
   if topic in ADULT_TOPICS and not int(g['adults_confirmed'] or 0):return self.J({'error':'adults_confirmation_required'},409)
   with cn() as c:
    old=c.execute('SELECT 1 FROM topic_votes WHERE game_id=? AND player_id=? AND topic=?',(g['id'],me['id'],topic)).fetchone()
    if old:c.execute('DELETE FROM topic_votes WHERE game_id=? AND player_id=? AND topic=?',(g['id'],me['id'],topic))
    else:
     count=c.execute('SELECT COUNT(*) AS n FROM topic_votes WHERE game_id=? AND player_id=?',(g['id'],me['id'])).fetchone()['n']
     if count>=6:return self.J({'error':'max_topics'},409)
     c.execute('INSERT INTO topic_votes(game_id,player_id,topic) VALUES(?,?,?)',(g['id'],me['id'],topic))
   return self.J({'ok':True})
  if act=='adultconfirm':
   me=next((x for x in ps if x['token']==d.get('token')),None)
   if not me:return self.J({'error':'forbidden'},403)
   if d.get('confirmed') is not True:return self.J({'error':'adults_confirmation_required'},400)
   with cn() as c:c.execute('UPDATE players SET adult_confirmed=1 WHERE id=?',(me['id'],))
   return self.J({'ok':True})
  if act=='start':
   if g['access_kind']=='pending_payment':
    with cn() as c:
     order=c.execute("SELECT o.id FROM commerce_orders o JOIN commerce_entitlements e ON e.order_id=o.id WHERE o.target_game_id=? AND o.owner_key=? AND o.status='paid' AND e.games_remaining>0 ORDER BY o.created LIMIT 1",(g['id'],g['owner_key'])).fetchone()
    if order:
     host=min(ps,key=lambda player:player['id'],default=None)
     if host:apply_purchase_to_room(g['id'],order['id'],host['client_id'])
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    current=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    if not current or current['status']!='lobby':return self.J({'error':'already_started'},409)
    if free_play() and current['access_kind'] in ('pending_payment','trial'):
     c.execute("UPDATE games SET access_kind='free',max_rounds=30,ai_images_enabled=0 WHERE id=?",(g['id'],))
    elif current['access_kind']=='pending_payment':return self.J({'error':'payment_required'},402)
    active=[x for x in _players(c,g['id']) if int(x['active'] if x['active'] is not None else 1)==1]
    if len(active)<2:return self.J({'error':'need_2'},409)
    selected=topics(current);vote_rows=c.execute('SELECT topic,COUNT(*) AS n FROM topic_votes WHERE game_id=? GROUP BY topic ORDER BY n DESC,topic',(g['id'],)).fetchall()
    for row in vote_rows:
     if row['topic'] not in selected:selected.append(row['topic'])
    if adult_required(selected[:10],current['spice']) and any(not x['adult_confirmed'] for x in active):return self.J({'error':'adults_confirmation_required'},409)
    # Tailored questions are prepared in the lobby; starting stays a single CAS.
    pack=_clean_pack(custom_questions(current))
    cur=c.execute("UPDATE games SET status='playing',round_no=0,answer='',memory='[]',custom_questions=?,image_run=image_run+1 WHERE id=? AND status='lobby'",(json.dumps(pack,ensure_ascii=False),g['id']))
    if getattr(cur,'rowcount',0)!=1:return self.J({'error':'already_started'},409)
    for table in ('guesses','image_jobs','hero_scenes','instant_scenes','round_scores','match_answers','match_scores'):
     c.execute('DELETE FROM '+table+' WHERE game_id=?',(g['id'],))
    analytics.record(c,'game_started',g['owner_key'] or g['host'],g['id'],{'access':g['access_kind'],'rounds':total_rounds(current)})
   return self.J({'ok':True,'tailored_questions':len(pack)})
  if act in ('answer','guess') and round_expired(g):return self.J({'error':'round_expired'},409)
  if act=='answer':
   me=next((x for x in ps if x['token']==d.get('token')),None);ans=str(d.get('answer',''))[:160]
   if not me or not sub or me['id']!=sub['id']:return self.J({'error':'subject_only'},403)
   if g['access_kind']=='crazygames' and ans.startswith('OTHER::'):return self.J({'error':'custom_answers_disabled_on_crazygames'},403)
   if ans.startswith('OTHER::'):
    custom=ans[7:].strip()
    if other_label(game_language(g)) not in opts or len(custom)<1:return self.J({'error':'invalid_answer'},400)
    ans='OTHER::'+custom[:120]
   elif ans not in opts:return self.J({'error':'invalid_answer'},400)
   with cn() as c:
    cur=c.execute("UPDATE games SET answer=? WHERE id=? AND answer='' AND status='playing' AND image_run=? AND round_no=? AND EXISTS(SELECT 1 FROM players WHERE id=? AND active=1) AND EXISTS(SELECT 1 FROM round_clocks WHERE game_id=games.id AND image_run=games.image_run AND round_no=games.round_no AND deadline>?)",(ans,g['id'],g['image_run'],g['round_no'],me['id'],time.time()))
    changed=getattr(cur,'rowcount',0)==1
    if changed:capture_speed(c,g,me['id'])
    if not changed:
     old=c.execute('SELECT answer,image_run,round_no,status FROM games WHERE id=?',(g['id'],)).fetchone()
     if not old or old['status']!='playing' or old['image_run']!=g['image_run'] or old['round_no']!=g['round_no']:return self.J({'error':'stale_round'},409)
     return self.J({'ok':True,'locked':True,'answer_saved':bool(old['answer'])})
   schedule_image_after_action(g['id'])
   return self.J({'ok':True})
  if act=='guess':
   me=next((x for x in ps if x['token']==d.get('token')),None);guess=str(d.get('guess',''))[:120]
   if not me or not sub or me['id']==sub['id']:return self.J({'error':'invalid_player'},403)
   if guess not in opts:return self.J({'error':'invalid_guess'},400)
   with cn() as c:
    if not USE_PG:c.execute('BEGIN IMMEDIATE')
    current=c.execute('SELECT * FROM games WHERE id=?'+(' FOR UPDATE' if USE_PG else ''),(g['id'],)).fetchone()
    if current['status']!='playing' or current['round_no']!=g['round_no'] or current['image_run']!=g['image_run']:return self.J({'error':'stale_round'},409)
    if round_expired(current):return self.J({'error':'round_expired'},409)
    ps=_players(c,g['id']);g=current
    if not any(p['id']==me['id'] and p['active'] for p in ps):return self.J({'error':'invalid_player'},403)
    if USE_PG:c.execute('INSERT INTO guesses(game_id,round_no,player_id,guess) VALUES(?,?,?,?) ON CONFLICT(game_id,round_no,player_id) DO NOTHING',(g['id'],g['round_no'],me['id'],guess))
    else:c.execute('INSERT OR IGNORE INTO guesses(game_id,round_no,player_id,guess) VALUES(?,?,?,?)',(g['id'],g['round_no'],me['id'],guess))
    capture_speed(c,g,me['id'])
    rows=c.execute('SELECT player_id,guess FROM guesses WHERE game_id=? AND round_no=?',(g['id'],g['round_no'])).fetchall()
    active_ids={x['id'] for x in ps if int(x['active'] if x['active'] is not None else 1)==1}
    need=len([x for x in ps if sub and x['id']!=sub['id'] and x['id'] in active_ids])
    if g['answer'] and len([r for r in rows if r['player_id'] in active_ids])>=need:
     if USE_PG:claimed=c.execute('INSERT INTO round_scores(game_id,round_no,created) VALUES(?,?,?) ON CONFLICT(game_id,round_no) DO NOTHING RETURNING round_no',(g['id'],g['round_no'],now())).fetchone()
     else:
      cur=c.execute('INSERT OR IGNORE INTO round_scores(game_id,round_no,created) VALUES(?,?,?)',(g['id'],g['round_no'],now()));claimed=True if getattr(cur,'rowcount',0)==1 else None
     if claimed:
      for r in rows:
       if r['player_id'] in active_ids and r['guess']==(other_label(game_language(g)) if str(g['answer']).startswith('OTHER::') else g['answer']):c.execute('UPDATE players SET score=score+? WHERE id=?',(round_points(g),r['player_id']))
   fresh=players(g['id'])
   return self.J({'ok':True,'scores':{x['name']:x['score'] for x in fresh}})
  if act=='matchanswer' and g['access_kind']=='crazygames':return self.J({'error':'custom_answers_disabled_on_crazygames'},403)
  if act=='matchanswer':
   return self.J({'error':'not_allowed'},403)
  if act in ('hero','finalhero'):
   rn=99 if act=='finalhero' else int(g['round_no'])
   if d.get('image_run') is not None and str(d['image_run'])!=str(g['image_run']):return self.J({'error':'stale_image_run'},409)
   if act=='hero' and d.get('round') is not None and str(d['round'])!=str(rn):return self.J({'error':'stale_round'},409)
   if d.get('retry'):
    with cn() as c:
     c.execute("DELETE FROM image_jobs WHERE game_id=? AND image_run=? AND round_no=? AND status='failed'",(g['id'],g['image_run'],rn))
   result=prepare_hero_async(g['id'],rn,g['image_run'])
   return self.J({'ok':True,'status':result,'image':image_url(g,rn) if result=='ready' else None},202 if result in ('queued','running') else 200)
  if act=='skip':
   mm=mem(g);mm.append({'round':g['round_no'],'subject':sub['name'] if sub else '','question':text,'question_key':round_question_key(g,ps,text),'answer':'SKIPPED','type':'skip'});rn=int(g['round_no'])+1
   remember_question(ps,text,round_question_key(g,ps,text))
   with cn() as c:
    c.execute('DELETE FROM guesses WHERE game_id=? AND round_no=?',(g['id'],g['round_no']))
    c.execute('DELETE FROM players WHERE game_id=? AND active=0',(g['id'],))
    remaining=c.execute('SELECT COUNT(*) AS n FROM players WHERE game_id=?',(g['id'],)).fetchone()['n']
    if rn>=total_rounds(g) or remaining<2:
     c.execute("UPDATE games SET status='finished',answer='',memory=? WHERE id=?",(json.dumps(mm,ensure_ascii=False),g['id']));record_game_completion(c,g)
    else:c.execute("UPDATE games SET round_no=?,answer='',memory=? WHERE id=?",(rn,json.dumps(mm,ensure_ascii=False),g['id']))
   return self.J({'ok':True,'skipped':True})
  if act=='next':
   if d.get('round',g['round_no'])!=g['round_no'] or d.get('image_run',g['image_run'])!=g['image_run']:return self.J({'error':'stale_round'},409)
   expired=round_expired(g)
   with cn() as c:
    saved=c.execute('SELECT player_id,guess FROM guesses WHERE game_id=? AND round_no=?',(g['id'],g['round_no'])).fetchall()
   ensure_round_score(g,ps,{r['player_id']:r['guess'] for r in saved},sub)
   with cn() as c:
    gs=c.execute('SELECT player_id,guess FROM guesses WHERE game_id=? AND round_no=?',(g['id'],g['round_no'])).fetchall()
    active_ids={x['id'] for x in ps if int(x['active'] if x['active'] is not None else 1)==1}
    need=len([x for x in ps if sub and x['id']!=sub['id'] and x['id'] in active_ids])
    if not expired and (not g['answer'] or len([r for r in gs if r['player_id'] in active_ids])<need):return self.J({'error':'not_ready'},409)
    analytics.record(c,'round_completed',g['owner_key'] or g['host'],g['id'],{'round':int(g['round_no'])+1,'players':len(active_ids)})
    clean_answer=(str(g['answer'])[7:] if str(g['answer']).startswith('OTHER::') else g['answer']);mm=mem(g);mm.append({'round':g['round_no'],'subject':sub['name'],'question':text,'question_key':round_question_key(g,ps,text),'answer':clean_answer,'type':typ,'correct_guesser_ids':[r['player_id'] for r in gs if r['guess']==(other_label(game_language(g)) if str(g['answer']).startswith('OTHER::') else g['answer'])]});rn=int(g['round_no'])+1
    c.execute('DELETE FROM players WHERE game_id=? AND active=0',(g['id'],))
    remaining=c.execute('SELECT COUNT(*) AS n FROM players WHERE game_id=?',(g['id'],)).fetchone()['n']
    if rn>=total_rounds(g) or remaining<2:
     c.execute("UPDATE games SET status='finished',memory=? WHERE id=?",(json.dumps(mm,ensure_ascii=False),g['id']));record_game_completion(c,g)
    else:c.execute("UPDATE games SET round_no=?,answer='',memory=? WHERE id=?",(rn,json.dumps(mm,ensure_ascii=False),g['id']))
   remember_question(ps,text,round_question_key(g,ps,text))
   return self.J({'ok':True})
  return self.J({'error':'not_found'},404)
 def log_message(self,*a):pass
def _background_startup():
 if free_play():return mipo_avatars.maintain(cn)
 try:
  if LEGACY_INSTANT_IMAGES:instant.warm()
  warm_image_runtime();image_jobs.recover(cn,generate_many)
 except Exception as e:print('background startup failed',type(e).__name__,flush=True)
def run():
 # Bind the HTTP port before loading the optional image runtime. On Render this
 # makes /health and the landing page available while the heavy model warms.
 init();ThreadingHTTPServer.request_queue_size=64;server=ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','5000'))),H)
 Thread(target=_background_startup,daemon=True).start();server.serve_forever()


