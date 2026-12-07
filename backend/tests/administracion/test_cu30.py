"""Pruebas de integración del CU30 con la transacción aislada de conftest."""
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.nucleo import bd
from tests.conftest import URL_PRUEBAS, USUARIOS, iniciar

URL = "/administracion/auditoria-integridad"
GESTION_CERRADA = 1900000030
GESTION_ABIERTA = 1900000031

pytestmark = pytest.mark.skipif(
    not URL_PRUEBAS
    or make_url(URL_PRUEBAS).database != "escuela_prueba"
    or make_url(URL_PRUEBAS).host not in {"localhost", "127.0.0.1", "::1"}
    or bool(make_url(URL_PRUEBAS).query),
    reason="CU30 solo se prueba en una base local escuela_prueba.",
)


@pytest.fixture
async def datos_cu30(cliente):
    async with bd._fabrica() as sesion:
        await sesion.execute(text("""
            INSERT INTO gestion (id_gestion, anio, fecha_inicio_g, fecha_final_g, estado_gestion)
            VALUES (:cerrada, 2090, '2090-02-01', '2090-11-30', 'cerrada'),
                   (:abierta, 2091, '2091-02-01', '2091-11-30', 'abierta')
        """), {"cerrada": GESTION_CERRADA, "abierta": GESTION_ABIERTA})
        await sesion.execute(text("""
            INSERT INTO persona (ci, nombre_persona, apellidos)
            VALUES ('930001', 'Docente', 'CU30'), ('930002', 'Estudiante activo', 'CU30'),
                   ('930003', 'Estudiante retirado', 'CU30'), ('930004', 'Estudiante sin inscripción', 'CU30')
        """))
        await sesion.execute(text("INSERT INTO profesor (ci_profesor) VALUES ('930001')"))
        await sesion.execute(text("INSERT INTO estudiante (ci_estudiante) VALUES ('930002'), ('930003'), ('930004')"))
        await sesion.execute(text("""
            INSERT INTO inscripcion (id_inscripcion, estado_inscripcion, fecha_retiro, resultado_final,
                                    ci_estudiante_inscripcion, id_gestion_inscripcion, id_curso_inscripcion)
            VALUES (1900000030, 'finalizada', NULL, 'promovido', '930002', :cerrada, (SELECT min(id_curso) FROM curso)),
                   (1900000031, 'retirada', CURRENT_DATE, NULL, '930003', :cerrada, (SELECT min(id_curso) FROM curso)),
                   (1900000032, 'finalizada', NULL, 'promovido', '930004', :abierta, (SELECT min(id_curso) FROM curso))
        """), {"cerrada": GESTION_CERRADA, "abierta": GESTION_ABIERTA})
        await sesion.execute(text("""
            INSERT INTO pago_mensualidad (id_pago, mes, monto, fecha_vencimiento, ci_estudiante_pago, id_gestion_pago)
            VALUES (1900000030, 3, 100, '2090-03-31', '930003', :cerrada),
                   (1900000031, 3, 100, '2090-03-31', '930002', :cerrada)
        """), {"cerrada": GESTION_CERRADA})
        await sesion.commit()


async def _auditar(cliente, admin, id_gestion=None):
    params = {"id_gestion": id_gestion} if id_gestion is not None else None
    respuesta = await cliente.get(URL, headers=admin, params=params)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    reglas = {regla["codigo"]: regla for regla in datos["reglas"]}
    assert list(reglas) == ["R1", "R2", "R3", "R4", "R5"]
    for regla in reglas.values():
        assert regla["cantidad"] == len(regla["registros"])
        assert regla["nombre"] and regla["descripcion"]
    assert datos["total_verificaciones"] == sum(r["estado"] == "ejecutada" for r in reglas.values())
    assert datos["total_inconsistencias"] == sum(reglas[c]["cantidad"] for c in ("R1", "R2"))
    assert datos["total_advertencias"] == sum(reglas[c]["cantidad"] for c in ("R3", "R4", "R5"))
    return datos, reglas


async def _huellas():
    tablas = ("usuario", "persona", "gestion", "inscripcion", "profesor",
              "asignacion_profesor_clase", "tutor_estudiante", "pago_mensualidad", "bitacora")
    async with bd._fabrica() as sesion:
        return [
            await sesion.scalar(text(f"""
                SELECT md5(coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t))::text, '[]'))
                  FROM {tabla} t
            """))
            for tabla in tablas
        ]


