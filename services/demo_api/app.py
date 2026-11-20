"""ORO educational MVP API. Demo mode uses explicit simulated records, not trained production models."""
from __future__ import annotations
import csv, io, json, os, random, sqlite3, hashlib, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'ml' / 'outputs'
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / 'oro_demo.sqlite3'
app=FastAPI(title='ORO Prototype API', version='0.1.0', description='Mode démonstration avec données simulées explicitement')
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:8080','http://127.0.0.1:8080','http://localhost:8000'], allow_credentials=True, allow_methods=['*'],allow_headers=['*'])

def conn():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c

def init_db():
 with conn() as db:
  db.executescript('''CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,created_at TEXT NOT NULL,lat REAL NOT NULL,lon REAL NOT NULL,kind TEXT NOT NULL,status TEXT NOT NULL,source TEXT NOT NULL,priority INTEGER NOT NULL,image_path TEXT,model_version TEXT);
  CREATE TABLE IF NOT EXISTS collections(id TEXT PRIMARY KEY,report_id TEXT,created_at TEXT,status TEXT);
  CREATE TABLE IF NOT EXISTS model_versions(model TEXT PRIMARY KEY,version TEXT NOT NULL,artifact TEXT,mode TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS training_jobs(id TEXT PRIMARY KEY,model TEXT,status TEXT,created_at TEXT,notes TEXT);
  CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,created_at TEXT,operation TEXT,detail TEXT);''')
  db.execute("INSERT OR IGNORE INTO model_versions VALUES ('mobile-filter','0.0.0',NULL,'UNTRAINED')")

def now():return datetime.now(timezone.utc).isoformat()

def audit(db, op, detail):db.execute('INSERT INTO audit(created_at,operation,detail) VALUES(?,?,?)',(now(),op,detail))

@app.on_event('startup')
def startup():init_db()

@app.get('/api/v1/health')
def health():return {'status':'ok','mode':'SIMULATION','trained_model_active':False}

class ReportIn(BaseModel):
 lat:float=Field(ge=-90,le=90);lon:float=Field(ge=-180,le=180)
 kind:str='depot_sauvage';priority:int=Field(default=2,ge=1,le=3)
 source:str='simulation'

@app.post('/api/v1/reports')
def add_report(item:ReportIn):
 if item.kind not in ('bac_plein','depot_sauvage','dechets_visibles'):raise HTTPException(422,'Type invalide')
 rid=str(uuid.uuid4())
 with conn() as db:
  db.execute('INSERT INTO reports VALUES (?,?,?,?,?,?,?,?,?,?)',(rid,now(),item.lat,item.lon,item.kind,'A_VALIDER',item.source,item.priority,None,'none'))
  audit(db,'report.created',rid)
 return {'id':rid,'status':'A_VALIDER','source':item.source}

@app.post('/api/v1/reports/photo')
async def upload_photo(file:UploadFile=File(...),lat:float=Form(...),lon:float=Form(...),kind:str=Form('depot_sauvage')):
 if not -90<=lat<=90 or not -180<=lon<=180:raise HTTPException(422,'Position invalide')
 if kind not in ('bac_plein','depot_sauvage','dechets_visibles'):raise HTTPException(422,'Type invalide')
 content=await file.read(5_000_001)
 if len(content)>5_000_000:raise HTTPException(413,'Photo trop volumineuse')
 try:
  from PIL import Image
  im=Image.open(io.BytesIO(content));im.verify()
 except Exception:raise HTTPException(415,'Image invalide')
 rid=str(uuid.uuid4()); images=DATA/'uploads';images.mkdir(exist_ok=True)
 # Only re-encoded image bytes should be used in production; here format is fixed and EXIF stripped.
 from PIL import Image
 im=Image.open(io.BytesIO(content)).convert('RGB'); im.thumbnail((1600,1600))
 im.save(images/f'{rid}.jpg',quality=80)
 with conn() as db:
  db.execute('INSERT INTO reports VALUES (?,?,?,?,?,?,?,?,?,?)',(rid,now(),lat,lon,kind,'A_VALIDER','mobile',2,str(images/f'{rid}.jpg'),'none'))
  audit(db,'report.photo_uploaded',rid)
 return {'id':rid,'status':'A_VALIDER','vision':{'mode':'NOT_CONFIGURED','message':'Aucune IA serveur entraînée; vérification opérateur nécessaire'}}

@app.get('/api/v1/reports')
def reports(limit:int=100,status:Optional[str]=None):
 limit=max(1,min(500,limit))
 with conn() as db:
  if status:rows=db.execute('SELECT * FROM reports WHERE status=? ORDER BY created_at DESC LIMIT ?',(status,limit)).fetchall()
  else:rows=db.execute('SELECT * FROM reports ORDER BY created_at DESC LIMIT ?',(limit,)).fetchall()
 return [dict(r) for r in rows]

