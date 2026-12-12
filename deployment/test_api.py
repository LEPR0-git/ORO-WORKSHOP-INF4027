"""ORO test integration only. No production validation or reward calculation."""
import io
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

import jwt
from fastapi import FastAPI, Depends, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from PIL import Image, ImageOps

BASE = Path(os.environ["ORO_DATA_DIR"])
DB = BASE / "reports.sqlite3"
EMAIL = os.environ.get("ORO_TEST_EMAIL", "test@oro.test")
PASSWORD = os.environ["ORO_TEST_PASSWORD"]
KEY = Path(os.environ["ORO_JWT_PRIVATE"]).read_text()
PUB = Path(os.environ["ORO_JWT_PUBLIC"]).read_text()
USER = "oro-test"
ISSUER = "oro-test"
AUDIENCE = "oro-mobile"
Image.MAX_IMAGE_PIXELS = 16_000_000
app = FastAPI(title="ORO TEST", docs_url=None, redoc_url=None, openapi_url=None)
bearer = HTTPBearer(auto_error=False)

def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c

with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS reports (
        id TEXT PRIMARY KEY, utilisateur_id TEXT NOT NULL, date_creation TEXT NOT NULL,
        latitude REAL NOT NULL, longitude REAL NOT NULL, ia_est_valide INTEGER NOT NULL,
        ia_classe TEXT NOT NULL, ia_confiance REAL NOT NULL, ia_modele_version TEXT NOT NULL,
        photo BLOB NOT NULL)""")

class Login(BaseModel):
    email: str
    password: str

def account(auth: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not auth:
        raise HTTPException(401, "Jeton requis")
    try:
        claims = jwt.decode(auth.credentials, PUB, algorithms=["RS256"],
                            issuer=ISSUER, audience=AUDIENCE,
                            options={"require": ["exp", "iat", "sub", "iss", "aud"]})
        if claims["sub"] != USER:
            raise ValueError()
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(401, "Jeton invalide")
    return USER

@app.get("/api/v1/health")
def health():
    return {"status": "ok", "mode": "TEST", "validation_active": False}

@app.post("/api/v1/auth/login")
def login(data: Login):
    a = secrets.compare_digest(data.email.encode(), EMAIL.encode())
    b = secrets.compare_digest(data.password.encode(), PASSWORD.encode())
    if not (a and b):
        raise HTTPException(401, "Identifiants incorrects")
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": USER, "iss": ISSUER, "aud": AUDIENCE,
                        "iat": now, "exp": now + timedelta(hours=2)}, KEY, algorithm="RS256")
    return {"id": USER, "nom": "Test ORO", "email": EMAIL,
            "green_tokens": 0, "access_token": token}

def public(r):
    return {"id": r["id"], "utilisateur_id": r["utilisateur_id"],
            "date_creation": r["date_creation"], "statut": "EN_TRAITEMENT",
            "green_token_attribue": False, "image": None,
            "ia_est_valide": bool(r["ia_est_valide"]), "ia_classe": r["ia_classe"],
            "ia_confiance": r["ia_confiance"], "ia_modele_version": r["ia_modele_version"]}

@app.get("/api/v1/signalements")
def lister(utilisateur_id: str, user: str = Depends(account)):
    if utilisateur_id != user:
        raise HTTPException(403, "Acces refuse")
    with db() as c:
        rows = c.execute("SELECT id,utilisateur_id,date_creation,ia_est_valide,ia_classe,ia_confiance,ia_modele_version FROM reports WHERE utilisateur_id=? ORDER BY date_creation DESC LIMIT 200", (user,)).fetchall()
    return [public(r) for r in rows]

@app.post("/api/v1/signalements", status_code=201)
async def envoyer(utilisateur_id: str = Form(...), latitude: float = Form(...),
                  longitude: float = Form(...), ia_est_valide: bool = Form(...),
                  ia_classe: str = Form(...), ia_confiance: float = Form(...),
                  ia_modele_version: str = Form(...), photo: UploadFile = File(...),
                  user: str = Depends(account)):
    if utilisateur_id != user:
        raise HTTPException(403, "Acces refuse")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180 and 0 <= ia_confiance <= 1
            and 0 < len(ia_classe) <= 200 and 0 < len(ia_modele_version) <= 200
            and (not ia_est_valide or ia_confiance >= .65)):
        raise HTTPException(422, "Signalement invalide")
    raw = await photo.read(5_000_001)
    if len(raw) > 5_000_000:
        raise HTTPException(413, "Photo trop grande")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format != "JPEG" or im.width * im.height > 16_000_000:
                raise ValueError()
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1600, 1600))
            out = io.BytesIO()
            im.save(out, "JPEG", quality=80)
    except Exception:
        raise HTTPException(415, "JPEG invalide")
    rid = uuid.uuid4().hex
    created = datetime.now(timezone.utc).isoformat()
    with db() as c:
        c.execute("INSERT INTO reports VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (rid, user, created, latitude, longitude, int(ia_est_valide),
                   ia_classe, ia_confiance, ia_modele_version, out.getvalue()))
        row = c.execute("SELECT * FROM reports WHERE id=?", (rid,)).fetchone()
    return public(row)
