"""YantraSaathi prototype API. Python 3.10+, standard library only.
Staging authentication is test-only and is not approved for production use.
"""
import datetime as dt
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DB_PATH = os.environ.get('YS_DB', str(ROOT / 'yantrasaathi-demo.sqlite3'))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
ACTIVE = ('requested', 'accepted', 'in_use', 'return_requested')
DEFAULT_POLICY = {'small_max_acres': 5, 'medium_max_acres': 10,
                  'small_factor': 0.9, 'medium_factor': 1.0,
                  'large_factor': 1.1, 'priority_discount': 0.5,
                  'fpo_discount': 0.1}

class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def check(condition, message, status=400):
    if not condition:
        raise ApiError(message, status)

def now():
    return dt.datetime.now(IST)

def connect():
    db = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def obj(row):
    return dict(row) if row else None

def text(data, key, maximum=200, required=False):
    value = data.get(key, '')
    check(isinstance(value, str), f'{key}: text required')
    value = value.strip()
    check(len(value) <= maximum and (value or not required), f'{key}: invalid length')
    return value

def number(data, key, lo, hi, default=None):
    raw = data.get(key, default)
    check(not isinstance(raw, bool), f'{key}: invalid number')
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ApiError(f'{key}: number required')
    check(math.isfinite(value) and lo <= value <= hi, f'{key}: out of range')
    return value

def audit(db, actor, action, target):
    db.execute('INSERT INTO audit(actor,action,target,created) VALUES(?,?,?,?)',
               (actor, action, str(target), now().isoformat()))

def initialize():
    db = connect()
    db.executescript('''
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS users(
      id TEXT PRIMARY KEY, role TEXT NOT NULL, name TEXT NOT NULL,
      mobile TEXT DEFAULT '', profile TEXT NOT NULL DEFAULT '{}',
      deleted INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS sessions(
      token_hash TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), expires TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS auth_challenges(
      id TEXT PRIMARY KEY, mobile TEXT NOT NULL, otp_hash TEXT NOT NULL,
      created TEXT NOT NULL, expires TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
      consumed INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS auth_challenge_mobile ON auth_challenges(mobile,created);
    CREATE TABLE IF NOT EXISTS admin_totp_uses(
      user_id TEXT NOT NULL, counter INTEGER NOT NULL, used TEXT NOT NULL,
      PRIMARY KEY(user_id,counter));
    CREATE TABLE IF NOT EXISTS machines(
      id TEXT PRIMARY KEY, owner_id TEXT REFERENCES users(id), type TEXT NOT NULL,
      title TEXT NOT NULL, centre TEXT NOT NULL, lat REAL NOT NULL, lng REAL NOT NULL,
      rate_paise INTEGER NOT NULL, delivery_paise INTEGER NOT NULL,
      active INTEGER NOT NULL DEFAULT 1, approved INTEGER NOT NULL DEFAULT 0,
      details TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS bookings(
      id TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), machine_id TEXT REFERENCES machines(id),
      start TEXT NOT NULL, end TEXT NOT NULL, hours REAL NOT NULL, acres REAL NOT NULL,
      mode TEXT NOT NULL, address TEXT NOT NULL, status TEXT NOT NULL,
      quote TEXT NOT NULL, request_key TEXT NOT NULL UNIQUE,
      rating INTEGER, created TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS booking_schedule ON bookings(machine_id,start,end,status);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS audit(
      id INTEGER PRIMARY KEY,actor TEXT,action TEXT,target TEXT,created TEXT);
    ''')
    db.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',
               ('pricing', json.dumps(DEFAULT_POLICY)))
    farmer = {'address': 'Demo address only', 'pin': '560001', 'state': 'Karnataka',
              'district': 'Bengaluru Urban', 'land_acres': 3, 'consent': True,
              'income': '', 'aadhaar4': '', 'category': 'General',
              'gender': 'Not disclosed', 'fpo': False}
    for uid, role, name, profile in [
        ('demo-customer', 'customer', 'Demo farmer', farmer),
        ('demo-owner', 'owner', 'Demo machine owner', {}),
        ('demo-admin', 'admin', 'Demo administrator', {})]:
        db.execute('INSERT OR IGNORE INTO users(id,role,name,mobile,profile) VALUES(?,?,?,?,?)',
                   (uid, role, name, '9000000000', json.dumps(profile)))
    catalog = json.loads((ROOT / 'data/catalog.json').read_text(encoding='utf-8'))
    for i, item in enumerate(catalog):
        db.execute('''INSERT OR IGNORE INTO machines
          (id,owner_id,type,title,centre,lat,lng,rate_paise,delivery_paise,approved,details)
          VALUES(?,?,?,?,?,?,?,?,?,1,?)''',
          (f'demo-machine-{i+1}', 'demo-owner', item['id'], item['name'],
           ['Bengaluru North Demo Centre', 'Bengaluru East Demo Centre'][i % 2],
           12.97 + (i % 5)*0.013, 77.59 + (i % 4)*0.014,
           item['hourly_inr']*100, 30000, item['basis']))
    db.close()

