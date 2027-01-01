#!/usr/bin/env python3
"""Criton Rogers | Celebration World — visitor experience and private creator dashboard."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone
from http import cookies
import sqlite3, json, os, secrets, hmac, time, base64, uuid, csv, io, re
from contextlib import contextmanager

BASE=Path(__file__).resolve().parent
STATIC=BASE/"static"
UPLOADS=STATIC/"uploads"
DB=Path(os.environ.get("CELEBRATION_DB_PATH", BASE/"data"/"celebration.sqlite3"))
HOST=os.environ.get("HOST","0.0.0.0")
PORT=int(os.environ.get("PORT",os.environ.get("CELEBRATION_PORT","8080")))
PASSWORD=os.environ.get("ADMIN_PASSWORD",os.environ.get("SAQSON_ADMIN_PASSWORD",""))
TOKENS={}
COOKIE="criton_creator_session"

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def clean(v,n=500): return " ".join(str(v or "").strip().split())[:n]
@contextmanager
def db():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()
def init():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS visitors(
          id TEXT PRIMARY KEY, name TEXT NOT NULL, occasion TEXT NOT NULL DEFAULT 'birthday',
          birth_date TEXT NOT NULL DEFAULT '', photos TEXT NOT NULL DEFAULT '[]',
          answers TEXT NOT NULL DEFAULT '[]', email TEXT NOT NULL DEFAULT '',
          contact TEXT NOT NULL DEFAULT '', favourite_song TEXT NOT NULL DEFAULT '',
          favourite_colours TEXT NOT NULL DEFAULT '', created TEXT NOT NULL,
          completed INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0,
          admin_notes TEXT NOT NULL DEFAULT '')""")
        c.execute("""CREATE TABLE IF NOT EXISTS songs(
          id TEXT PRIMARY KEY,title TEXT NOT NULL,filename TEXT NOT NULL,mime TEXT NOT NULL,
          lyrics TEXT NOT NULL DEFAULT '',created TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS song_events(
          id INTEGER PRIMARY KEY AUTOINCREMENT,song_id TEXT NOT NULL,visitor_id TEXT,
          event TEXT NOT NULL,created TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS song_feedback(
          id INTEGER PRIMARY KEY AUTOINCREMENT,song_id TEXT NOT NULL,visitor_id TEXT,
          visitor_name TEXT NOT NULL,kind TEXT NOT NULL,comment TEXT NOT NULL DEFAULT '',
          created TEXT NOT NULL)""")
def j(self,code,obj,headers=None):
    raw=json.dumps(obj,ensure_ascii=False).encode()
    self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
    self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(raw)))
    for k,v in (headers or {}).items(): self.send_header(k,v)
    self.end_headers(); self.wfile.write(raw)
def body(self):
    n=int(self.headers.get("Content-Length","0"))
    if n>55_000_000: raise ValueError("The upload is too large.")
    return json.loads(self.rfile.read(n) or b"{}")
