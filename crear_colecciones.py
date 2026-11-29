import os
from pymongo import MongoClient

client = MongoClient(os.environ['MONGO_URI'])
db = client[os.environ.get("MONGO_DB", "ISIS2304A24202620")]

existente = db.list_collection_names()
if "wa_resenas" not in existente:
    db.create_collection("wa_resenas")
if "wa_calificaciones" not in existente:
    db.create_collection("wa_calificaciones")

#Se crean índices para evitar duplicados
db["wa_resenas"].create_index(
    [("id_viaje", 1), ("documento_pasajero", 1)],
    unique=True
)
db["wa_calificaciones"].create_index(
    [("id_viaje", 1), ("documento_pasajero", 1)],
    unique=True
)

#Se crean índices para mejorar la búsqueda
db["wa_resenas"].create_index(
    [("documento_conductor", 1), ("estado", 1), ("fecha_creacion", -1)]
)
db["wa_resenas"].create_index(
    [("documento_pasajero", 1), ("fecha_creacion", -1)]
)
db["wa_calificaciones"].create_index(
    [("documento_conductor", 1), ("fecha_creacion", -1)]
)
db["wa_calificaciones"].create_index(
    [("documento_pasajero", 1), ("fecha_creacion", -1)]
)

#Se imprime un mensaje indicando que las colecciones y los índices se han creado correctamente
print("Colecciones:", db.list_collection_names())

print("Índices de wa_resenas:")    
for indice in db["wa_resenas"].list_indexes():
    print("",indice["name"],indice["key"])

print("Índices de wa_calificaciones:")
for indice in db["wa_calificaciones"].list_indexes():
    print("",indice["name"],indice["key"])