def require_role(user, *roles):
    check(user['role'] in roles, 'Not authorized for this role', 403)

def authenticate(db, token):
    hashed = hashlib.sha256(token.encode()).hexdigest()
    user = db.execute('''SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
       WHERE s.token_hash=? AND s.expires>? AND u.deleted=0
         AND (?!='staging' OR u.id NOT LIKE 'demo-%')''',
       (hashed, now().isoformat(), os.environ.get('YS_AUTH_MODE','demo'))).fetchone()
    check(user is not None, 'Please sign in again', 401)
    return dict(user)

def public_user(user):
    return {k: user[k] for k in ('id', 'role', 'name', 'mobile')} | {
        'profile': json.loads(user['profile'])}

def login(db, data, pin):
    check(bool(pin), 'Demo login disabled: set YS_DEMO_PIN on the server', 503)
    supplied = text(data, 'pin', 100, True)
    check(hmac.compare_digest(supplied.encode('utf-8'), pin.encode('utf-8')), 'Invalid demo PIN', 401)
    role = text(data, 'role', 20, True)
    check(role in ('customer', 'owner', 'admin'), 'Invalid role')
    mobile = text(data, 'mobile', 10)
    check(not mobile or re.fullmatch(r'[6-9]\d{9}', mobile), 'Use a fictional 10-digit Indian-format mobile')
    check(not mobile or role!='admin', 'Administrator uses the shared demo account')
    uid = 'demo-' + role + ('-' + mobile if mobile else '')
    if mobile:
        db.execute('INSERT OR IGNORE INTO users(id,role,name,mobile,profile) VALUES(?,?,?,?,?)',
                   (uid,role,'Demo '+role,mobile,'{}'))
    user = obj(db.execute('SELECT * FROM users WHERE id=? AND deleted=0', (uid,)).fetchone())
    check(user is not None, 'Demo account deleted; reset the test database to recreate it', 404)
    token = secrets.token_urlsafe(32)
    db.execute('DELETE FROM sessions WHERE expires<=?', (now().isoformat(),))
    db.execute('INSERT INTO sessions VALUES(?,?,?)',
               (hashlib.sha256(token.encode()).hexdigest(), uid,
                (now()+dt.timedelta(hours=8)).isoformat()))
    audit(db, uid, 'demo_login', role)
    return {'token': token, 'user': public_user(user)}

