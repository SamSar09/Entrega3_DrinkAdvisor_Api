import os
import json
from pymongo import MongoClient

client = MongoClient(os.environ["MONGO_URI"])
db = client[os.environ.get("MONGO_DB", "ISIS2304A24202620")]

with open("esquema_resenas.json",encoding="utf-8") as archivo:
    esquema_resenas = json.load(archivo)
with open("esquema_calificaciones.json",encoding="utf-8") as archivo:
    esquema_calificaciones = json.load(archivo)
db.command(
    "collMod","wa_resenas",validator={"$jsonSchema":esquema_resenas},validationLevel="strict",validationAction="error"
)
db.command(
    "collMod","wa_calificaciones",validator={"$jsonSchema":esquema_calificaciones},validationLevel="strict",validationAction="error"
)

for coleccion in db.list_collections():
    if coleccion["name"] in ["wa_resenas","wa_calificaciones"]:
        opciones = coleccion["options"]
        print("Colección:", coleccion["name"])
        print("validationLevel:",opciones["validationLevel"])
        print("validationAction:",opciones["validationAction"])
        print("campos obligatorios:", opciones["validator"]["$jsonSchema"]["required"])