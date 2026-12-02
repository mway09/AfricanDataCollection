from __future__ import annotations
import base64, hashlib, hmac, io, json, os, secrets, sqlite3, tempfile, time, uuid, re, wave, zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Json
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "data" / "local-db.env")
DATABASE_URL = os.getenv("ADC_DATABASE_URL")
DB_PATH = Path(os.getenv("ADC_DB_PATH", ROOT / "data" / "adc.sqlite3"))
AUDIO_DIR = Path(os.getenv("ADC_AUDIO_DIR", ROOT / "data" / "audio"))
BATCH_DIR = Path(os.getenv("ADC_BATCH_DIR", ROOT / "data" / "batches"))
ALLOW_AUDIO_UPLOADS = os.getenv("ADC_ALLOW_AUDIO_UPLOADS", "true").strip().lower() in {"1", "true", "yes"}
ALLOW_DATASET_PUBLISH = os.getenv("ADC_ALLOW_DATASET_PUBLISH", "true").strip().lower() in {"1", "true", "yes"}
TOKEN_KEY = os.getenv("ADC_TOKEN_SECRET", "local-development-secret-change-before-sharing").encode()
password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
app = FastAPI(title="African Data Collection API", version="0.1.0", description="Local-first API for African language sentence and speech data.")
cors_origins=[origin.strip() for origin in os.getenv("ADC_CORS_ORIGINS","http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, public_id TEXT UNIQUE NOT NULL, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, permissions TEXT NOT NULL, language_id TEXT, dialect_id TEXT, role TEXT NOT NULL DEFAULT 'contributor', active INTEGER NOT NULL DEFAULT 1, expires_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, full_name TEXT, phone TEXT, email TEXT, country TEXT);
CREATE TABLE IF NOT EXISTS languages(id TEXT PRIMARY KEY, name TEXT NOT NULL, native_name TEXT, iso_code TEXT, countries TEXT, family TEXT, description TEXT, status TEXT DEFAULT 'active', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS dialects(id TEXT PRIMARY KEY, language_id TEXT NOT NULL REFERENCES languages(id), name TEXT NOT NULL, UNIQUE(language_id,name));
CREATE TABLE IF NOT EXISTS sentences(id TEXT PRIMARY KEY, language_id TEXT NOT NULL REFERENCES languages(id), dialect_id TEXT, text TEXT NOT NULL, english TEXT NOT NULL, creator_id TEXT REFERENCES users(id), status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS assignments(id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), sentence_id TEXT REFERENCES sentences(id), kind TEXT NOT NULL, status TEXT DEFAULT 'assigned', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS recordings(id TEXT PRIMARY KEY, assignment_id TEXT REFERENCES assignments(id), sentence_id TEXT NOT NULL REFERENCES sentences(id), user_id TEXT NOT NULL REFERENCES users(id), audio_path TEXT, duration_seconds REAL, sample_rate INTEGER, channels INTEGER, bit_depth INTEGER DEFAULT 16, format TEXT DEFAULT 'wav', status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, item_type TEXT NOT NULL, item_id TEXT NOT NULL, reviewer_id TEXT NOT NULL REFERENCES users(id), decision TEXT NOT NULL, reason TEXT, comment TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS consents(id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), scope TEXT NOT NULL, granted INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS dataset_versions(id TEXT PRIMARY KEY, language_id TEXT NOT NULL REFERENCES languages(id), version TEXT NOT NULL, manifest TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'draft', archive_path TEXT, json_path TEXT, record_count INTEGER NOT NULL DEFAULT 0, published_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(language_id,version));
CREATE TABLE IF NOT EXISTS activity(id TEXT PRIMARY KEY, actor_id TEXT, action TEXT NOT NULL, detail TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_sentences_lang_status ON sentences(language_id,status);
CREATE INDEX IF NOT EXISTS idx_recordings_status ON recordings(status);
CREATE INDEX IF NOT EXISTS idx_assignments_user_status ON assignments(user_id,status);
CREATE UNIQUE INDEX IF NOT EXISTS uq_assignments_sentence_once ON assignments(sentence_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_recordings_sentence_once ON recordings(sentence_id);
"""
class PostgresConnection:
    """Small DB-API bridge while endpoints move from SQLite SQL to SQLAlchemy."""
    uuid_columns={"id","user_id","sentence_id","language_id","dialect_id","creator_id","reviewer_id","actor_id","assignment_id","recording_id","assigned_by"}
    json_columns={"permissions","countries","alternative_names","detail","manifest"}
    def __init__(self, connection): self.connection=connection
    def execute(self, sql, params=()):
        columns=[]
        insert=re.search(r"INSERT\s+INTO\s+\w+\s*\(([^)]*)\)\s*VALUES",sql,re.I)
        if insert: columns=[x.strip().strip('"') for x in insert.group(1).split(',')]
        else:
            columns=[m.group(1).lower() for m in re.finditer(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*(?:=|!=|<>|>=|<=)\s*\?",sql)]
        values=list(params)
        for index,value in enumerate(values):
            column=columns[index] if index<len(columns) else ""
            if column in self.json_columns and value is not None:
                try: values[index]=Json(json.loads(value) if isinstance(value,str) else value)
                except (TypeError,ValueError): values[index]=Json(value)
            if column in self.uuid_columns and isinstance(value,str):
                try: values[index]=uuid.UUID(value)
                except ValueError: pass
        return self.connection.execute(sql.replace("?","%s"),values if values else None)
    def commit(self): self.connection.commit()
    def rollback(self): self.connection.rollback()
    def close(self): self.connection.close()

@contextmanager
def db():
    if DATABASE_URL:
        raw=DATABASE_URL.replace("postgresql+psycopg://","postgresql://",1)
        c=PostgresConnection(psycopg.connect(raw,row_factory=dict_row,client_encoding="UTF8"))
    else:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()
def audio_file_path(value):
    path=Path(value)
    if path.is_absolute(): return path
    local=AUDIO_DIR/path
    return local if local.exists() else ROOT/path
def init():
    if DATABASE_URL:
        with db() as c:
            if not c.execute("SELECT to_regclass('public.users') AS table_name").fetchone()["table_name"]:
                raise RuntimeError("PostgreSQL schema is missing; run Alembic migrations before starting the API")
    else:
        with db() as c:
            c.executescript(SCHEMA)
            columns={row["name"] for row in c.execute("PRAGMA table_info(users)")}
            if "expires_at" not in columns: c.execute("ALTER TABLE users ADD COLUMN expires_at TEXT")
            for column,definition in (("full_name","TEXT"),("phone","TEXT"),("email","TEXT"),("country","TEXT")):
                if column not in columns: c.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
            recording_columns={row["name"] for row in c.execute("PRAGMA table_info(recordings)")}
            if "bit_depth" not in recording_columns: c.execute("ALTER TABLE recordings ADD COLUMN bit_depth INTEGER DEFAULT 16")
            if "format" not in recording_columns: c.execute("ALTER TABLE recordings ADD COLUMN format TEXT DEFAULT 'wav'")
    seed_languages()

STARTER_LANGUAGES = [
    ("Swahili", "Kiswahili", "swa", ["Kenya", "Tanzania", "Uganda", "Rwanda", "Burundi", "Democratic Republic of the Congo"], "Bantu"),
    ("Kikuyu", "Gikuyu", "kik", ["Kenya"], "Bantu"),
    ("Lingala", "Lingála", "lin", ["Democratic Republic of the Congo", "Republic of the Congo"], "Bantu"),
    ("Kinyarwanda", "Ikinyarwanda", "kin", ["Rwanda", "Uganda", "Democratic Republic of the Congo"], "Bantu"),
    ("Luganda", "Luganda", "lug", ["Uganda"], "Bantu"),
    ("Somali", "Af Soomaali", "som", ["Somalia", "Kenya", "Ethiopia", "Djibouti"], "Cushitic"),
    ("Maasai", "Maa", "mas", ["Kenya", "Tanzania"], "Nilotic"),
    ("Dholuo", "Dholuo", "luo", ["Kenya", "Tanzania"], "Nilotic"),
    ("Kalenjin", "Kalenjin", "kln", ["Kenya"], "Nilotic"),
    ("Amharic", "አማርኛ", "amh", ["Ethiopia"], "Semitic"),
    ("Oromo", "Afaan Oromoo", "orm", ["Ethiopia", "Kenya"], "Cushitic"),
    ("Tigrinya", "ትግርኛ", "tir", ["Ethiopia", "Eritrea"], "Semitic"),
]

def seed_languages():
    """Ensure a fresh or existing installation has useful starter language projects."""
    with db() as c:
        for name, native_name, code, countries, family in STARTER_LANGUAGES:
            if c.execute("SELECT 1 FROM languages WHERE iso_code=?", (code,)).fetchone():
                continue
            uid=str(uuid.uuid4())
            stored_countries=json.dumps(countries) if DATABASE_URL else ", ".join(countries)
            c.execute("INSERT INTO languages(id,name,native_name,iso_code,countries,family,description) VALUES(?,?,?,?,?,?,?)",(uid,name,native_name,code,stored_countries,family,"Starter language project. Add dialects and collection guidance in the admin workspace."))
@app.on_event("startup")
def startup(): init()
def pw_hash(p):
    return password_hasher.hash(p)
def pw_ok(p,stored):
    try:
        if stored.startswith("$argon2id$"):
            return password_hasher.verify(stored,p)
        # Compatibility with accounts made by the first development slice.
        raw=base64.b64decode(stored); return hmac.compare_digest(raw[16:],hashlib.pbkdf2_hmac("sha256",p.encode(),raw[:16],310000))
    except (VerifyMismatchError, VerificationError, ValueError): return False
def token(uid,role):
    uid=str(uid)
    payload=base64.urlsafe_b64encode(json.dumps({"sub":uid,"role":role,"exp":int(time.time())+3600}).encode()).decode().rstrip("=")
    sig=base64.urlsafe_b64encode(hmac.new(TOKEN_KEY,payload.encode(),hashlib.sha256).digest()).decode().rstrip("=")
    return payload+"."+sig
def current(authorization: str|None=Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "): raise HTTPException(401,"Authentication required")
    try:
        payload,sig=authorization[7:].split("."); expected=base64.urlsafe_b64encode(hmac.new(TOKEN_KEY,payload.encode(),hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(sig,expected): raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(payload+"="*((4-len(payload)%4)%4)))
        if data["exp"]<time.time(): raise ValueError()
        with db() as c: row=c.execute("SELECT * FROM users WHERE id=? AND active=TRUE AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)",(data["sub"],)).fetchone()
        if not row: raise ValueError()
        return row
    except Exception: raise HTTPException(401,"Invalid or expired token")
def require(*perms):
    def check(user=Depends(current)):
        have=set(parse_permissions(user["permissions"]))
        if user["role"]!="admin" and not set(perms).issubset(have): raise HTTPException(403,"Permission denied")
        return user
    return check
def parse_permissions(value): return json.loads(value) if isinstance(value,str) else list(value or [])
class Login(BaseModel): username:str; password:str
class ContributorProfile(BaseModel): full_name:str=Field(min_length=2,max_length=180); phone:str|None=Field(default=None,max_length=40); email:str|None=Field(default=None,max_length=254); country:str|None=Field(default=None,max_length=100)
class LanguageIn(BaseModel): name:str; native_name:str|None=None; iso_code:str|None=None; countries:str|None=None; family:str|None=None; description:str|None=None
class DialectIn(BaseModel): name:str
class UserBatch(BaseModel): language_id:str; dialect_id:str|None=None; permissions:list[str]=Field(min_length=1); quantity:int=Field(ge=1,le=500); prefix:str=Field(default="ADC",min_length=2,max_length=12); expires_at:str|None=None
class SentenceIn(BaseModel): text:str=Field(min_length=1,max_length=2000); english:str=Field(min_length=1,max_length=2000); dialect_id:str|None=None
class ConsentIn(BaseModel): scope:str; granted:bool
class Decision(BaseModel): decision:str; reason:str|None=None; comment:str|None=None
@app.get("/api/v1/health")
def health(): return {"status":"ok","database":"postgresql" if DATABASE_URL else "sqlite-local","audio_uploads":ALLOW_AUDIO_UPLOADS,"dataset_publishing":ALLOW_DATASET_PUBLISH,"version":"0.1.0"}
@app.post("/api/v1/setup")
def setup(payload:Login):
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone(): raise HTTPException(409,"Initial administrator already exists")
        uid=str(uuid.uuid4()); c.execute("INSERT INTO users(id,public_id,username,password_hash,permissions,role) VALUES(?,?,?,?,?,?)",(uid,"ADC-ADMIN-001",payload.username,pw_hash(payload.password),"[]","admin"))
    return {"user_id":uid,"message":"Administrator created; save your credentials securely."}
@app.post("/api/v1/auth/login")
def login(payload:Login):
    with db() as c: row=c.execute("SELECT * FROM users WHERE username=? AND active=TRUE AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)",(payload.username,)).fetchone()
    if not row or not pw_ok(payload.password,row["password_hash"]): raise HTTPException(401,"Invalid credentials")
    if not row["password_hash"].startswith("$argon2id$"):
        with db() as c: c.execute("UPDATE users SET password_hash=? WHERE id=?",(pw_hash(payload.password),row["id"]))
    return {"access_token":token(row["id"],row["role"]),"token_type":"bearer","user":{"id":row["id"],"public_id":row["public_id"],"permissions":parse_permissions(row["permissions"]),"role":row["role"]}}
@app.get("/api/v1/me")
def me(user=Depends(current)):
    with db() as c: language=c.execute("SELECT name,native_name FROM languages WHERE id=?",(user["language_id"],)).fetchone() if user["language_id"] else None
    return {"id":user["id"],"public_id":user["public_id"],"permissions":parse_permissions(user["permissions"]),"role":user["role"],"language_id":user["language_id"],"language_name":language["name"] if language else None,"language_native_name":language["native_name"] if language else None,"full_name":user["full_name"],"phone":user["phone"],"email":user["email"],"country":user["country"],"profile_complete":user["role"]=="admin" or bool((user["full_name"] or "").strip())}
@app.post("/api/v1/me/profile")
def save_contributor_profile(x:ContributorProfile,user=Depends(current)):
    if user["role"]=="admin": raise HTTPException(403,"Administrator profiles are managed separately")
    full_name=x.full_name.strip()
    if len(full_name)<2: raise HTTPException(422,"Enter your full name")
    with db() as c: c.execute("UPDATE users SET full_name=?,phone=?,email=?,country=? WHERE id=?",(full_name,x.phone.strip() if x.phone else None,x.email.strip().lower() if x.email else None,x.country.strip() if x.country else None,user["id"]))
    return {"saved":True,"full_name":full_name}
@app.get("/api/v1/languages")
def languages():
    with db() as c: return [dict(r) for r in c.execute("SELECT * FROM languages ORDER BY name")]
@app.post("/api/v1/languages")
def create_language(x:LanguageIn,user=Depends(require("ADMIN"))):
    uid=str(uuid.uuid4())
    with db() as c: c.execute("INSERT INTO languages(id,name,native_name,iso_code,countries,family,description) VALUES(?,?,?,?,?,?,?)",(uid,x.name,x.native_name,x.iso_code,([v.strip() for v in x.countries.split(",") if v.strip()] if x.countries else []) if DATABASE_URL else x.countries,x.family,x.description))
    return {"id":uid,"name":x.name}
@app.post("/api/v1/languages/{language_id}/dialects")
def create_dialect(language_id:str,x:DialectIn,user=Depends(require("ADMIN"))):
    uid=str(uuid.uuid4())
    try:
        with db() as c: c.execute("INSERT INTO dialects(id,language_id,name) VALUES(?,?,?)",(uid,language_id,x.name))
    except (sqlite3.IntegrityError, psycopg.errors.UniqueViolation, psycopg.errors.ForeignKeyViolation): raise HTTPException(404,"Language missing or dialect already exists")
    return {"id":uid,"language_id":language_id,"name":x.name}
@app.post("/api/v1/users/bulk")
def bulk_users(x:UserBatch,user=Depends(require("ADMIN"))):
    allowed={"RECORD_SENTENCES","CREATE_SENTENCES","REVIEW_RECORDINGS","REVIEW_SENTENCES"}
    if not set(x.permissions)<=allowed: raise HTTPException(422,"Unknown permission")
    with db() as c:
        if not c.execute("SELECT 1 FROM languages WHERE id=?",(x.language_id,)).fetchone(): raise HTTPException(404,"Language not found")
        rows=[]
        for n in range(x.quantity):
            uid=str(uuid.uuid4()); public=f"{x.prefix}-{secrets.token_hex(6).upper()}"; password=secrets.token_urlsafe(12); username=public
            c.execute("INSERT INTO users(id,public_id,username,password_hash,permissions,language_id,dialect_id,expires_at) VALUES(?,?,?,?,?,?,?,?)",(uid,public,username,pw_hash(password),json.dumps(x.permissions),x.language_id,x.dialect_id,x.expires_at))
            rows.append({"public_id":public,"username":username,"password":password})
    return {"count":len(rows),"credentials":rows,"warning":"Passwords are shown once. Download and store securely."}
@app.get("/api/v1/users")
def list_users(user=Depends(require("ADMIN"))):
    with db() as c: rows=c.execute("SELECT id,public_id,username,permissions,language_id,dialect_id,active,expires_at,created_at,full_name,phone,email,country FROM users WHERE role!='admin' ORDER BY created_at DESC").fetchall()
    return [{**dict(r),"permissions":parse_permissions(r["permissions"])} for r in rows]
@app.post("/api/v1/users/{user_id}/reset-password")
def reset_user_password(user_id:str,user=Depends(require("ADMIN"))):
    password=secrets.token_urlsafe(15)
    with db() as c:
        row=c.execute("SELECT public_id,username FROM users WHERE id=? AND role!='admin'",(user_id,)).fetchone()
        if not row: raise HTTPException(404,"Contributor not found")
        c.execute("UPDATE users SET password_hash=? WHERE id=?",(pw_hash(password),user_id))
    return {"public_id":row["public_id"],"username":row["username"],"temporary_password":password,"message":"Password reset. Copy this temporary password and give it to the contributor securely; it will not be shown again."}
@app.patch("/api/v1/users/{user_id}/status")
def set_user_status(user_id:str,active:bool,user=Depends(require("ADMIN"))):
    with db() as c:
        cur=c.execute("UPDATE users SET active=? WHERE id=? AND role!='admin'",(active,user_id))
        if cur.rowcount==0: raise HTTPException(404,"Contributor not found")
    return {"id":user_id,"active":active}
@app.post("/api/v1/sentences")
def create_sentence(x:SentenceIn,user=Depends(require("CREATE_SENTENCES"))):
    language_id=user["language_id"]
    if not language_id: raise HTTPException(400,"This account has no assigned language project")
    sid=str(uuid.uuid4())
    with db() as c:
        if not c.execute("SELECT id FROM languages WHERE id=?",(language_id,)).fetchone(): raise HTTPException(404,"Language project not found")
        dup=c.execute("SELECT id FROM sentences WHERE language_id=? AND lower(trim(text))=lower(trim(?))",(language_id,x.text)).fetchone()
        if dup: raise HTTPException(409,"Possible duplicate sentence")
        c.execute("INSERT INTO sentences(id,language_id,dialect_id,text,english,creator_id) VALUES(?,?,?,?,?,?)",(sid,language_id,x.dialect_id or user["dialect_id"],x.text.strip(),x.english.strip(),user["id"]))
    return {"id":sid,"status":"pending"}
@app.get("/api/v1/reviews/sentences")
def sentence_review_queue(user=Depends(require("REVIEW_SENTENCES"))):
    with db() as c: rows=c.execute("SELECT s.id,s.text,s.english,s.language_id,s.dialect_id,s.created_at,u.public_id AS contributor_id FROM sentences s LEFT JOIN users u ON u.id=s.creator_id WHERE s.status='pending' AND (s.creator_id IS NULL OR s.creator_id!=?) ORDER BY s.created_at",(user["id"],)).fetchall()
    return [dict(r) for r in rows]
@app.get("/api/v1/reviews/recordings")
def recording_review_queue(user=Depends(require("REVIEW_RECORDINGS"))):
    with db() as c: rows=c.execute("SELECT r.id,r.sentence_id,r.duration_seconds,r.sample_rate,r.status,r.created_at,s.text,s.english,u.public_id AS contributor_id FROM recordings r JOIN sentences s ON s.id=r.sentence_id JOIN users u ON u.id=r.user_id WHERE r.status='pending' AND r.user_id!=? ORDER BY r.created_at",(user["id"],)).fetchall()
    return [dict(r) for r in rows]
@app.get("/api/v1/recordings/{recording_id}/audio")
def recording_audio(recording_id:str,user=Depends(require("REVIEW_RECORDINGS"))):
    with db() as c: row=c.execute("SELECT r.audio_path,r.user_id FROM recordings r WHERE r.id=?",(recording_id,)).fetchone()
    if not row: raise HTTPException(404,"Recording not found")
    if row["user_id"]==user["id"]: raise HTTPException(403,"You cannot review your own work")
    path=audio_file_path(row["audio_path"])
    if not path.is_file(): raise HTTPException(404,"Audio file is not available")
    return FileResponse(path,media_type="audio/wav",filename=recording_id+".wav")
@app.post("/api/v1/sentences/{sentence_id}/review")
def review_sentence(sentence_id:str,x:Decision,user=Depends(require("REVIEW_SENTENCES"))): return _review("sentence",sentence_id,x,user)
def _review(kind,item,x,user):
    if x.decision not in {"approved","rejected","correction"}: raise HTTPException(422,"Invalid decision")
    with db() as c:
        table="sentences" if kind=="sentence" else "recordings"
        row=c.execute(f"SELECT * FROM {table} WHERE id=?",(item,)).fetchone()
        if not row: raise HTTPException(404,"Item not found")
        owner=row["creator_id"] if kind=="sentence" else row["user_id"]
        if owner==user["id"]: raise HTTPException(403,"You cannot review your own work")
        c.execute("INSERT INTO reviews(id,item_type,item_id,reviewer_id,decision,reason,comment) VALUES(?,?,?,?,?,?,?)",(str(uuid.uuid4()),kind,item,user["id"],x.decision,x.reason,x.comment))
        c.execute(f"UPDATE {table} SET status=? WHERE id=?",(x.decision,item))
    return {"item_id":item,"status":x.decision}
@app.get("/api/v1/sentences")
def list_sentences(user=Depends(current)):
    with db() as c:
        if user["role"]=="admin": rows=c.execute("SELECT * FROM sentences ORDER BY created_at DESC").fetchall()
        else: rows=c.execute("SELECT * FROM sentences WHERE language_id=? AND status='approved'",(user["language_id"],)).fetchall()
    return [dict(r) for r in rows]
@app.get("/api/v1/assignments/mine")
def my_assignments(user=Depends(require("RECORD_SENTENCES"))):
    with db() as c:
        rows=c.execute("SELECT a.id AS assignment_id,a.status AS assignment_status,s.id AS sentence_id,s.text FROM assignments a JOIN sentences s ON s.id=a.sentence_id WHERE a.user_id=? AND a.kind='RECORD_SENTENCE' AND a.status='assigned' ORDER BY a.created_at",(user["id"],)).fetchall()
    return [dict(r) for r in rows]
@app.post("/api/v1/assignments")
def assign(user_id:str,sentence_id:str,kind:str="RECORD_SENTENCE",admin=Depends(require("ADMIN"))):
    if kind!="RECORD_SENTENCE": raise HTTPException(422,"Only recording assignments are currently supported")
    aid=str(uuid.uuid4())
    try:
        with db() as c:
            s=c.execute("SELECT status,language_id FROM sentences WHERE id=?",(sentence_id,)).fetchone(); u=c.execute("SELECT language_id,permissions,active FROM users WHERE id=?",(user_id,)).fetchone()
            if not s or s["status"]!="approved": raise HTTPException(422,"Sentence must be approved")
            if not u or not u["active"] or "RECORD_SENTENCES" not in parse_permissions(u["permissions"]): raise HTTPException(422,"User cannot record")
            if u["language_id"]!=s["language_id"]: raise HTTPException(422,"Language mismatch")
            if c.execute("SELECT id FROM assignments WHERE sentence_id=?",(sentence_id,)).fetchone(): raise HTTPException(409,"This sentence has already been assigned; each sentence can be recorded once")
            c.execute("INSERT INTO assignments(id,user_id,sentence_id,kind) VALUES(?,?,?,?)",(aid,user_id,sentence_id,kind))
    except (sqlite3.IntegrityError,psycopg.errors.UniqueViolation) as exc:
        raise HTTPException(409,"This sentence has already been assigned; each sentence can be recorded once") from exc
    return {"id":aid,"status":"assigned"}
@app.post("/api/v1/recordings/{assignment_id}/upload")
async def upload(assignment_id:str,request:Request,user=Depends(require("RECORD_SENTENCES"))):
    if not ALLOW_AUDIO_UPLOADS:
        raise HTTPException(503,"Audio uploads are paused until durable cloud audio storage is connected. Your recording was not saved.")
    if request.headers.get("content-type", "").split(";")[0] not in {"audio/wav","audio/x-wav","audio/wave"}: raise HTTPException(415,"Upload a WAV file")
    data=await request.body()
    if len(data)>25*1024*1024: raise HTTPException(413,"Audio file exceeds 25 MB")
    if not data.startswith(b"RIFF") or data[8:12]!=b"WAVE": raise HTTPException(422,"Invalid WAV file")
    try:
        with wave.open(io.BytesIO(data),"rb") as wav_file:
            if wav_file.getcomptype()!="NONE" or wav_file.getnframes()<=0 or wav_file.getframerate()<=0: raise HTTPException(422,"WAV must contain uncompressed audio frames")
            sample_rate=wav_file.getframerate(); channels=wav_file.getnchannels(); bit_depth=wav_file.getsampwidth()*8
            duration_seconds=wav_file.getnframes()/sample_rate
    except (wave.Error,EOFError): raise HTTPException(422,"Invalid PCM WAV file")
    path=None; created_file=False
    try:
        with db() as c:
            a=c.execute("SELECT * FROM assignments WHERE id=? AND user_id=?",(assignment_id,user["id"])).fetchone()
            if not a: raise HTTPException(404,"Assignment not found")
            old=c.execute("SELECT id,status FROM recordings WHERE assignment_id=?",(assignment_id,)).fetchone()
            if old: return {"id":old["id"],"status":old["status"],"idempotent":True}
            if a["status"]!="assigned": raise HTTPException(409,"Assignment is not open")
            rid=str(a["sentence_id"]); filename=rid+".wav"; AUDIO_DIR.mkdir(parents=True,exist_ok=True); path=AUDIO_DIR/filename
            try:
                with path.open("xb") as audio_file: audio_file.write(data)
                created_file=True
            except FileExistsError as exc:
                raise HTTPException(409,"A recording file already exists for this sentence") from exc
            c.execute("INSERT INTO recordings(id,assignment_id,sentence_id,user_id,audio_path,duration_seconds,sample_rate,channels,bit_depth,format) VALUES(?,?,?,?,?,?,?,?,?,?)",(rid,assignment_id,a["sentence_id"],user["id"],filename,duration_seconds,sample_rate,channels,bit_depth,"wav")); c.execute("UPDATE assignments SET status='submitted' WHERE id=?",(assignment_id,))
    except Exception:
        if created_file and path is not None: path.unlink(missing_ok=True)
        raise
    return {"id":rid,"status":"pending"}
@app.post("/api/v1/recordings/{recording_id}/review")
def review_recording(recording_id:str,x:Decision,user=Depends(require("REVIEW_RECORDINGS"))): return _review("recording",recording_id,x,user)
def _decode_manifest(value):
    if isinstance(value,dict): return value
    if isinstance(value,str):
        try: return json.loads(value)
        except ValueError: return {}
    return {}

def _new_batch_records(language_id:str):
    with db() as c:
        rows=c.execute("""SELECT s.id AS sentence_id,s.language_id,s.text,s.english,d.name AS dialect,r.id AS recording_id,r.audio_path,r.duration_seconds,r.sample_rate,r.channels,r.bit_depth,r.format,r.created_at AS submitted_at FROM sentences s LEFT JOIN dialects d ON d.id=s.dialect_id LEFT JOIN recordings r ON r.sentence_id=s.id AND r.status='approved' AND EXISTS (SELECT 1 FROM consents rc WHERE rc.user_id=r.user_id AND rc.scope='PUBLIC_DATASET' AND rc.granted=TRUE) WHERE s.language_id=? AND s.status='approved' AND EXISTS (SELECT 1 FROM consents sc WHERE sc.user_id=s.creator_id AND sc.scope='PUBLIC_DATASET' AND sc.granted=TRUE) ORDER BY s.created_at,r.created_at""",(language_id,)).fetchall()
        previous=c.execute("SELECT manifest FROM dataset_versions WHERE language_id=? AND status='published'",(language_id,)).fetchall()
    already_published=set()
    for item in previous: already_published.update(_decode_manifest(item["manifest"]).get("sample_keys",[]))
    records=[]
    for row in rows:
        sentence_id=str(row["sentence_id"]); recording_id=str(row["recording_id"]) if row["recording_id"] else None
        sample_key=f"audio:{recording_id}" if recording_id else f"sentence:{sentence_id}"
        if sample_key in already_published: continue
        audio_name=f"audio/{recording_id}.wav" if recording_id else None
        record={"sample_id":recording_id or sentence_id,"sentence_id":sentence_id,"recording_id":recording_id,"language_id":str(row["language_id"]),"swahili":row["text"],"english":row["english"],"dialect":row["dialect"],"audio_file":audio_name,"duration_seconds":row["duration_seconds"],"sample_rate":row["sample_rate"],"channels":row["channels"],"bit_depth":row["bit_depth"],"format":row["format"] if recording_id else None,"review_status":"approved","submitted_at":row["submitted_at"] if recording_id else None}
        audio_path=None
        if recording_id:
            audio_path=audio_file_path(row["audio_path"] or "")
            if not audio_path.is_file(): raise HTTPException(500,f"Approved audio for sample {recording_id} is missing")
        records.append({"key":sample_key,"record":record,"audio_path":audio_path})
    return records

def _safe_dataset_code(value):
    return re.sub(r"[^a-zA-Z0-9_-]+","-",value or "language").strip("-").lower() or "language"

def _json_default(value):
    return value.isoformat() if hasattr(value,"isoformat") else str(value)

@app.get("/api/v1/datasets/catalog")
def dataset_catalog():
    with db() as c: languages=[dict(row) for row in c.execute("SELECT id,name,native_name,iso_code,countries,family,status FROM languages ORDER BY name")]
    catalog=[]
    for language in languages:
        with db() as c:
            count=c.execute("SELECT count(*) AS batch_count FROM dataset_versions WHERE language_id=? AND status='published'",(language["id"],)).fetchone()["batch_count"]
            latest=c.execute("SELECT id,version,record_count,published_at FROM dataset_versions WHERE language_id=? AND status='published' ORDER BY published_at DESC,created_at DESC LIMIT 1",(language["id"],)).fetchone()
        catalog.append({"language":language,"published_batches":count,"available":bool(latest),"latest_batch":dict(latest) if latest else None})
    return catalog

@app.get("/api/v1/datasets/batches")
def admin_dataset_batches(user=Depends(require("ADMIN"))):
    with db() as c: languages=[dict(row) for row in c.execute("SELECT id,name,native_name,iso_code,status FROM languages ORDER BY name")]
    result=[]
    for language in languages:
        with db() as c:
            batches=[dict(row) for row in c.execute("SELECT id,version,record_count,status,published_at,created_at FROM dataset_versions WHERE language_id=? ORDER BY created_at DESC",(language["id"],))]
        result.append({**language,"batches":batches,"ready_count":len(_new_batch_records(language["id"]))})
    return result

@app.post("/api/v1/datasets/batches/{language_id}/publish")
def publish_dataset_batch(language_id:str,user=Depends(require("ADMIN"))):
    if not ALLOW_DATASET_PUBLISH:
        raise HTTPException(503,"Dataset publishing is paused until durable audio and batch-file storage is connected.")
    with db() as c: language=c.execute("SELECT id,name,iso_code FROM languages WHERE id=?",(language_id,)).fetchone()
    if not language: raise HTTPException(404,"Language project not found")
    ready=_new_batch_records(language_id)
    if not ready: raise HTTPException(409,"No new approved, consented data is ready for release. This language is still being collected or reviewed.")
    with db() as c:
        count=c.execute("SELECT count(*) AS batch_count FROM dataset_versions WHERE language_id=?",(language_id,)).fetchone()["batch_count"]
    version=f"batch-{count+1:03d}"; batch_id=str(uuid.uuid4()); safe_code=_safe_dataset_code(language["iso_code"] or language["name"])
    relative_dir=Path(safe_code)/version; batch_dir=BATCH_DIR/relative_dir; batch_dir.mkdir(parents=True,exist_ok=True)
    relative_json=relative_dir/f"{batch_id}.json"; relative_zip=relative_dir/f"{batch_id}.zip"
    json_path=BATCH_DIR/relative_json; archive_path=BATCH_DIR/relative_zip
    json_temp=json_path.with_suffix(".json.tmp"); zip_temp=archive_path.with_suffix(".zip.tmp")
    records=[item["record"] for item in ready]; payload={"dataset":"African Data Collection","language":{"id":str(language["id"]),"name":language["name"],"iso_code":language["iso_code"]},"batch":{"id":batch_id,"version":version,"record_count":len(records)},"records":records}
    encoded=json.dumps(payload,ensure_ascii=False,indent=2,default=_json_default)
    try:
        json_temp.write_text(encoded+"\n",encoding="utf-8")
        with zipfile.ZipFile(zip_temp,"w",zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("dataset.json",encoded+"\n")
            for item in ready:
                record=item["record"]; sample_id=record["sample_id"]
                language_folder=safe_code
                archive.writestr(f"transcripts/{language_folder}/{sample_id}.txt",record["swahili"]+"\n")
                archive.writestr(f"transcripts/en/{sample_id}.txt",record["english"]+"\n")
                if item["audio_path"]: archive.write(item["audio_path"],record["audio_file"])
            archive.writestr("README.txt",f"African Data Collection\nLanguage: {language['name']}\nBatch: {version}\nRecords: {len(records)}\n\nThe included dataset.json links each sentence to its optional WAV file by stable sample and sentence IDs. Only approved, consented material is included. Contributor account details and storage paths are excluded.\n")
        os.replace(json_temp,json_path); os.replace(zip_temp,archive_path)
        manifest={"sample_keys":[item["key"] for item in ready]}
        with db() as c:
            c.execute("INSERT INTO dataset_versions(id,language_id,version,manifest,status,archive_path,json_path,record_count,published_at) VALUES(?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",(batch_id,language_id,version,json.dumps(manifest),"published",relative_zip.as_posix(),relative_json.as_posix(),len(records)))
    except Exception:
        json_temp.unlink(missing_ok=True); zip_temp.unlink(missing_ok=True); json_path.unlink(missing_ok=True); archive_path.unlink(missing_ok=True)
        raise
    return {"id":batch_id,"language_id":language_id,"language":language["name"],"version":version,"record_count":len(records),"status":"published","downloads":{"zip":f"/api/v1/datasets/batches/{batch_id}/download/zip","json":f"/api/v1/datasets/batches/{batch_id}/download/json"}}

@app.get("/api/v1/datasets/batches/{batch_id}/download/{file_format}")
def download_dataset_batch(batch_id:str,file_format:Literal["zip","json"]):
    field="archive_path" if file_format=="zip" else "json_path"
    with db() as c: batch=c.execute(f"SELECT dv.{field},dv.version,l.iso_code,l.name FROM dataset_versions dv JOIN languages l ON l.id=dv.language_id WHERE dv.id=? AND dv.status='published'",(batch_id,)).fetchone()
    if not batch: raise HTTPException(404,"Published language batch not found")
    relative=Path(batch[field]); base=BATCH_DIR.resolve(); path=(base/relative).resolve()
    if base not in path.parents: raise HTTPException(500,"Dataset batch file path is invalid")
    if not path.is_file(): raise HTTPException(404,"The published batch file is unavailable on this server")
    safe_code=_safe_dataset_code(batch["iso_code"] or batch["name"])
    media="application/zip" if file_format=="zip" else "application/json"
    return FileResponse(path,media_type=media,filename=f"adc-{safe_code}-{batch['version']}.{file_format}")

@app.get("/api/v1/datasets/{language_id}.json")
def dataset(language_id:str):
    with db() as c: batch=c.execute("SELECT id FROM dataset_versions WHERE language_id=? AND status='published' ORDER BY published_at DESC,created_at DESC LIMIT 1",(language_id,)).fetchone()
    if not batch: raise HTTPException(409,"No published data batch is available for this language yet. It is still being collected.")
    return download_dataset_batch(str(batch["id"]),"json")

@app.get("/api/v1/datasets/{language_id}.zip")
def dataset_zip(language_id:str,mode:Literal["full","audio","swahili","parallel"]="full"):
    with db() as c: batch=c.execute("SELECT id FROM dataset_versions WHERE language_id=? AND status='published' ORDER BY published_at DESC,created_at DESC LIMIT 1",(language_id,)).fetchone()
    if not batch: raise HTTPException(409,"No published data batch is available for this language yet. It is still being collected.")
    return download_dataset_batch(str(batch["id"]),"zip")
@app.post("/api/v1/consent")
def update_consent(x:ConsentIn,user=Depends(current)):
    if x.scope not in {"PUBLIC_DATASET","AUDIO_COLLECTION"}: raise HTTPException(422,"Unknown consent scope")
    with db() as c:
        row=c.execute("SELECT id FROM consents WHERE user_id=? AND scope=? ORDER BY created_at DESC LIMIT 1",(user["id"],x.scope)).fetchone()
        if row: c.execute("UPDATE consents SET granted=?,created_at=CURRENT_TIMESTAMP WHERE id=?",(x.granted,row["id"]))
        else: c.execute("INSERT INTO consents(id,user_id,scope,granted) VALUES(?,?,?,?)",(str(uuid.uuid4()),user["id"],x.scope,x.granted))
    return {"scope":x.scope,"granted":x.granted}
@app.get("/api/v1/stats")
def stats(user=Depends(current)):
    with db() as c:
        uid=user["id"]
        return {"sentences":c.execute("SELECT count(*) FROM sentences WHERE creator_id=?",(uid,)).fetchone()[0],"recordings":c.execute("SELECT count(*) FROM recordings WHERE user_id=?",(uid,)).fetchone()[0],"recordings_by_status":[dict(x) for x in c.execute("SELECT status,count(*) AS count FROM recordings WHERE user_id=? GROUP BY status",(uid,))]}



