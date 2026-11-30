import os
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import DuplicateKeyError

app = FastAPI(title="Wheels Alpes - Resenas API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=10000)
db = client[os.environ.get("MONGO_DB", "wheels_alpes")]
resenas = db["wa_resenas"]
calificaciones = db["wa_calificaciones"]

ESTADOS_VISIBLES = ["publicada", "destacada"]


@app.exception_handler(RequestValidationError)
async def error_validacion(request: Request, exc: RequestValidationError):
    mensajes = []
    for e in exc.errors():
        campo = ".".join(str(x) for x in e.get("loc", []) if x != "body")
        mensajes.append(f"{campo}: {e.get('msg')}")
    return JSONResponse(status_code=422, content={"detail": "Datos invalidos - " + "; ".join(mensajes)})


def ahora():
    return datetime.now(timezone.utc)


def oid(valor: str) -> ObjectId:
    try:
        return ObjectId(valor)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=404, detail="Resena no encontrada")


def fecha(valor):
    return valor.isoformat() if isinstance(valor, datetime) else valor


def resena_json(d: dict) -> dict:
    respuesta = d.get("respuesta")
    return {
        "id": str(d["_id"]),
        "id_viaje": d.get("id_viaje"),
        "documento_conductor": d.get("documento_conductor"),
        "nombre_conductor": d.get("nombre_conductor"),
        "universidad_conductor": d.get("universidad_conductor"),
        "zona_origen": d.get("zona_origen"),
        "documento_pasajero": d.get("documento_pasajero"),
        "nombre_pasajero": d.get("nombre_pasajero"),
        "calificacion": d.get("calificacion"),
        "comentario": d.get("comentario"),
        "fecha_creacion": fecha(d.get("fecha_creacion")),
        "fecha_edicion": fecha(d.get("fecha_edicion")),
        "estado": d.get("estado"),
        "eliminada_por": d.get("eliminada_por"),
        "fecha_eliminacion": fecha(d.get("fecha_eliminacion")),
        "utilidad": d.get("utilidad", 0),
        "tiene_respuesta": "S" if respuesta else "N",
        "respuesta_texto": respuesta.get("texto") if respuesta else None,
        "respuesta_fecha": fecha(respuesta.get("fecha")) if respuesta else None,
        "respuesta_fecha_edicion": fecha(respuesta.get("fecha_edicion")) if respuesta else None,
    }


def calificacion_json(d: dict) -> dict:
    return {
        "id": str(d["_id"]),
        "id_viaje": d.get("id_viaje"),
        "documento_conductor": d.get("documento_conductor"),
        "documento_pasajero": d.get("documento_pasajero"),
        "puntuacion": d.get("puntuacion"),
        "comentario": d.get("comentario"),
        "fecha_creacion": fecha(d.get("fecha_creacion")),
    }


def buscar_resena(id_resena: str) -> dict:
    d = resenas.find_one({"_id": oid(id_resena)})
    if not d:
        raise HTTPException(status_code=404, detail="Resena no encontrada")
    return d


class ResenaNueva(BaseModel):
    id_viaje: str = Field(min_length=1)
    documento_conductor: int
    nombre_conductor: str = Field(min_length=1)
    universidad_conductor: str = Field(min_length=1)
    zona_origen: str = Field(min_length=1)
    documento_pasajero: int
    nombre_pasajero: str = Field(min_length=1)
    calificacion: int = Field(ge=1, le=5)
    comentario: str = Field(min_length=1)


class ResenaEdicion(BaseModel):
    documento_pasajero: int
    calificacion: int = Field(ge=1, le=5)
    comentario: str = Field(min_length=1)


class CalificacionNueva(BaseModel):
    id_viaje: str = Field(min_length=1)
    documento_conductor: int
    documento_pasajero: int
    puntuacion: int = Field(ge=1, le=5)
    comentario: Optional[str] = None


class Respuesta(BaseModel):
    documento_conductor: int
    texto: str = Field(min_length=1)


@app.get("/")
def inicio():
    return {"estado": "API Wheels Alpes funcionando"}


@app.get("/salud")
def salud():
    try:
        client.admin.command("ping")
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Sin conexion a MongoDB: {e}")
    return {
        "mongo": "ok",
        "base": db.name,
        "colecciones": sorted(db.list_collection_names()),
        "hora_servidor_utc": ahora().isoformat(),
    }


