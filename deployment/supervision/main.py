import os, json, math, hmac, hashlib, sqlite3, re
from pathlib import Path
from datetime import datetime, timezone, timedelta, date
from urllib.parse import quote
import httpx, jwt
from bson import ObjectId
from pymongo import MongoClient
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from pydantic import BaseModel, Field

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
basic=HTTPBasic()
db=MongoClient("mongodb://mongo:27017/?replicaSet=rs0",serverSelectionTimeoutMS=4000,tz_aware=True)["oro"]
ROOT=Path("/app")
STATE="/state/supervision.sqlite3"
ORIGIN=os.environ["PUBLIC_ORIGIN"]
secret=json.loads(Path("/run/keys/predict.json").read_text())
credentials=json.loads(Path("/run/keys/admin.json").read_text())
def require(c:HTTPBasicCredentials=Depends(basic)):
    digest=hashlib.pbkdf2_hmac("sha256",c.password.encode(),bytes.fromhex(credentials["salt"]),600000).hex()
    if not (hmac.compare_digest(c.username.encode(),b"admin") and hmac.compare_digest(digest,credentials["hash"])):
        raise HTTPException(401,"Connexion requise",headers={"WWW-Authenticate":'Basic realm="ORO supervision"'})
    return c.username

@app.middleware("http")
async def headers(req,call_next):
    response=await call_next(req)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    if req.url.path == "/dashboard/demo/":
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self' https://unpkg.com; style-src 'self' https://unpkg.com 'unsafe-inline'; img-src 'self' data: https://tile.openstreetmap.org; connect-src 'self' https://router.project-osrm.org; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

def write_guard(req:Request):
    if req.headers.get("origin")!=ORIGIN or req.headers.get("content-type","").split(";")[0]!="application/json":
        raise HTTPException(403,"Origine ou format interdit")