def save_profile(db, user, data):
    require_role(user, 'customer')
    name = text(data, 'name', 100, True)
    mobile = text(data, 'mobile', 10, True)
    check(re.fullmatch(r'[6-9]\d{9}', mobile), 'A 10-digit Indian mobile number is required')
    pin = text(data, 'pin', 6, True)
    check(re.fullmatch(r'[1-9]\d{5}', pin), 'A six-digit PIN code is required')
    aadhaar = text(data, 'aadhaar4', 4)
    check(not aadhaar or re.fullmatch(r'\d{4}', aadhaar), 'Only the last four Aadhaar digits are allowed')
    state, district = text(data, 'state', 80, True), text(data, 'district', 80, True)
    districts = json.loads((ROOT / 'data/districts.json').read_text(encoding='utf-8'))
    check(state in districts and district in districts[state], 'Choose a listed state and district')
    check(data.get('consent') is True, 'Explicit data-use consent is required')
    profile = {'address': text(data, 'address', 400, True), 'pin': pin,
        'state': state, 'district': district, 'aadhaar4': aadhaar,
        'land_acres': number(data, 'land_acres', 0.01, 100000),
        'income': text(data, 'income', 40), 'consent': True,
        'category': text(data, 'category', 30), 'gender': text(data, 'gender', 30),
        'fpo': data.get('fpo') is True}
    check(profile['category'] in ('General','OBC','SC','ST','Not disclosed'), 'Invalid category')
    check(profile['gender'] in ('Woman','Man','Other','Not disclosed'), 'Invalid gender option')
    check(mobile == user['mobile'], 'Verified mobile number cannot be changed here; use account recovery')
    db.execute('UPDATE users SET name=?,profile=? WHERE id=?',
               (name, json.dumps(profile), user['id']))
    audit(db, user['id'], 'profile_updated', user['id'])
    return public_user(obj(db.execute('SELECT * FROM users WHERE id=?',(user['id'],)).fetchone()))


def window(data):
    try:
        day = dt.date.fromisoformat(text(data, 'date', 10, True))
    except ValueError:
        raise ApiError('Date must be YYYY-MM-DD')
    today = now().date()
    check(today <= day < today+dt.timedelta(days=14), 'Choose today or one of the next 13 days (IST)')
    hour = number(data, 'hour', 0, 23)
    check(hour.is_integer(), 'Start hour must be a whole hour')
    hours = number(data, 'hours', 0.5, 12)
    check((hours*2).is_integer(), 'Use half-hour increments')
    start = dt.datetime.combine(day, dt.time(int(hour)), IST)
    end = start + dt.timedelta(hours=hours)
    check(start > now(), 'Start time must be in the future (IST)')
    check(end <= dt.datetime.combine(today+dt.timedelta(days=14), dt.time(0), IST),
          'Rental must finish within the 14-day booking window')
    return start, end, hours

def available(db, mid, start, end):
    return not db.execute('''SELECT 1 FROM bookings WHERE machine_id=? AND
      (status IN ('in_use','return_requested') OR
       (status IN ('requested','accepted') AND start<? AND end>?)) LIMIT 1''',
       (mid, end.isoformat(), start.isoformat())).fetchone()

def distance(lat1, lng1, lat2, lng2):
    a, b = math.radians(lat1), math.radians(lat2)
    x = math.sin((b-a)/2)**2 + math.cos(a)*math.cos(b)*math.sin(math.radians(lng2-lng1)/2)**2
    return 6371*2*math.asin(min(1, math.sqrt(x)))

def list_machines(db, user, data):
    own = data.get('own') == '1'
    if own:
        require_role(user, 'owner', 'admin')
    lat = number(data, 'lat', -90, 90, 12.9716)
    lng = number(data, 'lng', -180, 180, 77.5946)
    radius = number(data, 'radius', 1, 1000, 50)
    start = end = None
    if data.get('date'):
        start, end, _ = window(data)
    rows = db.execute('SELECT * FROM machines ORDER BY title').fetchall()
    result = []
    for row in rows:
        m = dict(row)
        if own and user['role']=='owner' and m['owner_id'] != user['id']:
            continue
        if not own and not (m['active'] and m['approved']):
            continue
        if data.get('type') and m['type'] != data['type']:
            continue
        if data.get('centre') and m['centre'] != data['centre']:
            continue
        m['distance_km'] = round(distance(lat,lng,m['lat'],m['lng']), 2)
        m['available'] = available(db, m['id'], start, end) if start else None
        if own or (m['distance_km'] <= radius and m['available'] is not False):
            result.append(m)
    return sorted(result, key=lambda m: m['distance_km'])

