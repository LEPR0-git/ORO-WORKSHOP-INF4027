"""Internal adapter: validation PATCH -> Auth's idempotent credit API."""
import hmac
import json
import os
import urllib.error
import urllib.request
from urllib.parse import quote

from bson import ObjectId
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, StrictInt, Field
from pymongo import MongoClient

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
db = MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=3000)["oro"]
key = os.environ["INTERNAL_KEY"]

class Decision(BaseModel):
    statut: str
    tokens: StrictInt = Field(ge=0, le=1000)

@app.patch("/api/v1/signalements/{sid}/statut")
def credit(sid: str, body: Decision, authorization: str = Header(""),
           idempotency_key: str = Header("", alias="Idempotency-Key")):
    if not hmac.compare_digest(authorization.encode(), ("Bearer " + key).encode()):
        raise HTTPException(401)
    if not ObjectId.is_valid(sid) or idempotency_key != "green_tokens:" + sid or body.statut != "VALIDE":
        raise HTTPException(422)
    try:
        event = db.outbox.find_one({"_id": idempotency_key, "signalement_id": sid,
                                    "type": "GREEN_TOKENS_ATTRIBUTION"})
        report = db.signalements.find_one({"_id": ObjectId(sid)})
        if not event or not report or event.get("payload") != {"statut": "VALIDE", "tokens": body.tokens}:
            raise HTTPException(409, "Evenement absent ou incompatible")
        uid = event.get("utilisateur_id")
        if not isinstance(uid, str) or not uid or uid != report.get("utilisateur_id", report.get("user_id")):
            raise HTTPException(409, "Utilisateur incompatible")
        req = urllib.request.Request("http://auth:8001/v1/users/" + quote(uid, safe="") + "/green-tokens/credit",
          data=json.dumps({"tokens": body.tokens, "signalement_id": sid, "motif": "SIGNALEMENT_VALIDE"}).encode(),
          headers={"X-API-Key": key, "Idempotency-Key": idempotency_key, "Content-Type": "application/json"},
          method="POST")
        try:
            with urllib.request.urlopen(req, timeout=8) as response:
                result = json.load(response)
        except urllib.error.HTTPError as exc:
            raise HTTPException(exc.code if exc.code in (404,409,422) else 503, "Credit non confirme")
        if result.get("signalement_id") != sid or result.get("utilisateur_id") != uid or result.get("tokens_credites") != body.tokens:
            raise HTTPException(503, "Credit non confirme")
        db.signalements.update_one({"_id": ObjectId(sid)}, {"$set": {"green_token_attribue": body.tokens > 0}})
        return {"ok": True}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Service temporairement indisponible")