def is_admin(self):
    jar=cookies.SimpleCookie()
    try: jar.load(self.headers.get("Cookie",""))
    except Exception: return False
    token=jar.get(COOKIE)
    return bool(token and TOKENS.get(token.value,0)>time.time())
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(STATIC),**kw)
    def log_message(self,*a): pass
    def sendj(self,code,obj,headers=None): return j(self,code,obj,headers)
    def readbody(self): return body(self)
    def admin(self): return is_admin(self)
    def do_GET(self):
        p=urlparse(self.path).path
        if p=="/api/health": return self.sendj(200,{"ok":True,"app":"Criton Rogers | Celebration World"})
        if p=="/api/songs":
            with db() as c: rows=c.execute("SELECT id,title,filename,lyrics FROM songs ORDER BY created DESC").fetchall()
            return self.sendj(200,{"songs":[{"id":r["id"],"title":r["title"],"url":"/uploads/songs/"+r["filename"],"lyrics":r["lyrics"]} for r in rows]})
        if p=="/api/admin/me": return self.sendj(200,{"authenticated":self.admin()})
        if p.startswith("/api/admin/"):
            if not self.admin(): return self.sendj(401,{"error":"Administrator login required."})
            if p=="/api/admin/visitors":
                q=parse_qs(urlparse(self.path).query); term=(q.get("q",[""])[0] or "").lower()
                hidden=q.get("include_hidden",["0"])[0]=="1"
                with db() as c:
                    rows=c.execute("""SELECT * FROM visitors WHERE (lower(name) LIKE ? OR lower(email) LIKE ?)
                    AND (? OR hidden=0) ORDER BY created DESC""",("%"+term+"%","%"+term+"%",int(hidden))).fetchall()
                return self.sendj(200,{"visitors":[dict(x) for x in rows]})
            if p=="/api/admin/songs":
                with db() as c: rows=c.execute("SELECT * FROM songs ORDER BY created DESC").fetchall()
                return self.sendj(200,{"songs":[dict(x) for x in rows]})
            if p=="/api/admin/analytics":
                with db() as c:
                    visitors=c.execute("SELECT COUNT(*) n, SUM(completed) done FROM visitors WHERE hidden=0").fetchone()
                    songs=c.execute("""SELECT s.id,s.title,
                      SUM(CASE WHEN e.event='play' THEN 1 ELSE 0 END) plays,
                      SUM(CASE WHEN e.event='favorite' THEN 1 ELSE 0 END) favourites
                      FROM songs s LEFT JOIN song_events e ON e.song_id=s.id GROUP BY s.id ORDER BY plays DESC""").fetchall()
                    feedback=c.execute("SELECT * FROM song_feedback ORDER BY created DESC LIMIT 250").fetchall()
                return self.sendj(200,{"visitors":visitors["n"] or 0,"completed":visitors["done"] or 0,
                                      "songs":[dict(x) for x in songs],"feedback":[dict(x) for x in feedback]})
            if p=="/api/admin/export.csv":
                with db() as c: rows=c.execute("SELECT name,occasion,birth_date,email,contact,created,completed,answers,favourite_song,favourite_colours,admin_notes FROM visitors ORDER BY created DESC").fetchall()
                out=io.StringIO(); w=csv.writer(out)
                w.writerow(rows[0].keys() if rows else ["name","occasion","birth_date","email","contact","created","completed","answers","favourite_song","favourite_colours","admin_notes"])
                for r in rows: w.writerow(list(r))
                raw=out.getvalue().encode("utf-8-sig")
                self.send_response(200); self.send_header("Content-Type","text/csv")
                self.send_header("Content-Disposition",'attachment; filename="celebration_visitors.csv"')
                self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw); return
        return super().do_GET()
    def do_POST(self):
        p=urlparse(self.path).path
        try: d=self.readbody()
        except Exception as e: return self.sendj(400,{"error":str(e) or "Invalid request."})
        if p=="/api/start":
            name=clean(d.get("name"),70); occasion=clean(d.get("occasion"),20)
            birth=clean(d.get("birth_date"),10); photos=d.get("photos") or []
            if not name: return self.sendj(400,{"error":"Please enter your name."})
            if occasion not in ("birthday","newyear"): return self.sendj(400,{"error":"Choose a celebration first."})
            if len(photos)<4 or len(photos)>12: return self.sendj(400,{"error":"Please choose 4 to 12 photos."})
            if occasion=="birthday":
                try:
                    if datetime.strptime(birth,"%Y-%m-%d").date()>datetime.now().date(): raise ValueError()
                except Exception: return self.sendj(400,{"error":"Enter a valid date of birth in the past."})
            saved=[]; UPLOADS.mkdir(parents=True,exist_ok=True)
            try:
                for item in photos:
                    mime=item.get("type",""); raw=item.get("data","")
                    exts={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}
                    if mime not in exts or "," not in raw: raise ValueError("Use JPG, PNG or WEBP photos.")
                    payload=base64.b64decode(raw.split(",",1)[1],validate=True)
                    if len(payload)>3_000_000: raise ValueError("Each photo must be 3 MB or smaller.")
                    fn=uuid.uuid4().hex+exts[mime]; (UPLOADS/fn).write_bytes(payload); saved.append("/uploads/"+fn)
            except Exception as e: return self.sendj(400,{"error":str(e)})
            sid=str(uuid.uuid4())
            with db() as c:
                c.execute("INSERT INTO visitors(id,name,occasion,birth_date,photos,created) VALUES(?,?,?,?,?,?)",
                          (sid,name,occasion,birth,json.dumps(saved),now()))
            return self.sendj(201,{"id":sid,"photos":saved})
        if p=="/api/submit":
            sid=clean(d.get("id"),80); answers=d.get("answers") or []
            if not isinstance(answers,list): return self.sendj(400,{"error":"Invalid answers."})
            with db() as c:
                cur=c.execute("""UPDATE visitors SET answers=?,email=?,contact=?,favourite_song=?,
                  favourite_colours=?,completed=1 WHERE id=?""",
                  (json.dumps(answers,ensure_ascii=False),clean(d.get("email"),160),clean(d.get("contact"),160),
                   clean(d.get("favourite_song"),160),clean(d.get("favourite_colours"),300),sid))
                if not cur.rowcount: return self.sendj(404,{"error":"Celebration session not found."})
            return self.sendj(200,{"ok":True})
        if p=="/api/song-event":
            sid=clean(d.get("song_id"),80); event=clean(d.get("event"),20)
            if event not in ("play","favorite"): return self.sendj(400,{"error":"Invalid event."})
            with db() as c: c.execute("INSERT INTO song_events(song_id,visitor_id,event,created) VALUES(?,?,?,?)",(sid,clean(d.get("visitor_id"),80),event,now()))
            return self.sendj(200,{"ok":True})
        if p=="/api/song-feedback":
            sid=clean(d.get("song_id"),80); kind=clean(d.get("kind"),20); comment=clean(d.get("comment"),1000)
            if kind not in ("like","comment") or not sid: return self.sendj(400,{"error":"Invalid feedback."})
            if kind=="comment" and not comment: return self.sendj(400,{"error":"Write a comment first."})
            with db() as c:
                if not c.execute("SELECT 1 FROM songs WHERE id=?",(sid,)).fetchone(): return self.sendj(404,{"error":"Song not found."})
                if kind=="like" and c.execute("SELECT 1 FROM song_feedback WHERE song_id=? AND visitor_id=? AND kind='like'",(sid,clean(d.get("visitor_id"),80))).fetchone():
                    return self.sendj(200,{"ok":True,"already_liked":True})
                c.execute("INSERT INTO song_feedback(song_id,visitor_id,visitor_name,kind,comment,created) VALUES(?,?,?,?,?,?)",
                          (sid,clean(d.get("visitor_id"),80),clean(d.get("visitor_name"),70) or "Visitor",kind,comment,now()))
            return self.sendj(201,{"ok":True})
        if p=="/api/admin/login":
            if not PASSWORD: return self.sendj(503,{"error":"Set ADMIN_PASSWORD in the hosting environment first."})
            if not hmac.compare_digest(str(d.get("password","")),PASSWORD): return self.sendj(401,{"error":"Incorrect password."})
            token=secrets.token_urlsafe(32); TOKENS[token]=time.time()+28800
            return self.sendj(200,{"ok":True},{"Set-Cookie":f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800"})
        if p=="/api/admin/logout":
            jar=cookies.SimpleCookie()
            try: jar.load(self.headers.get("Cookie",""))
            except Exception: pass
            t=jar.get(COOKIE)
            if t: TOKENS.pop(t.value,None)
            return self.sendj(200,{"ok":True},{"Set-Cookie":f"{COOKIE}=; HttpOnly; Path=/; Max-Age=0"})
        if p.startswith("/api/admin/"):
            if not self.admin(): return self.sendj(401,{"error":"Administrator login required."})
            if p=="/api/admin/song-upload":
                title=clean(d.get("title"),120); mime=clean(d.get("type"),80); raw=d.get("data","")
                exts={"audio/mpeg":".mp3","audio/mp3":".mp3","audio/mp4":".m4a","audio/x-m4a":".m4a","audio/wav":".wav","audio/x-wav":".wav","audio/ogg":".ogg","audio/webm":".webm"}
                if not title or mime not in exts or "," not in raw: return self.sendj(400,{"error":"Upload MP3, M4A, WAV, OGG or WEBM audio with a title."})
                try: payload=base64.b64decode(raw.split(",",1)[1],validate=True)
                except Exception: return self.sendj(400,{"error":"Audio file could not be read."})
                if not payload or len(payload)>12_000_000: return self.sendj(400,{"error":"Song must be 12 MB or smaller."})
                folder=UPLOADS/"songs"; folder.mkdir(parents=True,exist_ok=True); fn=uuid.uuid4().hex+exts[mime]; (folder/fn).write_bytes(payload)
                sid=str(uuid.uuid4())
                with db() as c: c.execute("INSERT INTO songs(id,title,filename,mime,lyrics,created) VALUES(?,?,?,?,?,?)",(sid,title,fn,mime,str(d.get("lyrics",""))[:30000],now()))
                return self.sendj(201,{"ok":True})
            if p=="/api/admin/song-delete":
                sid=clean(d.get("id"),80)
                with db() as c:
                    row=c.execute("SELECT filename FROM songs WHERE id=?",(sid,)).fetchone()
                    c.execute("DELETE FROM songs WHERE id=?",(sid,))
                if row:
                    try: (UPLOADS/"songs"/row["filename"]).unlink(missing_ok=True)
                    except OSError: pass
                return self.sendj(200,{"ok":True})
            if p=="/api/admin/note":
                with db() as c: c.execute("UPDATE visitors SET admin_notes=? WHERE id=?",(clean(d.get("note"),3000),clean(d.get("id"),80)))
                return self.sendj(200,{"ok":True})
            if p=="/api/admin/hide":
                with db() as c: c.execute("UPDATE visitors SET hidden=? WHERE id=?",(1 if d.get("hidden") else 0,clean(d.get("id"),80)))
                return self.sendj(200,{"ok":True})
        return self.sendj(404,{"error":"API endpoint not found."})

def main():
    init(); server=ThreadingHTTPServer((HOST,PORT),Handler)
    print(f"Criton Rogers | Celebration World running on port {PORT}")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=="__main__": main()
