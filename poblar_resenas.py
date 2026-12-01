import os
import json
import random
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient

client = MongoClient(os.environ["MONGO_URI"])
db = client[os.environ.get("MONGO_DB", "ISIS2304A24202620")]
resenas = db["wa_resenas"]
calificaciones = db["wa_calificaciones"]

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos_oracle.json"), encoding="utf-8") as f:
    datos = json.load(f)

random.seed(2026)
limite = datetime.now(timezone.utc)

comentarios_conductor = {
    5: [
        "Excelente conductor, muy puntual y amable.",
        "Manejo muy seguro, llegue a tiempo a clase.",
        "Todo perfecto, el carro muy limpio y buena musica.",
        "Muy buena experiencia, totalmente recomendado.",
        "Super puntual y respetuoso con todos los pasajeros.",
        "Gran viaje, muy buena conversacion durante el trayecto.",
    ],
    4: [
        "Buen viaje, aunque salio unos minutos tarde.",
        "Conductor amable, el trayecto fue tranquilo.",
        "Buena experiencia en general, volveria a viajar.",
        "Maneja bien, solo le falto avisar un cambio de ruta.",
        "Cumplido y respetuoso, el carro algo pequeno para cuatro.",
    ],
    3: [
        "Viaje normal, nada fuera de lo comun.",
        "Llego tarde al punto de encuentro pero el viaje estuvo bien.",
        "Cumplio, aunque manejaba un poco rapido en algunos tramos.",
        "Regular, la comunicacion antes del viaje no fue clara.",
    ],
    2: [
        "Llego bastante tarde y no aviso.",
        "Manejo algo brusco, no me senti muy comodo.",
        "Cambio el punto de encuentro a ultima hora.",
    ],
    1: [
        "Muy mala experiencia, cancelo casi al llegar.",
        "No respeto los limites de velocidad, no lo recomiendo.",
    ],
}

respuestas = {
    "alta": [
        "Muchas gracias, fue un gusto llevarte.",
        "Gracias por el comentario, nos vemos en el proximo viaje.",
        "Que bueno que te gusto el viaje, gracias.",
    ],
    "media": [
        "Gracias por la observacion, lo tendre en cuenta.",
        "Tienes razon, intentare ser mas puntual.",
    ],
    "baja": [
        "Lamento lo ocurrido, hubo un imprevisto con el trafico.",
        "Disculpa las molestias, voy a mejorar en eso.",
    ],
}

comentarios_pasajero = {
    5: ["Muy puntual y respetuoso.", "Excelente pasajero, muy amable.", "Llego a tiempo al punto de encuentro."],
    4: ["Buen pasajero, sin problemas.", "Amable, solo llego un poco tarde."],
    3: ["Llego tarde al punto de encuentro.", "Normal, poco comunicativo."],
    2: ["Hizo esperar bastante tiempo.", "No aviso que llegaria tarde."],
    1: ["No se presento a tiempo y no respondio mensajes."],
}


def acotar(valor):
    return max(1, min(5, int(round(valor))))


def momento(base, dias_min, dias_max):
    dia = base + timedelta(days=random.randint(dias_min, dias_max))
    valor = dia.replace(hour=random.randint(12, 23), minute=random.randint(0, 59), second=random.randint(0, 59))
    return min(valor, limite - timedelta(minutes=5))


nivel_conductor = {c: random.uniform(2.8, 4.9) for c in datos["conductores"]}
nivel_pasajero = {p: random.uniform(3.2, 5.0) for p in datos["pasajeros"]}

nuevas_resenas = []
nuevas_calificaciones = []
omitidas_resenas = 0
omitidas_calificaciones = 0

for id_viaje, (conductor, fecha_viaje, zona) in datos["viajes"].items():
    fecha_viaje = datetime.strptime(fecha_viaje, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    nombre_conductor, universidad = datos["conductores"][conductor]
    for pasajero in datos["pasajeros_por_viaje"][id_viaje]:
        doc_conductor = int(conductor)
        doc_pasajero = int(pasajero)

        if random.random() < 0.88:
            if resenas.find_one({"id_viaje": id_viaje, "documento_pasajero": doc_pasajero}):
                omitidas_resenas += 1
            else:
                nota = acotar(random.gauss(nivel_conductor[conductor], 0.8))
                creada = momento(fecha_viaje, 0, 12)
                editada = momento(creada, 1, 4) if random.random() < 0.12 else None
                estado = "publicada"
                eliminada_por = None
                fecha_eliminacion = None
                if random.random() < 0.08:
                    estado = "eliminada"
                    eliminada_por = random.choice(["pasajero", "conductor"])
                    fecha_eliminacion = momento(creada, 2, 10)
                elif nota == 5 and random.random() < 0.35:
                    estado = "destacada"
                respuesta = None
                if estado != "eliminada" and random.random() < 0.45:
                    tipo = "alta" if nota >= 4 else ("media" if nota == 3 else "baja")
                    respuesta = {
                        "texto": random.choice(respuestas[tipo]),
                        "fecha": momento(creada, 0, 5),
                        "fecha_edicion": None,
                    }
                nuevas_resenas.append({
                    "id_viaje": id_viaje,
                    "documento_conductor": doc_conductor,
                    "nombre_conductor": nombre_conductor,
                    "universidad_conductor": universidad,
                    "zona_origen": zona,
                    "documento_pasajero": doc_pasajero,
                    "nombre_pasajero": datos["pasajeros"][pasajero],
                    "calificacion": nota,
                    "comentario": random.choice(comentarios_conductor[nota]),
                    "fecha_creacion": creada,
                    "fecha_edicion": editada,
                    "estado": estado,
                    "eliminada_por": eliminada_por,
                    "fecha_eliminacion": fecha_eliminacion,
                    "utilidad": random.randint(0, 15) if estado != "eliminada" else 0,
                    "respuesta": respuesta,
                })

        if random.random() < 0.85:
            if calificaciones.find_one({"id_viaje": id_viaje, "documento_pasajero": doc_pasajero}):
                omitidas_calificaciones += 1
            else:
                puntos = acotar(random.gauss(nivel_pasajero[pasajero], 0.7))
                nuevas_calificaciones.append({
                    "id_viaje": id_viaje,
                    "documento_conductor": doc_conductor,
                    "documento_pasajero": doc_pasajero,
                    "puntuacion": puntos,
                    "comentario": random.choice(comentarios_pasajero[puntos]) if random.random() < 0.7 else None,
                    "fecha_creacion": momento(fecha_viaje, 0, 8),
                })

if nuevas_resenas:
    resenas.insert_many(nuevas_resenas)
if nuevas_calificaciones:
    calificaciones.insert_many(nuevas_calificaciones)

print("Resenas insertadas:", len(nuevas_resenas), "| ya existian:", omitidas_resenas)
print("Calificaciones insertadas:", len(nuevas_calificaciones), "| ya existian:", omitidas_calificaciones)
print("Total wa_resenas:", resenas.count_documents({}))
print("Total wa_calificaciones:", calificaciones.count_documents({}))
