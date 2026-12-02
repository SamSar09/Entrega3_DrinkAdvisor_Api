use("ISIS2304A24202620");

function probar(nombre, operacion) {
  try {
    operacion();
    print("[NO RECHAZADO] " + nombre);
  } catch (e) {
    print("[RECHAZADO] " + nombre + " -> codigo " + e.code + " (" + e.codeName + ")");
  }
}

const base = {
  id_viaje: "V015",
  documento_conductor: NumberInt(1019643929),
  nombre_conductor: "Paula Torres Pena",
  universidad_conductor: "Universidad de los Andes",
  zona_origen: "Barrios Unidos",
  documento_pasajero: NumberInt(1015988000),
  nombre_pasajero: "Manuela Rojas Castro",
  calificacion: NumberInt(4),
  comentario: "Prueba de esquema",
  fecha_creacion: new Date(),
  fecha_edicion: null,
  estado: "publicada",
  eliminada_por: null,
  fecha_eliminacion: null,
  utilidad: NumberInt(0),
  respuesta: null
};

print("RF1 - Crear resena con documentos que no cumplen el esquema");

probar("RF1 calificacion fuera de rango (6)", () =>
  db.wa_resenas.insertOne({ ...base, id_viaje: "PRUEBA_RF1_1", calificacion: NumberInt(6) }));

probar("RF1 sin comentario (campo obligatorio)", () => {
  const { comentario, ...sinComentario } = base;
  db.wa_resenas.insertOne({ ...sinComentario, id_viaje: "PRUEBA_RF1_2" });
});

probar("RF1 documento_conductor como texto", () =>
  db.wa_resenas.insertOne({ ...base, id_viaje: "PRUEBA_RF1_3", documento_conductor: "1019643929" }));

probar("RF1 estado no permitido (aprobada)", () =>
  db.wa_resenas.insertOne({ ...base, id_viaje: "PRUEBA_RF1_4", estado: "aprobada" }));

probar("RF1 fecha_creacion como texto", () =>
  db.wa_resenas.insertOne({ ...base, id_viaje: "PRUEBA_RF1_5", fecha_creacion: "2026-03-10" }));

print("RF2 - Editar una resena existente dejandola fuera del esquema");

const existente = db.wa_resenas.findOne({ estado: "publicada" });
print("Resena usada: " + existente._id + " (viaje " + existente.id_viaje + ", calificacion " + existente.calificacion + ")");

probar("RF2 nueva calificacion 0", () =>
  db.wa_resenas.updateOne({ _id: existente._id }, { $set: { calificacion: NumberInt(0), fecha_edicion: new Date() } }));

probar("RF2 calificacion decimal (3.5)", () =>
  db.wa_resenas.updateOne({ _id: existente._id }, { $set: { calificacion: 3.5, fecha_edicion: new Date() } }));

probar("RF2 comentario numerico", () =>
  db.wa_resenas.updateOne({ _id: existente._id }, { $set: { comentario: 12345, fecha_edicion: new Date() } }));

probar("RF2 fecha_edicion como texto", () =>
  db.wa_resenas.updateOne({ _id: existente._id }, { $set: { fecha_edicion: "ayer" } }));

const despues = db.wa_resenas.findOne({ _id: existente._id });
print("Resena despues de las pruebas: calificacion " + despues.calificacion + ", comentario: " + despues.comentario);
print("Documentos PRUEBA_RF1 insertados: " + db.wa_resenas.countDocuments({ id_viaje: /^PRUEBA_RF1/ }));