@app.post("/resenas", status_code=201)
def crear_resena(r: ResenaNueva):
    if r.documento_conductor == r.documento_pasajero:
        raise HTTPException(status_code=409, detail="Un conductor no puede resenarse a si mismo")
    if resenas.find_one({"id_viaje": r.id_viaje, "documento_pasajero": r.documento_pasajero}):
        raise HTTPException(status_code=409, detail="Ya resenaste este recorrido")
    doc = r.model_dump()
    doc["comentario"] = doc["comentario"].strip()
    doc.update({
        "fecha_creacion": ahora(),
        "fecha_edicion": None,
        "estado": "publicada",
        "eliminada_por": None,
        "fecha_eliminacion": None,
        "utilidad": 0,
        "respuesta": None,
    })
    try:
        res = resenas.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Ya resenaste este recorrido")
    return {"id": str(res.inserted_id)}


@app.put("/resenas/{id_resena}")
def editar_resena(id_resena: str, r: ResenaEdicion):
    d = buscar_resena(id_resena)
    if d["documento_pasajero"] != r.documento_pasajero:
        raise HTTPException(status_code=403, detail="Solo el autor puede editar la resena")
    if d["estado"] == "eliminada":
        raise HTTPException(status_code=409, detail="La resena fue eliminada y no se puede editar")
    resenas.update_one(
        {"_id": d["_id"]},
        {"$set": {"calificacion": r.calificacion, "comentario": r.comentario.strip(), "fecha_edicion": ahora()}},
    )
    return {"id": id_resena, "estado": d["estado"]}


@app.delete("/resenas/{id_resena}")
def eliminar_resena_pasajero(id_resena: str, pasajero: int = Query(...)):
    d = buscar_resena(id_resena)
    if d["documento_pasajero"] != pasajero:
        raise HTTPException(status_code=403, detail="Solo el autor puede eliminar la resena")
    if d["estado"] == "eliminada":
        raise HTTPException(status_code=409, detail="La resena ya estaba eliminada")
    resenas.update_one(
        {"_id": d["_id"]},
        {"$set": {"estado": "eliminada", "eliminada_por": "pasajero", "fecha_eliminacion": ahora()}},
    )
    return {"id": id_resena, "estado": "eliminada"}


@app.get("/conductores/{documento}/resenas")
def resenas_publicas_conductor(
    documento: int,
    orden: Literal["fecha", "utilidad"] = "fecha",
    pagina: int = Query(1, ge=1),
    tamano: int = Query(10, ge=1, le=100),
):
    filtro = {"documento_conductor": documento, "estado": {"$in": ESTADOS_VISIBLES}}
    if orden == "utilidad":
        criterio = [("utilidad", DESCENDING), ("fecha_creacion", DESCENDING)]
    else:
        criterio = [("fecha_creacion", DESCENDING)]
    total = resenas.count_documents(filtro)
    cursor = resenas.find(filtro).sort(criterio).skip((pagina - 1) * tamano).limit(tamano)
    return {
        "total": total,
        "pagina": pagina,
        "tamano": tamano,
        "paginas": (total + tamano - 1) // tamano,
        "items": [resena_json(d) for d in cursor],
    }


@app.get("/pasajeros/{documento}/resenas")
def historial_resenas_pasajero(documento: int):
    cursor = resenas.find({"documento_pasajero": documento}).sort("fecha_creacion", DESCENDING)
    return {"items": [resena_json(d) for d in cursor]}


@app.post("/calificaciones", status_code=201)
def calificar_pasajero(c: CalificacionNueva):
    if c.documento_conductor == c.documento_pasajero:
        raise HTTPException(status_code=409, detail="Un conductor no puede calificarse a si mismo")
    filtro = {
        "id_viaje": c.id_viaje,
        "documento_conductor": c.documento_conductor,
        "documento_pasajero": c.documento_pasajero,
    }
    if calificaciones.find_one(filtro):
        raise HTTPException(status_code=409, detail="Ya calificaste a este pasajero en este recorrido")
    doc = c.model_dump()
    comentario = (doc.get("comentario") or "").strip()
    doc["comentario"] = comentario or None
    doc["fecha_creacion"] = ahora()
    try:
        res = calificaciones.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Ya calificaste a este pasajero en este recorrido")
    return {"id": str(res.inserted_id)}


@app.get("/pasajeros/{documento}/calificaciones")
def calificaciones_pasajero(documento: int):
    cursor = calificaciones.find({"documento_pasajero": documento}).sort("fecha_creacion", DESCENDING)
    return {"items": [calificacion_json(d) for d in cursor]}


@app.get("/conductores/{documento}/calificaciones")
def calificaciones_dadas_conductor(documento: int):
    cursor = calificaciones.find({"documento_conductor": documento}).sort("fecha_creacion", DESCENDING)
    return {"items": [calificacion_json(d) for d in cursor]}