@app.get('/api/v1/incidents/geojson')
def geojson():
 rows=reports(500)
 return {'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[r['lon'],r['lat']]},'properties':{k:v for k,v in r.items() if k not in ('lat','lon','image_path')}} for r in rows]}

class StatusIn(BaseModel):status:str
@app.patch('/api/v1/reports/{rid}')
def update_report(rid:str,item:StatusIn):
 if item.status not in ('A_VALIDER','VALIDE','PLANIFIE','COLLECTE','REJETE'):raise HTTPException(422,'Statut invalide')
 with conn() as db:
  cursor=db.execute('UPDATE reports SET status=? WHERE id=?',(item.status,rid))
  if not cursor.rowcount:raise HTTPException(404,'Introuvable')
  audit(db,'report.status',f'{rid}: {item.status}')
 return {'id':rid,'status':item.status}

@app.post('/api/v1/demo/seed')
def seed(days:int=60,n:int=160):
 if not (7<=days<=365 and 1<=n<=1000):raise HTTPException(422,'Paramètres hors limites')
 rng=random.Random(20261119)
 zones=[('Mokolo',3.871,11.509),('Melen',3.861,11.489),('Essos',3.883,11.539),('Biyem-Assi',3.832,11.485),('Mvog-Mbi',3.848,11.529)]
 with conn() as db:
  db.execute("DELETE FROM reports WHERE source='simulation'")
  for j in range(n):
   name,lat,lon=zones[j%len(zones)]
   when=(datetime.now(timezone.utc)-timedelta(days=rng.randrange(days),hours=rng.randrange(24))).isoformat()
   db.execute('INSERT INTO reports VALUES (?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),when,lat+rng.uniform(-.008,.008),lon+rng.uniform(-.008,.008),rng.choice(['bac_plein','depot_sauvage','dechets_visibles']),rng.choice(['VALIDE','COLLECTE','A_VALIDER']), 'simulation',rng.choice([1,2,3]),None,'synthetic'))
  audit(db,'demo.seed',f'{n} simulated reports, {days} days')
 return {'created':n,'days':days,'simulation':True,'zones':[z[0] for z in zones]}

@app.get('/api/v1/metrics')
def metrics():
 with conn() as db:
  total=db.execute('SELECT COUNT(*) FROM reports').fetchone()[0]
  by_kind=[dict(r) for r in db.execute('SELECT kind,COUNT(*) AS count FROM reports GROUP BY kind')]
  statuses=[dict(r) for r in db.execute('SELECT status,COUNT(*) AS count FROM reports GROUP BY status')]
 return {'reports':total,'by_kind':by_kind,'by_status':statuses,'source':'mixture: inspect report.source; data may be synthetic'}

@app.get('/api/v1/forecast')
def forecast(days:int=7):
 days=max(1,min(days,30))
 with conn() as db:
  recent=db.execute("SELECT COUNT(*) FROM reports WHERE created_at>=? AND status!='REJETE'",((datetime.now(timezone.utc)-timedelta(days=14)).isoformat(),)).fetchone()[0]
 avg=recent/14
 return {'method':'naive_mean_14d_NOT_ML','simulation_warning':True,'forecast':[{'day':(datetime.now(timezone.utc)+timedelta(days=i)).date().isoformat(),'expected_reports':round(avg,2)} for i in range(1,days+1)],'warning':'Volume de signalements, PAS niveau de remplissage; ne pas utiliser opérationnellement'}

@app.get('/api/v1/routes/suggest')
def route_suggest(max_stops:int=20):
 # Demo order by priority only; not an optimized vehicle route.
 with conn() as db:
  rows=[dict(x) for x in db.execute("SELECT id,lat,lon,priority,kind FROM reports WHERE status IN ('VALIDE','A_VALIDER') ORDER BY priority DESC,created_at ASC LIMIT ?",(max(1,min(100,max_stops)),))]
 return {'algorithm':'priority_sort_ONLY','optimized':False,'requires_human_approval':True,'stops':rows,'warning':'Sans réseau routier et capacités de véhicules, ce résultat N EST PAS une optimisation VRP.'}

@app.get('/api/v1/models/mobile/latest')
def latest_model():
 with conn() as db:row=db.execute("SELECT * FROM model_versions WHERE model='mobile-filter'").fetchone()
 return dict(row) if row else {'mode':'UNTRAINED'}

class TrainingIn(BaseModel):model:str='mobile-filter'
@app.post('/api/v1/admin/training-jobs')
def training_job(item:TrainingIn):
 if item.model not in ('mobile-filter','server-vision','waste-forecast'):raise HTTPException(422,'Modèle invalide')
 jid=str(uuid.uuid4())
 with conn() as db:
  db.execute('INSERT INTO training_jobs VALUES (?,?,?,?,?)',(jid,item.model,'MANUAL_COMMAND_REQUIRED',now(),'Prototype: commande CLI requise; pas d entraînement lancé depuis HTTP'))
  audit(db,'training.requested',jid)
 return {'id':jid,'status':'MANUAL_COMMAND_REQUIRED','command':'python ml/scripts/train_mobilenet.py --data ml/datasets/prepared/mobile --epochs 3','warning':'Endpoint non sécurisé de démonstration; pas de worker ni entraînement réel'}

@app.get('/api/v1/admin/training-jobs/{jid}')
def training_status(jid:str):
 with conn() as db:row=db.execute('SELECT * FROM training_jobs WHERE id=?',(jid,)).fetchone()
 if row is None:raise HTTPException(404,'Introuvable')
 return dict(row)

@app.get('/api/v1/assistant/report')
def assistant_report():
 data=metrics()
 return {'mode':'DETERMINISTIC_TEMPLATE_NO_LLM','answer':f"Rapport de démonstration : {data['reports']} signalements enregistrés. Ces chiffres peuvent comprendre des données simulées. Aucune recommandation de collecte autonome.",'evidence':data,'llmops':{'faithfulness':'not_evaluated','prompt_version':'template-v1'}}

@app.get('/api/v1/audit')
def audits(limit:int=40):
 with conn() as db:return [dict(x) for x in db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT ?',(max(1,min(100,limit)),))]

DASH=ROOT/'apps'/'dashboard'
if DASH.exists():app.mount('/dashboard',StaticFiles(directory=str(DASH),html=True),name='dashboard')
