"""Pruebas del CU31: calendario escolar.

Verifica permisos, validaciones de fechas/gestión, solapamiento feriado-vacaciones,
bloqueo por asistencia registrada y bloqueo de asistencia en feriado (integración con CU21).
"""
from datetime import date

from sqlalchemy import text

from app.nucleo import bd


async def _sql(consulta: str, **params):
    async with bd._fabrica() as sesion:
        await sesion.execute(text(consulta), params)
        await sesion.commit()


async def _gestion_2026(cliente, admin) -> dict:
    r = await cliente.get("/academico/gestiones", headers=admin)
    assert r.status_code == 200, r.text
    return next(g for g in r.json() if g["anio"] == 2026)


def _evento(inicio: str, fin: str, tipo="feriado", titulo="Feriado prueba"):
    return {
        "titulo": titulo,
        "tipo_evento": tipo,
        "fecha_inicio_evento": inicio,
        "fecha_fin_evento": fin,
        "descripcion_evento": None,
    }


async def test_cu31_solo_admin_modifica(cliente, admin, profesor):
    g = await _gestion_2026(cliente, admin)
    datos = {**_evento("2026-10-12", "2026-10-12"), "id_gestion": g["id_gestion"]}

    r = await cliente.post("/academico/calendario/eventos", headers=profesor, json=datos)
    assert r.status_code == 403

    # consulta permitida a autenticado
    r = await cliente.get("/academico/calendario/eventos", headers=profesor, params={"id_gestion": g["id_gestion"]})
    assert r.status_code == 200


async def test_cu31_crear_validaciones(cliente, admin):
    g = await _gestion_2026(cliente, admin)
    base = {"id_gestion": g["id_gestion"]}

    # fecha fin < inicio
    r = await cliente.post("/academico/calendario/eventos", headers=admin, json={**_evento("2026-10-12", "2026-10-10"), **base})
    assert r.status_code in (400, 422)

    # fuera de la gestión
    r = await cliente.post("/academico/calendario/eventos", headers=admin, json={**_evento("2025-01-01", "2025-01-01"), **base})
    assert r.status_code == 400
    assert "gestión" in r.json()["detalle"].lower()


async def test_cu31_solapamiento_feriado_vacaciones(cliente, admin):
    g = await _gestion_2026(cliente, admin)
    base = {"id_gestion": g["id_gestion"]}
    r = await cliente.post("/academico/calendario/eventos", headers=admin, json={**_evento("2026-10-05", "2026-10-06", "feriado", "Feriado A"), **base})
    assert r.status_code == 201, r.text

    r = await cliente.post("/academico/calendario/eventos", headers=admin, json={**_evento("2026-10-06", "2026-10-07", "vacaciones", "Vacaciones B"), **base})
    assert r.status_code == 409
    assert "solapa" in r.json()["detalle"].lower()

    # otro tipo sí puede coexistir
    r = await cliente.post("/academico/calendario/eventos", headers=admin, json={**_evento("2026-10-06", "2026-10-06", "acto", "Acto"), **base})
    assert r.status_code == 201, r.text


async def test_cu31_no_feriado_con_asistencia_registrada(cliente, admin):
    g = await _gestion_2026(cliente, admin)
    fecha = "2026-09-14"  # lunes en 3er trimestre (abierto)
    # insertar asistencia directa en una fecha dentro de la gestión
    async with bd._fabrica() as sesion:
        fila = (await sesion.execute(text(
            """
            SELECT a.id_asignacion, i.ci_estudiante_inscripcion
              FROM asignacion_profesor_clase a
              JOIN inscripcion i ON i.id_curso_inscripcion = a.id_curso_asignacion
                                AND i.id_gestion_inscripcion = a.id_gestion_asignacion
                                AND i.estado_inscripcion='activa'
             WHERE a.id_gestion_asignacion = :g
             LIMIT 1
            """
        ), {"g": g["id_gestion"]})).one()
        await sesion.execute(text(
            """
            INSERT INTO asistencia (id_asignacion_asistencia, ci_estudiante_asistencia, fecha_asistencia, estado_asistencia)
            VALUES (:a, :ci, :f, 'presente')
            ON CONFLICT DO NOTHING
            """
        ), {"a": fila[0], "ci": fila[1], "f": date.fromisoformat(fecha)})
        await sesion.commit()

    r = await cliente.post("/academico/calendario/eventos", headers=admin,
                           json={**_evento(fecha, fecha, "feriado", "Feriado con asistencia"), "id_gestion": g["id_gestion"]})
    assert r.status_code == 409
    assert "asistencia" in r.json()["detalle"].lower()


async def test_cu31_bloquea_asistencia_en_feriado(cliente, admin, profesor):
    g = await _gestion_2026(cliente, admin)
    fecha = "2026-10-19"  # lunes 3er trimestre
    r = await cliente.post("/academico/calendario/eventos", headers=admin,
                           json={**_evento(fecha, fecha, "feriado", "Feriado bloqueo"), "id_gestion": g["id_gestion"]})
    assert r.status_code == 201, r.text

    # intentar guardar asistencia ese día (flujo CU21)
    clases = (await cliente.get("/evaluacion/asistencia/clases", headers=profesor)).json()
    clase = next(c for c in clases["clases"] if c["materia"] == "Matematica" and c["curso"].startswith("1ro A"))
    lista = (await cliente.get(f"/evaluacion/asistencia/{clase['id_asignacion']}", params={"fecha": fecha}, headers=profesor)).json()
    registros = [{"ci_estudiante": e["ci"], "estado": "presente"} for e in lista["estudiantes"]]
    r = await cliente.put(f"/evaluacion/asistencia/{clase['id_asignacion']}", headers=profesor,
                          json={"fecha": fecha, "registros": registros})
    assert r.status_code == 400
    assert r.json()["detalle"] == "Ese día no hay clases: feriado"


async def test_cu31_no_modificar_sin_gestion_abierta(cliente, admin):
    g = await _gestion_2026(cliente, admin)
    # crear evento válido
    r = await cliente.post("/academico/calendario/eventos", headers=admin,
                           json={**_evento("2026-11-02", "2026-11-02", "acto", "Acto cierre"), "id_gestion": g["id_gestion"]})
    assert r.status_code == 201, r.text
    id_evento = r.json()["id_evento"]

    # cerrar gestión
    r = await cliente.post(f"/academico/gestiones/{g['id_gestion']}/cerrar", headers=admin)
    assert r.status_code == 200, r.text

    # no se puede modificar/eliminar con gestión cerrada
    r = await cliente.put(f"/academico/calendario/eventos/{id_evento}", headers=admin, json={"titulo": "Cambio"})
    assert r.status_code == 400
    r = await cliente.delete(f"/academico/calendario/eventos/{id_evento}", headers=admin)
    assert r.status_code == 400
