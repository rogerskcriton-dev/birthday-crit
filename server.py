#!/usr/bin/env python3
"""Personalized birthday experience with private creator dashboard."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3, json, os, secrets, hmac, time, csv, io, base64, uuid, re
from http import cookies

BASE=Path(__file__).resolve().parent; STATIC=BASE/'static'; UPLOADS=STATIC/'uploads'
DB=Path(os.environ.get('SAQSON_DB_PATH',BASE/'data'/'saqson.sqlite3'))
HOST=os.environ.get('SAQSON_HOST','0.0.0.0'); PORT=int(os.environ.get('PORT',os.environ.get('SAQSON_PORT','8080')))
PASSWORD=os.environ.get('SAQSON_ADMIN_PASSWORD',''); TOKENS={}; COOKIE='birthday_admin'
def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
@contextmanager
def db():
 DB.parent.mkdir(parents=True,exist_ok=True); c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row
 try: yield c; c.commit()
 except: c.rollback(); raise
 finally: c.close()
def init():
 with db() as c:
  c.execute('''CREATE TABLE IF NOT EXISTS visitors(id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT,contact TEXT,photos TEXT NOT NULL,answers TEXT NOT NULL DEFAULT '[]',favorite_songs TEXT NOT NULL DEFAULT '',favorite_colors TEXT NOT NULL DEFAULT '',created TEXT NOT NULL,completed INTEGER NOT NULL DEFAULT 0,admin_notes TEXT NOT NULL DEFAULT '',birth_date TEXT NOT NULL DEFAULT '',hidden INTEGER NOT NULL DEFAULT 0)''')
  c.execute('''CREATE TABLE IF NOT EXISTS songs(id TEXT PRIMARY KEY,title TEXT NOT NULL,filename TEXT NOT NULL,mime TEXT NOT NULL,created TEXT NOT NULL,lyrics TEXT NOT NULL DEFAULT '')''')
  c.execute('''CREATE TABLE IF NOT EXISTS song_events(id INTEGER PRIMARY KEY AUTOINCREMENT,song_id TEXT NOT NULL,event TEXT NOT NULL,visitor_id TEXT,created TEXT NOT NULL)''')
  c.execute('''CREATE TABLE IF NOT EXISTS song_feedback(id INTEGER PRIMARY KEY AUTOINCREMENT,song_id TEXT NOT NULL,visitor_id TEXT,visitor_name TEXT NOT NULL DEFAULT '',kind TEXT NOT NULL,comment TEXT NOT NULL DEFAULT '',created TEXT NOT NULL)''')
  songcols={r['name'] for r in c.execute('PRAGMA table_info(songs)')}
  if 'lyrics' not in songcols: c.execute("ALTER TABLE songs ADD COLUMN lyrics TEXT NOT NULL DEFAULT ''")
  cols={r['name'] for r in c.execute('PRAGMA table_info(visitors)')}
  for col,typ in [('email','TEXT'),('contact','TEXT'),('photos',"TEXT NOT NULL DEFAULT '[]'"),('answers',"TEXT NOT NULL DEFAULT '[]'"),('favorite_songs',"TEXT NOT NULL DEFAULT ''"),('favorite_colors',"TEXT NOT NULL DEFAULT ''"),('admin_notes',"TEXT NOT NULL DEFAULT ''"),('birth_date',"TEXT NOT NULL DEFAULT ''"),('hidden','INTEGER NOT NULL DEFAULT 0')]:
   if col not in cols: c.execute(f'ALTER TABLE visitors ADD COLUMN {col} {typ}')
def clean(v,n=500): return ' '.join(str(v or '').strip().split())[:n]
def jbytes(x): return json.dumps(x,ensure_ascii=False).encode()
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw): super().__init__(*a,directory=str(STATIC),**kw)
 def log_message(self,*a): pass
 def sendj(self,code,obj,headers=None):
  b=jbytes(obj); self.send_response(code); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store')
  for k,v in (headers or {}).items(): self.send_header(k,v)
  self.end_headers(); self.wfile.write(b)
 def body(self):
  n=int(self.headers.get('Content-Length','0'))
  if n>55_000_000: raise ValueError('Upload is too large. Please use smaller files.')
  return json.loads(self.rfile.read(n) or b'{}')
 def admin(self):
  jar=cookies.SimpleCookie()
  try: jar.load(self.headers.get('Cookie',''))
  except: return False
  m=jar.get(COOKIE); return bool(m and TOKENS.get(m.value,0)>time.time())
 def do_GET(self):
  p=urlparse(self.path).path
  if p=='/api/health': return self.sendj(200,{'ok':True,'app':'Birthday Surprise'})
  if p=='/api/songs':
   with db() as c: rows=c.execute('SELECT id,title,filename,lyrics FROM songs ORDER BY created DESC').fetchall()
   return self.sendj(200,{'songs':[{'id':r['id'],'title':r['title'],'url':'/uploads/songs/'+r['filename'],'lyrics':r['lyrics']} for r in rows]})
  if p=='/api/admin/me': return self.sendj(200,{'authenticated':self.admin()})
  if p.startswith('/api/admin/'):
   if not self.admin(): return self.sendj(401,{'error':'Administrator login required.'})
   if p=='/api/admin/songs':
    with db() as c: rows=c.execute('SELECT id,title,filename,created,lyrics FROM songs ORDER BY created DESC').fetchall()
    return self.sendj(200,{'songs':[dict(x) for x in rows]})
   if p=='/api/admin/song-stats':
    with db() as c:
     rows=c.execute('''SELECT s.id,s.title, SUM(CASE WHEN e.event='preview' THEN 1 ELSE 0 END) previews, SUM(CASE WHEN e.event='play' THEN 1 ELSE 0 END) plays, SUM(CASE WHEN e.event='favorite' THEN 1 ELSE 0 END) favorites, COUNT(DISTINCT CASE WHEN e.event IN ('preview','play') THEN e.visitor_id END) unique_listeners FROM songs s LEFT JOIN song_events e ON e.song_id=s.id GROUP BY s.id ORDER BY favorites DESC,previews DESC''').fetchall()
    return self.sendj(200,{'songs':[dict(x) for x in rows]})
   if p=='/api/admin/song-feedback':
    with db() as c:
     rows=c.execute('''SELECT f.id,f.song_id,s.title,f.visitor_name,f.kind,f.comment,f.created FROM song_feedback f LEFT JOIN songs s ON s.id=f.song_id ORDER BY f.created DESC LIMIT 300''').fetchall()
     counts=c.execute('''SELECT song_id,SUM(CASE WHEN kind='like' THEN 1 ELSE 0 END) likes,SUM(CASE WHEN kind='comment' THEN 1 ELSE 0 END) comments FROM song_feedback GROUP BY song_id''').fetchall()
    return self.sendj(200,{'feedback':[dict(x) for x in rows],'counts':[dict(x) for x in counts]})
   if p=='/api/admin/visitors':
    query=urlparse(self.path).query.lower(); q=''; include_hidden='include_hidden=1' in query
    import urllib.parse
    for part in query.split('&'):
     if part.startswith('q='): q=urllib.parse.unquote_plus(part[2:])
    with db() as c: rows=c.execute('SELECT * FROM visitors WHERE (lower(name) LIKE ? OR lower(coalesce(email,\'\')) LIKE ?) AND (? OR hidden=0) ORDER BY created DESC',('%'+q+'%','%'+q+'%',int(include_hidden))).fetchall()
    return self.sendj(200,{'visitors':[dict(x) for x in rows]})
   if p=='/api/admin/export.csv':
    with db() as c: rows=c.execute('SELECT name,email,contact,birth_date,created,completed,answers,favorite_songs,favorite_colors,admin_notes FROM visitors ORDER BY created DESC').fetchall()
    out=io.StringIO(); w=csv.writer(out); w.writerow(rows[0].keys() if rows else ['name','email','contact','created','completed','answers','favorite_songs','favorite_colors','admin_notes'])
    for r in rows:w.writerow(list(r))
    b=out.getvalue().encode('utf-8-sig'); self.send_response(200);self.send_header('Content-Type','text/csv');self.send_header('Content-Disposition','attachment; filename="birthday_visitors.csv"');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
  return super().do_GET()
 def do_POST(self):
  p=urlparse(self.path).path
  try: d=self.body()
  except Exception as e:return self.sendj(400,{'error':str(e) or 'Invalid request.'})
  if p=='/api/song-event':
   sid=clean(d.get('song_id'),80); event=clean(d.get('event'),20)
   if event not in ('preview','favorite','play'): return self.sendj(400,{'error':'Invalid song event.'})
   with db() as c: c.execute('INSERT INTO song_events(song_id,event,visitor_id,created) VALUES(?,?,?,?)',(sid,event,clean(d.get('visitor_id'),80) or None,now()))
   return self.sendj(200,{'ok':True})
  if p=='/api/song-feedback':
   sid=clean(d.get('song_id'),80); visitor=clean(d.get('visitor_id'),80); kind=clean(d.get('kind'),20)
   comment=clean(d.get('comment'),1000); visitor_name=clean(d.get('visitor_name'),70) or 'Birthday visitor'
   if kind not in ('like','comment') or not sid:return self.sendj(400,{'error':'Invalid song feedback.'})
   if kind=='comment' and not comment:return self.sendj(400,{'error':'Write a comment first.'})
   with db() as c:
    if not c.execute('SELECT 1 FROM songs WHERE id=?',(sid,)).fetchone():return self.sendj(404,{'error':'Song not found.'})
    if kind=='like':
     exists=c.execute("SELECT 1 FROM song_feedback WHERE song_id=? AND visitor_id=? AND kind='like'",(sid,visitor)).fetchone()
     if exists:return self.sendj(200,{'ok':True,'already_liked':True})
    c.execute('INSERT INTO song_feedback(song_id,visitor_id,visitor_name,kind,comment,created) VALUES(?,?,?,?,?,?)',(sid,visitor,visitor_name,kind,comment,now()))
   return self.sendj(201,{'ok':True})
  if p=='/api/start':
   name=clean(d.get('name'),70); photos=d.get('photos') or []; birth=clean(d.get('birth_date'),10)
   if not name:return self.sendj(400,{'error':'Enter your name first.'})
   if len(photos)<4 or len(photos)>12:return self.sendj(400,{'error':'Please choose at least four photos (up to twelve).'})
   try:
    parsed_birth=datetime.strptime(birth,'%Y-%m-%d').date()
    if parsed_birth>datetime.now().date(): raise ValueError()
   except: return self.sendj(400,{'error':'Please enter a valid date of birth in the past.'})
   UPLOADS.mkdir(parents=True,exist_ok=True); saved=[]
   try:
    for i,item in enumerate(photos):
     mime=item.get('type',''); raw=item.get('data','')
     if mime not in ('image/jpeg','image/png','image/webp') or ',' not in raw: raise ValueError('Use JPG, PNG or WEBP photos.')
     ext={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'}[mime]
     payload=base64.b64decode(raw.split(',',1)[1],validate=True)
     if len(payload)>3_000_000: raise ValueError('Each photo must be 3 MB or smaller.')
     fn=f'{uuid.uuid4().hex}{ext}'; (UPLOADS/fn).write_bytes(payload); saved.append('/uploads/'+fn)
   except Exception as e:return self.sendj(400,{'error':str(e)})
   sid=str(uuid.uuid4())
   with db() as c:c.execute('INSERT INTO visitors(id,name,photos,answers,created,birth_date) VALUES(?,?,?,?,?,?)',(sid,name,json.dumps(saved),'[]',now(),birth))
   return self.sendj(201,{'id':sid,'name':name,'photos':saved})
  if p=='/api/admin/song-upload':
   if not self.admin():return self.sendj(401,{'error':'Administrator login required.'})
   title=clean(d.get('title'),120); mime=clean(d.get('type'),80); raw=d.get('data',''); lyrics=str(d.get('lyrics',''))[:30000]
   allowed={'audio/mpeg':'.mp3','audio/mp3':'.mp3','audio/mp4':'.m4a','audio/x-m4a':'.m4a','audio/wav':'.wav','audio/x-wav':'.wav','audio/ogg':'.ogg','audio/webm':'.webm'}
   if not title or mime not in allowed or ',' not in raw:return self.sendj(400,{'error':'Add a title and upload MP3, M4A, WAV, OGG or WEBM audio.'})
   try: payload=base64.b64decode(raw.split(',',1)[1],validate=True)
   except: return self.sendj(400,{'error':'Audio file could not be read.'})
   if not payload or len(payload)>12_000_000:return self.sendj(400,{'error':'Each song must be between 1 byte and 12 MB.'})
   folder=UPLOADS/'songs';folder.mkdir(parents=True,exist_ok=True); fn=uuid.uuid4().hex+allowed[mime];(folder/fn).write_bytes(payload);sid=str(uuid.uuid4())
   with db() as c:c.execute('INSERT INTO songs(id,title,filename,mime,created,lyrics) VALUES(?,?,?,?,?,?)',(sid,title,fn,mime,now(),lyrics))
   return self.sendj(201,{'ok':True,'id':sid,'title':title})
  if p=='/api/admin/song-delete':
   if not self.admin():return self.sendj(401,{'error':'Administrator login required.'})
   sid=clean(d.get('id'),80)
   with db() as c: row=c.execute('SELECT filename FROM songs WHERE id=?',(sid,)).fetchone();c.execute('DELETE FROM songs WHERE id=?',(sid,))
   if row:
    try:(UPLOADS/'songs'/row['filename']).unlink(missing_ok=True)
    except OSError:pass
   return self.sendj(200,{'ok':True})
  if p=='/api/submit':
   sid=clean(d.get('id'),80); answers=d.get('answers') or []
   if not isinstance(answers,list):return self.sendj(400,{'error':'Invalid answers.'})
   with db() as c:
    cur=c.execute('UPDATE visitors SET email=?,contact=?,answers=?,favorite_songs=?,favorite_colors=?,completed=1 WHERE id=?', (clean(d.get('email'),160),clean(d.get('contact'),160),json.dumps(answers,ensure_ascii=False),clean(d.get('favorite_songs'),2000),clean(d.get('favorite_colors'),300),sid))
    if not cur.rowcount:return self.sendj(404,{'error':'Birthday session not found.'})
   return self.sendj(200,{'ok':True})
  if p=='/api/admin/login':
   if not PASSWORD:return self.sendj(503,{'error':'Set SAQSON_ADMIN_PASSWORD before starting the server.'})
   if not hmac.compare_digest(str(d.get('password','')),PASSWORD):return self.sendj(401,{'error':'Incorrect password.'})
   t=secrets.token_urlsafe(32);TOKENS[t]=time.time()+28800
   return self.sendj(200,{'ok':True},{'Set-Cookie':f'{COOKIE}={t}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'})
  if p=='/api/admin/logout':
   jar=cookies.SimpleCookie();jar.load(self.headers.get('Cookie',''));m=jar.get(COOKIE)
   if m:TOKENS.pop(m.value,None)
   return self.sendj(200,{'ok':True},{'Set-Cookie':f'{COOKIE}=; HttpOnly; Path=/; Max-Age=0'})
  if p=='/api/admin/hide-visitor':
   if not self.admin():return self.sendj(401,{'error':'Administrator login required.'})
   with db() as c:c.execute('UPDATE visitors SET hidden=? WHERE id=?',(1 if d.get('hidden') else 0,clean(d.get('id'),80)))
   return self.sendj(200,{'ok':True})
  if p=='/api/admin/note':
   if not self.admin():return self.sendj(401,{'error':'Administrator login required.'})
   with db() as c:c.execute('UPDATE visitors SET admin_notes=? WHERE id=?',(clean(d.get('note'),3000),clean(d.get('id'),80)))
   return self.sendj(200,{'ok':True})
  return self.sendj(404,{'error':'API endpoint not found.'})
def main():
 init(); srv=ThreadingHTTPServer((HOST,PORT),H); print(f'Birthday Surprise running at http://{HOST}:{PORT}/');print('Press Ctrl+C to stop.')
 try:srv.serve_forever()
 except KeyboardInterrupt:print('\nStopping server...')
 finally:srv.server_close()
if __name__=='__main__':main()
