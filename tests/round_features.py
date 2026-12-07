"""Exercise timed rounds and avatar persistence through the real HTTP handlers."""
import json,os,sys,tempfile,threading,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
tmp=tempfile.TemporaryDirectory();os.environ['DATABASE_PATH']=str(Path(tmp.name)/'game.db');os.environ.pop('DATABASE_URL',None);os.environ.pop('OPENAI_API_KEY',None);os.environ['MIPO_FREE_PLAY']='1'
import kyc_server as k
k.prepare_pack_async=lambda *args:None
k.init();server=k.ThreadingHTTPServer(('127.0.0.1',0),k.H);threading.Thread(target=server.serve_forever,daemon=True).start()
def call(path,body=None,status=200):
 req=Request(f'http://127.0.0.1:{server.server_port}'+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
 try:
  with urlopen(req,timeout=8) as r:code=r.status;data=json.load(r)
 except HTTPError as e:code=e.code;data=json.load(e)
 assert code==status,(path,code,data)
 return data
try:
 a=call('/api/create',{'name':'A','rounds':18,'language':'en'});code=a['code'];b=call('/api/join',{'code':code,'name':'B'});c=call('/api/join',{'code':code,'name':'C'});tokens={'A':a['token'],'B':b['token'],'C':c['token']}
 def post(action,data,status=200):return call('/api/'+code+'/'+action,data,status)
 def state():return call('/api/state/'+code+'?token='+a['token']+'&host='+a['host'])
 post('profile',{'token':b['token'],'avatar':'🦊'})
 assert next(x for x in state()['players'] if x['name']=='B')['avatar']=='🦊'
 post('profile',{'token':b['token'],'avatar':'<script>'},400)
 post('profile',{'token':'wrong','avatar':'🐼'},404)
 post('start',{'host':a['host']})
 st=state();deadline=st['deadline'];assert 28<deadline-time.time()<=30
 assert state()['deadline']==deadline
 gid=k.game(code)['id']
 # Advance to the fifth round to exercise the bonus.
 for i in range(4):post('skip',{'host':a['host']})
 st=state();assert st['round_points']==3
 subject=st['subject']['name'];guessers=[n for n in tokens if n!=subject]
 post('answer',{'token':tokens[subject],'answer':st['options'][0]})
 post('guess',{'token':tokens[guessers[0]],'guess':st['options'][0]})
 assert not state()['reveal']
 with k.cn() as db:db.execute('UPDATE round_clocks SET deadline=? WHERE game_id=?',(time.time()-1,gid))
 st=state();assert st['reveal'] and st['timed_out']
 assert next(x for x in st['players'] if x['name']==guessers[0])['score']==3
 post('guess',{'token':tokens[guessers[1]],'guess':st['options'][0]},409)
 assert next(x for x in state()['players'] if x['name']==guessers[0])['score']==3
 post('next',{'host':a['host']});st=state();assert st['round_points']==1 and not st['timed_out']
 # Missing subject answer must not stall the room or award invented points.
 with k.cn() as db:db.execute('UPDATE round_clocks SET deadline=? WHERE game_id=?',(time.time()-1,gid))
 st=state();assert st['reveal'] and not st['answer']
 post('answer',{'token':tokens[st['subject']['name']],'answer':st['options'][0]},409)
 post('next',{'host':a['host']});assert state()['round']==6
 print('PASS: shared deadline, expiry, bonus scoring once, missing answers, avatars')
finally:server.shutdown();server.server_close();tmp.cleanup()