def make_quote(db, user, data):
    require_role(user, 'customer')
    profile = json.loads(user['profile'])
    check(profile.get('consent') and profile.get('land_acres'), 'Complete farmer registration first')
    mid = text(data, 'machine_id', 80, True)
    machine = obj(db.execute('SELECT * FROM machines WHERE id=? AND active=1 AND approved=1', (mid,)).fetchone())
    check(machine is not None, 'Machine not available', 404)
    start, end, hours = window(data)
    check(available(db, mid, start, end), 'Slot no longer available', 409)
    acres = number(data, 'acres', 0.01, 100000)
    mode = text(data, 'mode', 20, True)
    check(mode in ('pickup','delivery'), 'Choose pickup or delivery')
    address = text(data, 'address', 400, mode=='delivery')
    policy = json.loads(db.execute("SELECT value FROM settings WHERE key='pricing'").fetchone()[0])
    land = float(profile['land_acres'])
    tier = 'small' if land <= policy['small_max_acres'] else (
        'medium' if land <= policy['medium_max_acres'] else 'large')
    factor = policy[tier+'_factor']
    priority = profile.get('category') in ('SC','ST') or profile.get('gender') == 'Woman'
    discount = max(policy['priority_discount'] if priority else 0,
                   policy['fpo_discount'] if profile.get('fpo') else 0)
    base = int(round(machine['rate_paise']*hours*factor))
    saving = int(round(base*discount))
    delivery = machine['delivery_paise'] if mode=='delivery' else 0
    quote = {'base_paise': base, 'discount_paise': saving, 'delivery_paise': delivery,
             'total_paise': base-saving+delivery, 'tier': tier, 'discount_percent': discount*100,
             'hourly_paise': machine['rate_paise'], 'factor': factor,
             'sample_only': True, 'eligibility': 'self-declared, not verified',
             'tax_included': False, 'payment_status': 'not_collected'}
    return {'quote': quote, 'machine': machine, 'start': start.isoformat(),
            'end': end.isoformat(), 'hours': hours, 'acres': acres,
            'mode': mode, 'address': address}

def book(db, user, data):
    key = text(data, 'request_key', 100, True)
    require_role(user, 'customer')
    db.execute('BEGIN IMMEDIATE')
    try:
        old = db.execute('SELECT * FROM bookings WHERE request_key=?', (key,)).fetchone()
        if old:
            check(old['user_id']==user['id'], 'Request key already used', 409)
            db.commit()
            return dict(old)
        q = make_quote(db,user,data)
        expected = number(data, 'expected_total_paise', 0, 10**12)
        check(expected==q['quote']['total_paise'], 'Price changed: request a fresh quote', 409)
        bid = 'YS-' + secrets.token_hex(6).upper()
        db.execute('''INSERT INTO bookings
        (id,user_id,machine_id,start,end,hours,acres,mode,address,status,quote,request_key,created)
        VALUES(?,?,?,?,?,?,?,?,?,'requested',?,?,?)''',
        (bid,user['id'],q['machine']['id'],q['start'],q['end'],q['hours'],q['acres'],
         q['mode'],q['address'],json.dumps(q['quote']),key,now().isoformat()))
        audit(db,user['id'],'booking_created',bid)
        row = dict(db.execute('SELECT * FROM bookings WHERE id=?',(bid,)).fetchone())
        db.commit()
        return row
    except Exception:
        db.rollback()
        raise

def bookings(db, user):
    sql = '''SELECT b.*,m.title,m.type,m.owner_id,m.centre,u.name AS farmer_name,
             u.mobile AS farmer_mobile FROM bookings b JOIN machines m ON m.id=b.machine_id
             JOIN users u ON u.id=b.user_id'''
    params = ()
    if user['role']=='customer':
        sql += ' WHERE b.user_id=?'
        params = (user['id'],)
    elif user['role']=='owner':
        sql += ' WHERE m.owner_id=?'
        params = (user['id'],)
    rows = [dict(r) for r in db.execute(sql+' ORDER BY b.created DESC LIMIT 500',params)]
    for row in rows:
        row['quote'] = json.loads(row['quote'])
        row.pop('request_key', None)
        if user['role']=='admin':
            row['farmer_mobile'] = '******'+row['farmer_mobile'][-4:]
    return rows