@app.put("/resenas/{id_resena}/respuesta")
def responder_resena(id_resena: str, r: Respuesta):
    d = buscar_resena(id_resena)
    if d["documento_conductor"] != r.documento_conductor:
        raise HTTPException(status_code=403, detail="Solo el conductor resenado puede responder")
    if d["estado"] == "eliminada":
        raise HTTPException(status_code=409, detail="No se puede responder una resena eliminada")
    previa = d.get("respuesta")
    if previa:
        cambios = {"respuesta.texto": r.texto.strip(), "respuesta.fecha_edicion": ahora()}
    else:
        cambios = {"respuesta": {"texto": r.texto.strip(), "fecha": ahora(), "fecha_edicion": None}}
    resenas.update_one({"_id": d["_id"]}, {"$set": cambios})
    return {"id": id_resena, "accion": "editada" if previa else "creada"}


@app.delete("/resenas/{id_resena}/conductor")
def eliminar_resena_conductor(id_resena: str, conductor: int = Query(...)):
    d = buscar_resena(id_resena)
    if d["documento_conductor"] != conductor:
        raise HTTPException(status_code=403, detail="Solo el conductor resenado puede eliminarla")
    if d["estado"] == "eliminada":
        raise HTTPException(status_code=409, detail="La resena ya estaba eliminada")
    resenas.update_one(
        {"_id": d["_id"]},
        {"$set": {"estado": "eliminada", "eliminada_por": "conductor", "fecha_eliminacion": ahora()}},
    )
    return {"id": id_resena, "estado": "eliminada"}


@app.get("/conductores/{documento}/resenas/recibidas")
def historial_resenas_conductor(
    documento: int,
    orden: Literal["fecha", "calificacion"] = "fecha",
    direccion: Literal["asc", "desc"] = "desc",
):
    sentido = ASCENDING if direccion == "asc" else DESCENDING
    if orden == "calificacion":
        criterio = [("calificacion", sentido), ("fecha_creacion", DESCENDING)]
    else:
        criterio = [("fecha_creacion", sentido)]
    cursor = resenas.find({"documento_conductor": documento}).sort(criterio)
    return {"items": [resena_json(d) for d in cursor]}


VISIBLES_CONSULTA = ["publicada", "destacada"]
TIENE_RESPUESTA = {"$cond": [{"$ne": [{"$ifNull": ["$respuesta", None]}, None]}, 1, 0]}


def inicio_dia(valor: date) -> datetime:
    return datetime(valor.year, valor.month, valor.day, 5, 0, 0, tzinfo=timezone.utc)


def rango(desde: Optional[date], hasta: Optional[date]):
    d = inicio_dia(desde) if desde else datetime(2000, 1, 1, tzinfo=timezone.utc)
    h = inicio_dia(hasta) + timedelta(days=1) if hasta else datetime(2100, 1, 1, tzinfo=timezone.utc)
    return d, h


@app.get("/consultas/top-conductores")
def rfc1_top_conductores(desde: Optional[date] = None, hasta: Optional[date] = None, zona: Optional[str] = None):
    d, h = rango(desde, hasta)
    filtro = {"fecha_creacion": {"$gte": d, "$lt": h}, "estado": {"$in": VISIBLES_CONSULTA}}
    if zona:
        filtro["zona_origen"] = zona
    pipeline = [
        {"$match": filtro},
        {"$group": {
            "_id": {
                "documento_conductor": "$documento_conductor",
                "nombre_conductor": "$nombre_conductor",
                "universidad_conductor": "$universidad_conductor",
                "zona_origen": "$zona_origen",
            },
            "promedio_calificacion": {"$avg": "$calificacion"},
            "total_resenas": {"$sum": 1},
            "viajes_con_resena": {"$addToSet": "$id_viaje"},
        }},
        {"$project": {
            "_id": 0,
            "documento_conductor": "$_id.documento_conductor",
            "nombre_conductor": "$_id.nombre_conductor",
            "universidad_conductor": "$_id.universidad_conductor",
            "zona_origen": "$_id.zona_origen",
            "promedio_calificacion": {"$round": ["$promedio_calificacion", 2]},
            "total_resenas": 1,
            "viajes_completados_observados": {"$size": "$viajes_con_resena"},
        }},
        {"$sort": {"promedio_calificacion": -1, "total_resenas": -1}},
        {"$limit": 10},
    ]
    items = list(resenas.aggregate(pipeline))
    for i, x in enumerate(items, start=1):
        x["posicion"] = i
    return {"items": items}


