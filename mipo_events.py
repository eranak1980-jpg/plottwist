"""Optional hosted events. Only the current card leaves the server."""
import json
import os

PACKS = {
    'team': [
        ('מי יהפוך ישיבה של שעה להודעה אחת?', 'Who would turn an hour-long meeting into one message?'),
        ('מי יציל מצגת שנתקעה מול הלקוח?', 'Who would rescue a frozen presentation in front of a client?'),
        ('מי יזכור את הזמנת הקפה של כולם?', 'Who remembers everyone’s coffee order?'),
        ('מי יפתח קבוצת צ׳אט רק בשביל הממים?', 'Who would start a team chat just for memes?')],
    'birthday': [
        ('מי יסגיר את מסיבת ההפתעה בטעות?', 'Who would accidentally spoil the surprise party?'),
        ('מי יכין ברכה שתגרום לכולם לבכות?', 'Who would give a toast that makes everyone cry?'),
        ('מי יגנוב את פרוסת העוגה האחרונה?', 'Who would sneak the last slice of cake?'),
        ('מי ימצא תמונת ילדות מביכה?', 'Who would dig up an embarrassing childhood photo?')],
    'party': [
        ('מי יגיע לחתונה ישר מהמסיבה?', 'Who would go straight from the party to the wedding?'),
        ('מי ימציא ריקוד לחופה?', 'Who would choreograph the wedding entrance?'),
        ('מי יוודא שהטבעות הגיעו?', 'Who would double-check the rings made it?'),
        ('מי ישתלט על המיקרופון בקריוקי?', 'Who would monopolize the karaoke mic?')],
    'family': [
        ('מי יפתח אלבום תמונות באמצע הארוחה?', 'Who would bring out old photos during dinner?'),
        ('מי ייקח הכי הרבה אוכל הביתה?', 'Who takes the most leftovers home?'),
        ('מי זוכר את כל ימי ההולדת במשפחה?', 'Who remembers every family birthday?'),
        ('מי יגלה את המתכון המשפחתי הסודי?', 'Who would reveal the secret family recipe?')]
}

def enabled():
    return os.getenv('MIPO_EVENTS') == '1'

def validate(raw, rounds):
    if not isinstance(raw, dict) or raw.get('kind') not in tuple(PACKS):
        raise ValueError
    name = raw.get('name')
    questions = raw.get('questions', [])
    if not isinstance(name,str) or not 1 <= len(name.strip()) <= 60:
        raise ValueError
    if not isinstance(questions,list) or len(questions)>min(10,rounds):
        raise ValueError
    if any(not isinstance(q,str) or not 1 <= len(q.strip()) <= 140 for q in questions):
        raise ValueError
    return json.dumps(dict(kind=raw['kind'],name=name.strip(),questions=questions,ai=raw.get('ai') is True,logo=logo_data(raw.get("logo"))),ensure_ascii=False)

def settings(game):
    return json.loads(game['event_data']) if 'event_data' in game.keys() and game['event_data'] else {}

def card(event, players, index, he):
    pack = PACKS[event['kind']]
    custom = event['questions']
    if index >= len(custom)+len(pack):
        return None
    if index < len(custom):
        question = custom[index]
    else:
        question = pack[index-len(custom)][0 if he else 1]
    return question,[p['name'] for p in players]


def logo_data(value):
    if not value:
        return ''
    import io, base64
    from PIL import Image
    if not isinstance(value,str) or len(value)>120000 or not value.startswith('data:image/jpeg;base64,'):
        raise ValueError
    try:
        with Image.open(io.BytesIO(base64.b64decode(value.split(',')[1],validate=True)),formats=['JPEG']) as im:
            if max(im.size)>400:
                raise ValueError
            result=io.BytesIO()
            im.convert('RGB').save(result,'JPEG',quality=85)
        return 'data:image/jpeg;base64,'+base64.b64encode(result.getvalue()).decode('ascii')
    except (OSError,Image.DecompressionBombError) as e:
        raise ValueError from e

def invite_png(code):
    import io, qrcode
    origin=os.getenv('RENDER_EXTERNAL_URL') or 'https://plottwist-b1du.onrender.com'
    out=io.BytesIO()
    qrcode.make(origin.rstrip('/')+'/?code='+code).save(out, format='PNG')
    return out.getvalue()

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS event_inquiries(
        reference TEXT PRIMARY KEY, created DOUBLE PRECISION, name TEXT,
        company TEXT, phone TEXT, email TEXT, event_date TEXT, participants INTEGER)""")
    for field in ('kind','notes'):
        if c.pg:
            c.execute(f"ALTER TABLE event_inquiries ADD COLUMN IF NOT EXISTS {field} TEXT DEFAULT ''")
        elif not any(r['name']==field for r in c.execute('PRAGMA table_info(event_inquiries)').fetchall()):
            c.execute(f"ALTER TABLE event_inquiries ADD COLUMN {field} TEXT DEFAULT ''")
    c.execute('CREATE INDEX IF NOT EXISTS inquiries_created ON event_inquiries(created)')

def inquiry(handler,connect):
    from datetime import date,datetime
    from zoneinfo import ZoneInfo
    import re, time, secrets
    try:
        if not handler.headers.get('Content-Type','').startswith('application/json') or not 0<int(handler.headers['Content-Length'])<=8192:
            raise ValueError
        data=handler.B()
        if not isinstance(data,dict) or data.get('website') or data.get('contact') is not True:raise ValueError
        name,company,phone,email,day=[data[k].strip() for k in ('name','company','phone','email','date')]
        kind=data.get('kind','other').strip()
        notes=data.get('notes','').strip()
        if kind not in ('team','birthday','party','family','other') or len(notes)>600:raise ValueError
        count=int(data['participants'])
        if not 2<=count<=10000 or not 2<=len(name)<=80 or len(company)>120:raise ValueError
        if not re.fullmatch(r'[+0-9() .-]{7,25}',phone) or not 7<=len(re.sub(r'\D','',phone))<=15:raise ValueError
        if len(email)>254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email):raise ValueError
        if date.fromisoformat(day)<datetime.now(ZoneInfo('Asia/Jerusalem')).date():raise ValueError
    except (ValueError,KeyError,TypeError,AttributeError,OverflowError):
        return handler.J({'error':'invalid_details'},400)
    ref=secrets.token_hex(5).upper()
    now=time.time()
    with connect() as c:
        c.execute('DELETE FROM event_inquiries WHERE created<?',(now-90*86400,))
        recent=c.execute('SELECT reference,event_date FROM event_inquiries WHERE created>? AND (email=? OR phone=?)',(now-600,email,phone)).fetchall()
        if len(recent)>=4:return handler.J({'error':'too_many'},429)
        c.execute('INSERT INTO event_inquiries(reference,created,name,company,phone,email,event_date,participants,kind,notes) VALUES(?,?,?,?,?,?,?,?,?,?)',(ref,now,name,company,phone,email,day,count,kind,notes))
    print('MIPO event inquiry received',ref,flush=True)
    return handler.J({'reference':ref},201)