def change_booking(db, user, bid, data):
    action = text(data,'action',30,True)
    db.execute('BEGIN IMMEDIATE')
    try:
        b = obj(db.execute('''SELECT b.*,m.owner_id FROM bookings b JOIN machines m
            ON m.id=b.machine_id WHERE b.id=?''',(bid,)).fetchone())
        check(b is not None,'Booking not found',404)
        customer = user['role']=='customer' and b['user_id']==user['id']
        owner = user['role']=='owner' and b['owner_id']==user['id']
        check(customer or owner or user['role']=='admin','Not your booking',403)
        status = b['status']
        target = None
        if action=='cancel':
            check(customer and status in ('requested','accepted') and
                  dt.datetime.fromisoformat(b['start'])>now(),'Cancellation unavailable')
            target = 'cancelled'
        elif action=='accept':
            check(owner and status=='requested','Cannot accept this booking')
            target='accepted'
        elif action=='reject':
            check(owner and status=='requested','Cannot reject this booking')
            target='rejected'
        elif action=='start':
            check(owner and status=='accepted','Cannot start this booking')
            check(not db.execute("SELECT 1 FROM bookings WHERE machine_id=? AND id!=? AND status IN ('in_use','return_requested')",
                  (b['machine_id'],bid)).fetchone(), 'Machine is still in use on another booking',409)
            target='in_use'
        elif action=='return':
            check(customer and status=='in_use','Cannot request return now')
            target='return_requested'
        elif action=='complete':
            check(owner and status=='return_requested','Return must first be requested by farmer')
            target='completed'
        elif action=='rate':
            check(customer and status=='completed' and b['rating'] is None,'Rating unavailable')
            rating = number(data,'rating',1,5)
            check(rating.is_integer(),'Choose 1 to 5 stars')
            db.execute('UPDATE bookings SET rating=? WHERE id=?',(int(rating),bid))
        else:
            raise ApiError('Unknown booking action')
        if target:
            db.execute('UPDATE bookings SET status=? WHERE id=?',(target,bid))
        audit(db,user['id'],action,bid)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {'ok': True}