@app.get("/consultas/evolucion/{conductor}")
def rfc2_evolucion(conductor: int, anio: int = Query(..., ge=2000, le=2100)):
    d = inicio_dia(date(anio, 1, 1))
    h = inicio_dia(date(anio + 1, 1, 1))
    pipeline = [
        {"$match": {
            "documento_conductor": conductor,
            "fecha_creacion": {"$gte": d, "$lt": h},
            "estado": {"$in": VISIBLES_CONSULTA},
        }},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m", "date": "$fecha_creacion", "timezone": "America/Bogota"}},
            "promedio_calificacion": {"$avg": "$calificacion"},
            "total_resenas": {"$sum": 1},
        }},
        {"$project": {
            "_id": 0,
            "mes": "$_id",
            "promedio_calificacion": {"$round": ["$promedio_calificacion", 2]},
            "total_resenas": 1,
        }},
        {"$sort": {"mes": 1}},
    ]
    return {"items": list(resenas.aggregate(pipeline))}


@app.get("/consultas/universidad")
def rfc3_universidad(universidad: str = Query(..., min_length=1)):
    pipeline = [
        {"$match": {"estado": {"$in": VISIBLES_CONSULTA}}},
        {"$facet": {
            "conductores": [
                {"$match": {"universidad_conductor": universidad}},
                {"$group": {
                    "_id": {
                        "documento_conductor": "$documento_conductor",
                        "nombre_conductor": "$nombre_conductor",
                        "universidad_conductor": "$universidad_conductor",
                        "zona_origen": "$zona_origen",
                    },
                    "suma_calificaciones": {"$sum": "$calificacion"},
                    "total_resenas": {"$sum": 1},
                    "total_respuestas": {"$sum": TIENE_RESPUESTA},
                }},
            ],
            "zonas": [
                {"$group": {"_id": "$zona_origen", "promedio_zonal": {"$avg": "$calificacion"}}},
                {"$project": {"_id": 0, "zona_origen": "$_id", "promedio_zonal": 1}},
            ],
        }},
        {"$unwind": "$conductores"},
        {"$set": {
            "zona_encontrada": {"$arrayElemAt": [
                {"$filter": {
                    "input": "$zonas",
                    "as": "z",
                    "cond": {"$eq": ["$$z.zona_origen", "$conductores._id.zona_origen"]},
                }},
                0,
            ]},
        }},
        {"$set": {
            "promedio_calificacion": {"$divide": ["$conductores.suma_calificaciones", "$conductores.total_resenas"]},
            "porcentaje_respuesta": {"$multiply": [
                {"$divide": ["$conductores.total_respuestas", "$conductores.total_resenas"]}, 100,
            ]},
        }},
        {"$project": {
            "_id": 0,
            "documento_conductor": "$conductores._id.documento_conductor",
            "nombre_conductor": "$conductores._id.nombre_conductor",
            "universidad_conductor": "$conductores._id.universidad_conductor",
            "zona_origen": "$conductores._id.zona_origen",
            "promedio_calificacion": {"$round": ["$promedio_calificacion", 2]},
            "total_resenas": "$conductores.total_resenas",
            "porcentaje_respuesta": {"$round": ["$porcentaje_respuesta", 2]},
            "promedio_zonal": {"$round": ["$zona_encontrada.promedio_zonal", 2]},
            "debajo_promedio_zonal": {"$cond": [
                {"$lt": ["$promedio_calificacion", "$zona_encontrada.promedio_zonal"]}, "Si", "No",
            ]},
        }},
        {"$sort": {"zona_origen": 1, "promedio_calificacion": -1}},
    ]
    return {"items": list(resenas.aggregate(pipeline))}


@app.get("/tableros/conductor/{conductor}")
def rfa1_indicadores(conductor: int, desde: Optional[date] = None, hasta: Optional[date] = None):
    d, h = rango(desde, hasta)
    pipeline = [
        {"$match": {"documento_conductor": conductor, "fecha_creacion": {"$gte": d, "$lt": h}}},
        {"$group": {
            "_id": None,
            "promedio_general": {"$avg": {"$cond": [{"$in": ["$estado", VISIBLES_CONSULTA]}, "$calificacion", None]}},
            "total_resenas_recibidas": {"$sum": 1},
            "total_respuestas": {"$sum": TIENE_RESPUESTA},
            "resenas_eliminadas": {"$sum": {"$cond": [{"$eq": ["$estado", "eliminada"]}, 1, 0]}},
        }},
        {"$project": {
            "_id": 0,
            "promedio_general": {"$round": ["$promedio_general", 2]},
            "total_resenas_recibidas": 1,
            "porcentaje_respuestas": {"$round": [
                {"$cond": [
                    {"$gt": ["$total_resenas_recibidas", 0]},
                    {"$multiply": [{"$divide": ["$total_respuestas", "$total_resenas_recibidas"]}, 100]},
                    0,
                ]},
                2,
            ]},
            "resenas_eliminadas": 1,
        }},
    ]
    items = list(resenas.aggregate(pipeline))
    if not items:
        items = [{"promedio_general": None, "total_resenas_recibidas": 0, "porcentaje_respuestas": 0, "resenas_eliminadas": 0}]
    return {"items": items}