@pytest.mark.parametrize("rol", ["profesor", "estudiante", "tutor"])
async def test_cu30_rechaza_roles_no_autorizados(cliente, rol):
    cabecera = await iniciar(cliente, USUARIOS[rol])
    assert (await cliente.get(URL, headers=cabecera)).status_code == 403


async def test_cu30_requiere_sesion(cliente):
    assert (await cliente.get(URL)).status_code == 401


async def test_cu30_datos_consistentes_y_acceso_administrativo(cliente, admin, datos_cu30):
    datos, reglas = await _auditar(cliente, admin, GESTION_CERRADA)
    assert datos["id_gestion"] == GESTION_CERRADA
    assert datos["total_verificaciones"] == 4
    assert datos["total_inconsistencias"] == datos["total_advertencias"] == 0
    assert reglas["R3"]["estado"] == "no_aplica"
    secretaria = await iniciar(cliente, "secretaria")
    assert (await cliente.get(URL, headers=secretaria)).status_code == 200


async def test_cu30_detecta_las_cinco_reglas_sin_escrituras(cliente, admin, datos_cu30):
    async with bd._fabrica() as sesion:
        await sesion.execute(text("""
            UPDATE persona SET estado_persona = 'inactivo'
             WHERE ci = (SELECT ci_persona FROM usuario WHERE nombre_usuario = :usuario)
        """), {"usuario": USUARIOS["estudiante"]})
        await sesion.execute(text("""
            UPDATE inscripcion SET estado_inscripcion = 'activa', resultado_final = NULL
             WHERE id_inscripcion = 1900000030
        """))
        await sesion.execute(text("""
            INSERT INTO pago_mensualidad (id_pago, mes, monto, fecha_vencimiento, ci_estudiante_pago, id_gestion_pago)
            VALUES (1900000032, 3, 100, '2090-03-31', '930004', :cerrada)
        """), {"cerrada": GESTION_CERRADA})
        await sesion.execute(text("""
            INSERT INTO tutor_estudiante (ci_tutor_tutorestudiante, ci_estudiante_tutorestudiante, parentesco)
            VALUES ((SELECT min(ci_tutor) FROM tutor), '930002', 'Padre')
        """))
        await sesion.commit()

    antes = await _huellas()
    datos, reglas = await _auditar(cliente, admin)
    assert datos["id_gestion"] is None and datos["total_verificaciones"] == 5
    assert len(reglas["R1"]["registros"]) == 1
    assert reglas["R1"]["registros"][0]["detalle"] == USUARIOS["estudiante"]
    assert any(r["ci"] == "930001" and r["anio"] == 2091 for r in reglas["R3"]["registros"])

    _, cerradas = await _auditar(cliente, admin, GESTION_CERRADA)
    for codigo, registro in (("R2", "1900000030"), ("R4", "1900000030"), ("R5", "1900000032")):
        assert [r["registro"] for r in cerradas[codigo]["registros"]] == [registro]
        assert any(r["registro"] == registro for r in reglas[codigo]["registros"])
    for codigo in ("R1", "R2"):
        assert reglas[codigo]["clasificacion"] == "INCONSISTENCIA"
    for codigo in ("R3", "R4", "R5"):
        assert reglas[codigo]["clasificacion"] == "ADVERTENCIA"
    assert cerradas["R1"]["registros"] == reglas["R1"]["registros"]
    assert cerradas["R3"]["estado"] == "no_aplica"

    _, abiertas = await _auditar(cliente, admin, GESTION_ABIERTA)
    assert abiertas["R3"]["estado"] == "ejecutada"
    assert {r["anio"] for r in abiertas["R3"]["registros"]} == {2091}
    assert all(abiertas[c]["cantidad"] == 0 for c in ("R2", "R4", "R5"))
    assert await _huellas() == antes


@pytest.mark.parametrize(("id_gestion", "estado"), [(0, 422), ("a", 422), (2147483648, 422), (2147483647, 404)])
async def test_cu30_valida_el_filtro(cliente, admin, id_gestion, estado):
    respuesta = await cliente.get(URL, headers=admin, params={"id_gestion": id_gestion})
    assert respuesta.status_code == estado