def save_machine(db,user,data,mid=None):
    require_role(user,'owner','admin')
    old = obj(db.execute('SELECT * FROM machines WHERE id=?',(mid,)).fetchone()) if mid else None
    if mid:
        check(old is not None,'Machine not found',404)
        check(user['role']=='admin' or old['owner_id']==user['id'],'Not your machine',403)
    if user['role']=='admin':
        check(old is not None,'An owner must create the listing first')
        active = int(data.get('active',bool(old['active'])) is True)
        approved = int(data.get('approved',bool(old['approved'])) is True)
        db.execute('UPDATE machines SET active=?,approved=? WHERE id=?',(active,approved,mid))
    else:
        catalog = json.loads((ROOT/'data/catalog.json').read_text(encoding='utf-8'))
        kind = text(data,'type',60,True)
        check(kind in {c['id'] for c in catalog},'Unknown machine type')
        lat = number(data,'lat',-90,90)
        lng = number(data,'lng',-180,180)
        rate = number(data,'hourly_inr',1,50000)
        delivery = number(data,'delivery_inr',0,50000,0)
        values = (kind,text(data,'title',100,True),text(data,'centre',100,True),lat,lng,
                  int(round(rate*100)),int(round(delivery*100)),
                  int(data.get('active',True) is True),text(data,'details',1000,True))
        if mid:
            db.execute('''UPDATE machines SET type=?,title=?,centre=?,lat=?,lng=?,
                rate_paise=?,delivery_paise=?,active=?,details=?,approved=0 WHERE id=?''',values+(mid,))
        else:
            mid='M-'+secrets.token_hex(8)
            db.execute('''INSERT INTO machines(type,title,centre,lat,lng,rate_paise,
                delivery_paise,active,details,id,owner_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                values+(mid,user['id']))
    audit(db,user['id'],'machine_saved',mid)
    return {'id':mid}

def dashboard(db,user):
    require_role(user,'admin')
    counts = {r['status']:r['n'] for r in db.execute('SELECT status,COUNT(*) n FROM bookings GROUP BY status')}
    values = [json.loads(r['quote'])['total_paise'] for r in db.execute(
        "SELECT quote FROM bookings WHERE status NOT IN ('cancelled','rejected')")]
    users = [dict(r) for r in db.execute('SELECT id,role,name,mobile FROM users WHERE deleted=0')]
    for u in users:
        u['mobile']='******'+u['mobile'][-4:]
    return {'bookings':sum(counts.values()),'status_counts':counts,
            'registered':len(users),'users':users,'booking_value_paise':sum(values),
            'payments_collected_paise':0,
            'pending_listings':db.execute('SELECT COUNT(*) FROM machines WHERE approved=0').fetchone()[0],
            'policy':json.loads(db.execute("SELECT value FROM settings WHERE key='pricing'").fetchone()[0]),
            'audit':[dict(r) for r in db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 25')]}

def save_policy(db,user,data):
    require_role(user,'admin')
    p={}
    for k in DEFAULT_POLICY:
        p[k]=number(data,k,0,100000 if 'acres' in k else (1 if 'discount' in k else 3))
    check(p['small_max_acres']>0 and p['medium_max_acres']>p['small_max_acres'], 'Invalid land thresholds')
    check(all(p[k]>0 for k in ('small_factor','medium_factor','large_factor')), 'Factors must be positive')
    db.execute("UPDATE settings SET value=? WHERE key='pricing'",(json.dumps(p),))
    audit(db,user['id'],'pricing_policy_updated','pricing')
    return {'ok':True}

def delete_account(db,user):
    require_role(user,'customer')
    db.execute('BEGIN IMMEDIATE')
    try:
        check(not db.execute("SELECT 1 FROM bookings WHERE user_id=? AND status IN ('requested','accepted','in_use','return_requested')",(user['id'],)).fetchone(),
              'Complete or cancel active bookings before deletion')
        db.execute("UPDATE users SET name='Deleted account',mobile='',profile='{}',deleted=1 WHERE id=?",(user['id'],))
        db.execute('DELETE FROM sessions WHERE user_id=?',(user['id'],))
        db.execute("UPDATE bookings SET address='' WHERE user_id=?",(user['id'],))
        audit(db,user['id'],'account_deleted',user['id'])
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {'ok':True}

def route(db,method,path,data,token='',pin=''):
    if method=='GET' and path=='/health':
        return {'ok':True,'mode':os.environ.get('YS_AUTH_MODE','demo').upper(),'version':'0.2.0'}
    if method=='POST' and path=='/auth/request-otp':
        from auth import request_otp
        return request_otp(db,data)
    if method=='POST' and path=='/auth/verify-otp':
        from auth import verify_otp
        return verify_otp(db,data)
    if method=='POST' and path=='/demo/login':
        check(os.environ.get('YS_AUTH_MODE')=='demo' and os.environ.get('YS_DEMO_PIN'),
              'Legacy demo authentication is disabled', 404)
        return login(db,data,pin)
    user=authenticate(db,token)
    if path=='/me' and method=='GET':
        return public_user(user)
    if path=='/me' and method=='PUT':
        return save_profile(db,user,data)
    if path=='/me' and method=='DELETE':
        return delete_account(db,user)
    if path=='/logout' and method=='POST':
        db.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
        return {'ok':True}
    if path=='/machines' and method=='GET':
        return list_machines(db,user,data)
    if path=='/machines' and method=='POST':
        return save_machine(db,user,data)
    if path.startswith('/machines/') and method=='PATCH':
        return save_machine(db,user,data,path.split('/')[-1])
    if path=='/quote' and method=='POST':
        return make_quote(db,user,data)
    if path=='/bookings' and method=='POST':
        return book(db,user,data)
    if path=='/bookings' and method=='GET':
        return bookings(db,user)
    if path.startswith('/bookings/') and method=='PATCH':
        return change_booking(db,user,path.split('/')[-1],data)
    if path=='/admin' and method=='GET':
        return dashboard(db,user)
    if path=='/admin/policy' and method=='PUT':
        return save_policy(db,user,data)
    raise ApiError('Endpoint not found',404)

class Handler(BaseHTTPRequestHandler):
    server_version='YantraSaathiAPI/0.2'

    def log_message(self,*args):
        # Do not log names, tokens, phone numbers, query strings or form payloads.
        pass

    def reply(self,status,payload):
        body=json.dumps(payload,ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'")
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        db=None
        try:
            check(self.command in ('GET','POST','PUT','PATCH','DELETE'),'Method not allowed',405)
            parsed=urlparse(self.path)
            check(len(self.path)<4096,'URL too long',413)
            if self.command=='GET':
                data={k:v[-1] for k,v in parse_qs(parsed.query).items()}
            else:
                try:
                    size=int(self.headers.get('Content-Length','0'))
                except ValueError:
                    raise ApiError('Invalid Content-Length')
                check(0<=size<=32768,'Request too large',413)
                try:
                    data=json.loads(self.rfile.read(size) or b'{}')
                except (json.JSONDecodeError,UnicodeDecodeError):
                    raise ApiError('Invalid JSON')
                check(isinstance(data,dict),'JSON object required')
            auth=self.headers.get('Authorization','')
            token=auth[7:] if auth.startswith('Bearer ') else ''
            db=connect()
            result=route(db,self.command,parsed.path,data,token,os.environ.get('YS_DEMO_PIN',''))
            self.reply(200,result)
        except ApiError as exc:
            self.reply(exc.status,{'error':str(exc)})
        except sqlite3.OperationalError:
            self.reply(503,{'error':'Database busy; please retry'})
        except Exception:
            self.reply(500,{'error':'Internal demo server error'})
        finally:
            if db:
                db.close()

    do_GET=handle_request
    do_POST=handle_request
    do_PUT=handle_request
    do_PATCH=handle_request
    do_DELETE=handle_request

if __name__=='__main__':
    mode=os.environ.get('YS_AUTH_MODE','demo')
    check(mode in ('demo','staging'),'Set YS_AUTH_MODE to demo or staging')
    if mode=='demo':
        check(bool(os.environ.get('YS_DEMO_PIN')),'Set YS_DEMO_PIN before starting legacy demo mode')
    else:
        check(len(os.environ.get('YS_AUTH_PEPPER',''))>=32,'Set a random YS_AUTH_PEPPER of at least 32 characters')
        check(bool(re.fullmatch(r'\d{6}',os.environ.get('YS_STAGING_OTP',''))),
              'Set a six-digit YS_STAGING_OTP for allow-listed staging accounts')
        check(bool(os.environ.get('YS_STAGING_ACCOUNTS_JSON')),'Configure YS_STAGING_ACCOUNTS_JSON')
        from auth import _accounts
        staging_accounts = _accounts()
        check(bool(staging_accounts),'At least one staging account must be configured',503)
        admin_mobiles = [m for m,a in staging_accounts.items() if a['role']=='admin']
        if admin_mobiles:
            try:
                admin_secrets = json.loads(os.environ.get('YS_ADMIN_TOTP_SECRETS_JSON','{}'))
            except json.JSONDecodeError:
                raise ApiError('Administrator MFA configuration is invalid',503)
            check(isinstance(admin_secrets,dict) and all(admin_secrets.get(m) for m in admin_mobiles),
                  'Configure an individual TOTP secret for every staging admin',503)
    initialize()
    host=os.environ.get('YS_HOST','0.0.0.0' if os.environ.get('RENDER') else '127.0.0.1')
    port=int(os.environ.get('PORT',os.environ.get('YS_PORT','8080')))
    server=ThreadingHTTPServer((host,port),Handler)
    server.daemon_threads=True
    print(f'YantraSaathi {mode.upper()} API on {host}:{port}; test accounts only. Ctrl+C to stop.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