def connect():
    c=sqlite3.connect(STATE,timeout=10)
    c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS operations(zone TEXT PRIMARY KEY, status TEXT NOT NULL, team TEXT NOT NULL, planned TEXT NOT NULL, updated TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS mappings(zone TEXT PRIMARY KEY, sector TEXT NOT NULL, incident TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY, zone TEXT, action TEXT, detail TEXT, at TEXT)")
    c.commit()
    return c
def iso(d):
    return d.astimezone(timezone.utc).isoformat() if isinstance(d,datetime) else None
def now(): return datetime.now(timezone.utc)
def ident(s):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",s): raise HTTPException(422,"Identifiant invalide")
    return s
def coords(r):
    try:
        a,b=r.get("latitude"),r.get("longitude")
        if a is None or b is None:
            b,a=(r.get("location") or r.get("localisation"))["coordinates"][:2]
        a,b=float(a),float(b)
        if math.isfinite(a) and math.isfinite(b) and abs(a)<=90 and abs(b)<=180:return [a,b]
    except (TypeError,KeyError,ValueError,IndexError):pass
    return None

def prediction(method,path,scope=None,payload=None):
    hdr={}
    if scope:
        t=now()
        hdr["Authorization"]="Bearer "+jwt.encode({"sub":"oro-supervision","iss":secret["issuer"],"aud":secret["audience"],"iat":t,"exp":t+timedelta(minutes=2),"scope":scope,"zones":["*"]},secret["secret"],algorithm="HS256")
    try:
        r=httpx.request(method,"http://gateway:8080/api/v1/"+path,headers=hdr,json=payload,timeout=25,trust_env=False)
        return {"http":r.status_code,"result":r.json()}
    except (httpx.HTTPError,ValueError):
        return {"http":503,"result":{"code":"PREDICT_UNAVAILABLE","message":"Service de Christ indisponible"}}

@app.get("/dashboard/",dependencies=[Depends(require)])
def index(): return FileResponse(ROOT/"index.html",media_type="text/html")
@app.get("/dashboard/app.js",dependencies=[Depends(require)])
def js():return FileResponse(ROOT/"app.js",media_type="application/javascript")
@app.get("/dashboard/style.css",dependencies=[Depends(require)])
def css():return FileResponse(ROOT/"style.css",media_type="text/css")

@app.get("/dashboard/api/state",dependencies=[Depends(require)])
def state():
    # No emails, password hashes, auth tokens, or citizen identifiers leave the API.
    reports=[]
    for r in db.signalements.find({},{"date_creation":1,"statut":1,"statut_pipeline":1,"raison_rejet":1,"green_token_attribue":1,"latitude":1,"longitude":1,"location":1,"localisation":1,"image.provider":1}).sort("date_creation",-1).limit(300):
        d=db.decisions.find_one({"signalement_id":str(r["_id"])}) or {}
        reports.append({"id":str(r["_id"]),"date":iso(r.get("date_creation")),"coords":coords(r),"public":r.get("statut"),"pipeline":r.get("statut_pipeline"),"decision":d.get("statut_metier") or d.get("statut"),"score":d.get("waste_score"),"model":d.get("model_version"),"reason":d.get("raison_metier") or d.get("raison") or r.get("raison_rejet"),"zone":d.get("zone_id"),"tokens":d.get("tokens",0),"credited":r.get("green_token_attribue",False),"photo":(r.get("image") or {}).get("provider")=="local"})
    with connect() as c:
        ops={r["zone"]:dict(r) for r in c.execute("SELECT * FROM operations")}
        mappings={r["zone"]:dict(r) for r in c.execute("SELECT * FROM mappings")}
        journal=[dict(r) for r in c.execute("SELECT * FROM journal ORDER BY id DESC LIMIT 100")]
    zones=[{"id":str(z["_id"]),"coords":coords(z),"status":z.get("statut"),"valid":z.get("nb_valides",0),"operation":ops.get(str(z["_id"])),"mapping":mappings.get(str(z["_id"]))} for z in db.zones.find({},{"latitude":1,"longitude":1,"statut":1,"nb_valides":1}).limit(500)]
    counts={r["_id"]:r["n"] for r in db.signalements.aggregate([{"$group":{"_id":"$statut_pipeline","n":{"$sum":1}}}])}
    total=sum(r["n"] for r in db.outbox.aggregate([{"$match":{"statut":"envoye","type":"GREEN_TOKENS_ATTRIBUTION"}},{"$group":{"_id":None,"n":{"$sum":"$payload.tokens"}}}]))
    return {"counts":counts,"tokens":total,"reports":reports,"zones":zones,"journal":journal,"prediction":prediction("GET","health/live"),"model":prediction("GET","models/active","ml:read")}

@app.get("/dashboard/api/photo/{sid}",dependencies=[Depends(require)])
def photo(sid:str):
    if not ObjectId.is_valid(sid):raise HTTPException(404)
    r=db.signalements.find_one({"_id":ObjectId(sid)},{"image":1}) or {}
    image=r.get("image") or {}
    name=image.get("file_id","")
    if image.get("provider")!="local" or not re.fullmatch(r"[a-f0-9]{32}\.(jpg|jpeg|png)",name,re.I):raise HTTPException(404)
    p=Path("/photos")/name
    if not p.is_file() or p.is_symlink():raise HTTPException(404)
    return FileResponse(p,media_type="image/png" if p.suffix.lower()==".png" else "image/jpeg")

class Operation(BaseModel):
    status:str
    team:str=Field(max_length=100)
    planned:str=Field(max_length=40)
@app.post("/dashboard/api/operation/{zone}",dependencies=[Depends(require),Depends(write_guard)])
def operation(zone:str,o:Operation):
    ident(zone)
    z=db.zones.find_one({"_id":zone})
    if not z or z.get("statut") not in ("confirmee","deja_signalee"):raise HTTPException(409,"Zone non confirmee")
    if o.status not in ("PLANIFIE","EN_COURS","COLLECTE","ANNULE") or not o.team.strip():raise HTTPException(422,"Etat ou equipe invalide")
    try: date.fromisoformat(o.planned)
    except ValueError: raise HTTPException(422,"Date AAAA-MM-JJ requise")
    t=now().isoformat()
    with connect() as c:
        c.execute("INSERT INTO operations VALUES(?,?,?,?,?) ON CONFLICT(zone) DO UPDATE SET status=excluded.status,team=excluded.team,planned=excluded.planned,updated=excluded.updated",(zone,o.status,o.team,o.planned,t))
        c.execute("INSERT INTO journal(zone,action,detail,at) VALUES(?,?,?,?)",(zone,"collecte",json.dumps(o.model_dump(),ensure_ascii=False),t))
    return {"ok":True}

class Mapping(BaseModel):
    sector:str
    incident:str
    verified:bool
@app.post("/dashboard/api/mapping/{zone}",dependencies=[Depends(require),Depends(write_guard)])
def mapping(zone:str,m:Mapping):
    ident(zone);ident(m.sector);ident(m.incident)
    z=db.zones.find_one({"_id":zone})
    if not m.verified or not z or z.get("statut") not in ("confirmee","deja_signalee"):raise HTTPException(409,"Confirmation humaine et zone valide requises")
    with connect() as c:
        old=c.execute("SELECT * FROM mappings WHERE zone=?",(zone,)).fetchone()
        if old and (old["sector"],old["incident"])!=(m.sector,m.incident):raise HTTPException(409,"Mapping immutable; correction de revision necessaire")
        if c.execute("SELECT 1 FROM mappings WHERE incident=? AND sector!=?",(m.incident,m.sector)).fetchone():raise HTTPException(409,"Incident deja associe a un autre secteur")
        c.execute("INSERT OR IGNORE INTO mappings VALUES(?,?,?)",(zone,m.sector,m.incident))
    return {"ok":True}

@app.post("/dashboard/api/sync/{zone}",dependencies=[Depends(require),Depends(write_guard)])
def sync(zone:str):
    ident(zone)
    with connect() as c:
        m=c.execute("SELECT * FROM mappings WHERE zone=?",(zone,)).fetchone()
    if not m:raise HTTPException(409,"Definir secteur stable et incident verifie")
    result=prediction("POST","zones","ingest:write",{"zone_id":m["sector"],"name":m["sector"]})
    if result["http"] not in (200,201):return result
    events=[]; skipped=0
    for d in db.decisions.find({"zone_id":zone,"statut_metier":"valide"}):
        sid=d["signalement_id"]
        if not ObjectId.is_valid(sid):skipped+=1;continue
        r=db.signalements.find_one({"_id":ObjectId(sid)},{"date_creation":1})
        out=db.outbox.find_one({"_id":"green_tokens:"+sid,"type":"GREEN_TOKENS_ATTRIBUTION"})
        if not r or not out or not r.get("date_creation") or not out.get("created_at"):skipped+=1;continue
        events.append({"schema_version":"1.0","event_id":"oro-validated:"+sid,"report_id":sid,"revision":1,"incident_id":m["incident"],"zone_id":m["sector"],"occurred_at":iso(r["date_creation"]),"validated_at":iso(out["created_at"]),"updated_at":iso(out["created_at"]),"status":"VALIDATED"})
    total={"inserted":0,"duplicates":0,"quarantined":0}
    for i in range(0,len(events),500):
        res=prediction("POST","events","ingest:write",{"events":events[i:i+500]})
        if res["http"]!=200:return {"partial":total,"error":res,"skipped":skipped}
        for k in total:total[k]+=res["result"][k]
    return {"counts":total,"skipped":skipped,"coverage":"Non attestee automatiquement"}

class Forecast(BaseModel):
    sector:str
    horizon:int
@app.post("/dashboard/api/forecast",dependencies=[Depends(require),Depends(write_guard)])
def forecast(f:Forecast):
    ident(f.sector)
    if f.horizon not in (24,72):raise HTTPException(422)
    return prediction("POST","predictions","prediction:write",{"zone_id":f.sector,"horizon_h":f.horizon})

class Coverage(BaseModel):
    sector:str
    day:date
    verified:bool
    evidence:str=Field(min_length=12,max_length=400)
@app.post("/dashboard/api/coverage",dependencies=[Depends(require),Depends(write_guard)])
def coverage(v:Coverage):
    from zoneinfo import ZoneInfo
    ident(v.sector)
    if not v.verified or v.day>=now().astimezone(ZoneInfo("Africa/Douala")).date():
        raise HTTPException(422,"Jour termine et attestation humaine obligatoires")
    with connect() as c:
        mappings=c.execute("SELECT zone FROM mappings WHERE sector=?",(v.sector,)).fetchall()
    if not mappings:raise HTTPException(409,"Secteur non configure")
    for row in mappings:
        r=sync(row["zone"])
        if "counts" not in r or r["counts"]["quarantined"] or r["skipped"]:
            raise HTTPException(409,"Synchronisation incomplete; couverture refusee")
    result=prediction("POST","coverage","ingest:write",{"zone_id":v.sector,"day":v.day.isoformat()})
    if result["http"]==201:
        with connect() as c:
            c.execute("INSERT INTO journal(zone,action,detail,at) VALUES(?,?,?,?)",(v.sector,"coverage",json.dumps({"day":v.day.isoformat(),"evidence":v.evidence},ensure_ascii=False),now().isoformat()))
    return result

# Isolated, read-only experimental results. Never queries real MongoDB or writes to Predict.
@app.get("/dashboard/demo/",dependencies=[Depends(require)])
def demo_index():
    return FileResponse(ROOT/"demo.html",media_type="text/html")
@app.get("/dashboard/demo/demo.js",dependencies=[Depends(require)])
def demo_js(): return FileResponse(ROOT/"demo.js",media_type="application/javascript")
@app.get("/dashboard/demo/demo.css",dependencies=[Depends(require)])
def demo_css(): return FileResponse(ROOT/"demo.css",media_type="text/css")
@app.get("/dashboard/demo/data",dependencies=[Depends(require)])
def demo_data():
    p=Path("/state/demo-predictions.json")
    if not p.is_file() or p.stat().st_size>1000000:
        raise HTTPException(404,"Export expérimental absent")
    try:
        data=json.loads(p.read_text())
        if not isinstance(data["predictions"],list): raise ValueError()
        return data
    except (ValueError,KeyError,OSError):
        raise HTTPException(503,"Export expérimental invalide")