@app.get("/tableros/conductor/{conductor}/evolucion")
def rfa1_evolucion(conductor: int, desde: Optional[date] = None, hasta: Optional[date] = None):
    d, h = rango(desde, hasta)
    pipeline = [
        {"$match": {
            "documento_conductor": conductor,
            "fecha_creacion": {"$gte": d, "$lt": h},
            "estado": {"$in": VISIBLES_CONSULTA},
        }},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m", "date": "$fecha_creacion", "timezone": "America/Bogota"}},
            "promedio_calificacion": {"$avg": "$calificacion"},
            "total_resenas": {"$sum": 1},
        }},
        {"$project": {
            "_id": 0,
            "mes": "$_id",
            "promedio_calificacion": {"$round": ["$promedio_calificacion", 2]},
            "total_resenas": 1,
        }},
        {"$sort": {"mes": 1}},
    ]
    return {"items": list(resenas.aggregate(pipeline))}


@app.get("/tableros/pasajero/{pasajero}")
def rfa2_tablero(pasajero: int, desde: Optional[date] = None, hasta: Optional[date] = None):
    d, h = rango(desde, hasta)
    pipeline = [
        {"$match": {"documento_pasajero": pasajero, "fecha_creacion": {"$gte": d, "$lt": h}}},
        {"$group": {
            "_id": None,
            "total_resenas_escritas": {"$sum": 1},
            "promedio_calificacion_otorgada": {"$avg": "$calificacion"},
            "resenas_con_respuesta": {"$sum": TIENE_RESPUESTA},
        }},
        {"$project": {
            "_id": 0,
            "tipo": {"$literal": "resenas"},
            "total_resenas_escritas": 1,
            "promedio_calificacion_otorgada": 1,
            "resenas_con_respuesta": 1,
        }},
        {"$unionWith": {
            "coll": "wa_calificaciones",
            "pipeline": [
                {"$match": {"documento_pasajero": pasajero, "fecha_creacion": {"$gte": d, "$lt": h}}},
                {"$group": {
                    "_id": None,
                    "promedio_calificacion_recibida": {"$avg": "$puntuacion"},
                    "total_calificaciones_recibidas": {"$sum": 1},
                }},
                {"$project": {
                    "_id": 0,
                    "tipo": {"$literal": "calificaciones"},
                    "promedio_calificacion_recibida": 1,
                    "total_calificaciones_recibidas": 1,
                }},
            ],
        }},
        {"$group": {
            "_id": None,
            "total_resenas_escritas": {"$max": {"$ifNull": ["$total_resenas_escritas", 0]}},
            "promedio_calificacion_otorgada": {"$max": "$promedio_calificacion_otorgada"},
            "resenas_con_respuesta": {"$max": {"$ifNull": ["$resenas_con_respuesta", 0]}},
            "promedio_calificacion_recibida": {"$max": "$promedio_calificacion_recibida"},
            "total_calificaciones_recibidas": {"$max": {"$ifNull": ["$total_calificaciones_recibidas", 0]}},
        }},
        {"$project": {
            "_id": 0,
            "total_resenas_escritas": 1,
            "promedio_calificacion_otorgada": {"$round": [{"$ifNull": ["$promedio_calificacion_otorgada", 0]}, 2]},
            "resenas_con_respuesta": 1,
            "promedio_calificacion_recibida": {"$round": [{"$ifNull": ["$promedio_calificacion_recibida", 0]}, 2]},
            "total_calificaciones_recibidas": 1,
        }},
    ]
    items = list(resenas.aggregate(pipeline))
    if not items:
        items = [{
            "total_resenas_escritas": 0,
            "promedio_calificacion_otorgada": 0,
            "resenas_con_respuesta": 0,
            "promedio_calificacion_recibida": 0,
            "total_calificaciones_recibidas": 0,
        }]
    return {"items": items}