"""API REST de Wheels Alpes - Modulo de resenas y calificaciones (Entrega 3 NoSQL).

Puente entre la aplicacion APEX (Oracle) y MongoDB Atlas.
Variables de entorno (se configuran en Render, nunca en el codigo):
    MONGO_URI  cadena de conexion de Atlas (mongodb+srv://...)
    MONGO_DB   nombre de la base (por defecto: wheels_alpes)
"""
import os
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient

app = FastAPI(title="Wheels Alpes - Resenas API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=10000)
db = client[os.environ.get("MONGO_DB", "wheels_alpes")]


@app.get("/")
def inicio():
    return {"estado": "API Wheels Alpes funcionando"}


@app.get("/salud")
def salud():
    """Verifica la conexion con MongoDB Atlas y lista las colecciones de la base."""
    try:
        client.admin.command("ping")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Sin conexion a MongoDB: {e}")
    return {
        "mongo": "ok",
        "base": db.name,
        "colecciones": sorted(db.list_collection_names()),
        "hora_servidor_utc": datetime.now(timezone.utc).isoformat(),
    }
