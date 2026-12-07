"""Pruebas del CU29 con PostgreSQL local y transportes de correo sustituidos."""
from decimal import Decimal
from hashlib import sha256

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.nucleo import bd, correo
from app.nucleo.config import obtener_config
from app.nucleo.errores import ErrorNegocio
from tests.conftest import URL_PRUEBAS, USUARIOS, iniciar

URL = "/administracion/recordatorios-pago"
GESTION = 1900290000
OTRA_GESTION = 1900290001
ESTUDIANTE = "929001"
TUTOR = "929101"
SEGUNDO = "929002"
OTRO_TUTOR = "929102"
SIN_CORREO = "929003"
TUTOR_SIN_CORREO = "929103"
SIN_RESPONSABLE = "929004"
TUTOR_PRINCIPAL = "929104"
TUTORA_ADICIONAL = "929105"
SIN_CORREO_VALIDO = "929005"
TUTOR_INVALIDO = "929106"
CUOTAS = [1900290010, 1900290011]

pytestmark = pytest.mark.skipif(
    not URL_PRUEBAS
    or make_url(URL_PRUEBAS).drivername != "postgresql+asyncpg"
    or make_url(URL_PRUEBAS).database != "escuela_prueba"
    or make_url(URL_PRUEBAS).host not in {"localhost", "127.0.0.1", "::1"}
    or bool(make_url(URL_PRUEBAS).query),
    reason="CU29 solo se prueba en una base local escuela_prueba.",
)


@pytest.fixture(autouse=True)
def transporte_simulado(monkeypatch):
    llamadas = []
    configuracion = obtener_config()
    monkeypatch.setattr(configuracion, "CU29_ENVIO_REAL", False)

    def no_enviar(*args):
        pytest.fail("Un transporte de correo se llamó fuera de la prueba que lo simula.")

    def aceptar(destinatario, nombre, asunto, html, cuerpo):
        llamadas.append((destinatario, cuerpo))

    monkeypatch.setattr(correo, "_enviar_brevo_sincrono", no_enviar)
    monkeypatch.setattr(correo, "_enviar_smtp_sincrono", no_enviar)

    def habilitar(*, falla=False):
        def rechazar(*args):
            raise ErrorNegocio("Error simulado del transporte.")

        monkeypatch.setattr(configuracion, "CU29_ENVIO_REAL", True)
        monkeypatch.setattr(configuracion, "BREVO_API_KEY", "solo-transporte-doble")
        monkeypatch.setattr(correo, "_enviar_brevo_sincrono", rechazar if falla else aceptar)
        return llamadas

    return habilitar, llamadas


@pytest.fixture
async def deudas_cu29(cliente):
    async with bd._fabrica() as sesion:
        await sesion.execute(text("SET LOCAL TIME ZONE 'America/La_Paz'"))
        await sesion.execute(text("""
            INSERT INTO gestion (id_gestion, anio, fecha_inicio_g, fecha_final_g, estado_gestion)
            VALUES (:gestion, 2092, '2092-02-01', '2092-11-30', 'cerrada'),
                   (:otra, 2093, '2093-02-01', '2093-11-30', 'cerrada')
        """), {"gestion": GESTION, "otra": OTRA_GESTION})
        await sesion.execute(text("""
            INSERT INTO persona (ci, nombre_persona, apellidos, email)
            VALUES ('929001', 'Estudiante Uno', 'CU29', NULL), ('929002', 'Estudiante Dos', 'CU29', NULL),
                   ('929003', 'Estudiante Tres', 'CU29', NULL), ('929004', 'Estudiante Cuatro', 'CU29', NULL),
                   ('929005', 'Estudiante Cinco', 'CU29', NULL),
                   ('929101', 'Tutor Uno', 'CU29', 'primero@example.test'),
                   ('929102', 'Tutor Dos', 'CU29', 'segundo@example.test'),
                   ('929103', 'Sin Correo', 'CU29', NULL),
                   ('929104', 'Tutor Principal', 'CU29', 'no-responsable@example.test'),
                   ('929105', 'Responsable Adicional', 'CU29', 'adicional@example.test'),
                   ('929106', 'Correo Inválido', 'CU29', 'él@example.test')
        """))
        await sesion.execute(text("""
            INSERT INTO estudiante (ci_estudiante) VALUES ('929001'), ('929002'), ('929003'), ('929004'), ('929005')
        """))
        await sesion.execute(text("""
            INSERT INTO tutor (ci_tutor) VALUES ('929101'), ('929102'), ('929103'), ('929104'), ('929105'), ('929106')
        """))
        await sesion.execute(text("""
            INSERT INTO tutor_estudiante (ci_tutor_tutorestudiante, ci_estudiante_tutorestudiante,
                                         parentesco, es_principal, es_responsable_pago)
            VALUES ('929101', '929001', 'Padre', false, true), ('929105', '929001', 'Madre', false, true),
                   ('929104', '929001', 'Padre', true, false), ('929102', '929002', 'Padre', true, true),
                   ('929103', '929003', 'Madre', true, true), ('929104', '929004', 'Padre', true, false),
                   ('929106', '929005', 'Madre', true, true)
        """))
        await sesion.execute(text("""
            INSERT INTO pago_mensualidad (id_pago, mes, monto, descuento_aplicado, fecha_vencimiento,
                                          ci_estudiante_pago, id_gestion_pago, estado_pago)
            VALUES (1900290010, 3, 100, 20, CURRENT_DATE - 10, '929001', :gestion, 'pendiente'),
                   (1900290011, 4, 80.50, 0, CURRENT_DATE - 5, '929001', :gestion, 'pendiente'),
                   (1900290012, 5, 200, 0, CURRENT_DATE, '929001', :gestion, 'pendiente'),
                   (1900290013, 6, 200, 0, CURRENT_DATE + 10, '929001', :gestion, 'pendiente'),
                   (1900290014, 7, 200, 0, CURRENT_DATE - 4, '929001', :gestion, 'anulado'),
                   (1900290015, 3, 90, 0, CURRENT_DATE - 10, '929002', :gestion, 'pendiente'),
                   (1900290016, 3, 90, 0, CURRENT_DATE - 10, '929003', :gestion, 'pendiente'),
                   (1900290017, 3, 90, 0, CURRENT_DATE - 10, '929004', :gestion, 'pendiente'),
                   (1900290018, 3, 90, 0, CURRENT_DATE - 10, '929005', :gestion, 'pendiente'),
                   (1900290019, 3, 300, 0, CURRENT_DATE - 10, '929001', :otra, 'pendiente')
        """), {"gestion": GESTION, "otra": OTRA_GESTION})
        await sesion.execute(text("""
            INSERT INTO pago_mensualidad (
                id_pago, mes, monto, fecha_vencimiento, ci_estudiante_pago, id_gestion_pago, estado_pago,
                fecha_pago, numero_recibo, ci_administrativo_pago, metodo_pago
            )
            VALUES (1900290020, 8, 400, CURRENT_DATE - 10, '929001', :gestion, 'pagado',
                    CURRENT_DATE, 1900290000, (SELECT min(ci_administrativo) FROM administrativo), 'efectivo')
        """), {"gestion": GESTION})
        await sesion.commit()


def _destino(estudiante=ESTUDIANTE, tutor=TUTOR):
    return {"ci_estudiante": estudiante, "ci_tutor": tutor}


async def _vista(cliente, admin, *destinatarios):
    respuesta = await cliente.post(f"{URL}/vista-previa", headers=admin,
                                   json={"id_gestion": GESTION, "destinatarios": destinatarios})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


async def _confirmar(cliente, admin, vista):
    respuesta = await cliente.post(f"{URL}/enviar", headers=admin, json={"token": vista["token"]})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


async def _eventos():
    async with bd._fabrica() as sesion:
        return (await sesion.execute(text("""
            SELECT accion, registro_id, datos_nuevos, id_usuario_bitacora
              FROM bitacora
             WHERE modulo = 'CU29' AND registro_id = ANY(CAST(:ids AS text[]))
             ORDER BY id_bitacora
        """), {"ids": [str(id_pago) for id_pago in range(1900290010, 1900290021)]})).all()


async def _huella_pagos():
    async with bd._fabrica() as sesion:
        return await sesion.scalar(text("""
            SELECT md5(jsonb_agg(to_jsonb(p) ORDER BY id_pago)::text) FROM pago_mensualidad p
        """))


@pytest.mark.parametrize("rol", ["profesor", "estudiante", "tutor"])
async def test_cu29_solo_administrador(cliente, rol):
    cabecera = await iniciar(cliente, USUARIOS[rol])
    assert (await cliente.get(URL, headers=cabecera, params={"id_gestion": GESTION})).status_code == 403
    assert (await cliente.post(f"{URL}/vista-previa", headers=cabecera,
                               json={"id_gestion": GESTION, "destinatarios": [_destino()]})).status_code == 403
    assert (await cliente.post(f"{URL}/enviar", headers=cabecera, json={"token": "invalido"})).status_code == 403


async def test_cu29_consulta_mora_de_cu25_y_responsables(cliente, admin, deudas_cu29):
    respuesta = await cliente.get(URL, headers=admin, params={"id_gestion": GESTION})
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["modo"] == "SIMULADO"
    deudas = {(d["ci_estudiante"], d["ci_tutor"]): d for d in datos["deudas"]}
    assert len(deudas) == 6
    deuda = deudas[ESTUDIANTE, TUTOR]
    assert [c["id_pago"] for c in deuda["cuotas"]] == CUOTAS
    assert Decimal(deuda["deuda"]) == Decimal("180.50")
    assert deuda["correo"] == "primero@example.test"
    assert (ESTUDIANTE, TUTORA_ADICIONAL) in deudas and (ESTUDIANTE, TUTOR_PRINCIPAL) not in deudas
    assert deudas[SIN_CORREO, TUTOR_SIN_CORREO]["motivo"] == "El tutor responsable no tiene un correo válido."
    assert deudas[SIN_CORREO_VALIDO, TUTOR_INVALIDO]["correo"] is None
    assert deudas[SIN_RESPONSABLE, None]["motivo"] == "El estudiante no tiene tutor responsable de pago."
    secretaria = await iniciar(cliente, "secretaria")
    otra = await cliente.get(URL, headers=secretaria, params={"id_gestion": OTRA_GESTION})
    assert otra.status_code == 200
    assert {c["id_pago"] for d in otra.json()["deudas"] for c in d["cuotas"]} == {1900290019}


async def test_cu29_envio_individual_simulado_sin_entrega(cliente, admin, deudas_cu29, transporte_simulado):
    _, llamadas = transporte_simulado
    antes = await _huella_pagos()
    vista = await _vista(cliente, admin, _destino())
    assert await _eventos() == []
    assert vista["modo"] == "SIMULADO"
    mensaje = vista["destinatarios"][0]["mensaje"]
    assert mensaje["correo"] == "primero@example.test"
    assert "Marzo, Abril" in mensaje["cuerpo"] and "Bs 180.50" in mensaje["cuerpo"]

    resultado = await _confirmar(cliente, admin, vista)
    assert resultado["simulados"] == 1 and resultado["enviados"] == 0
    assert resultado["resultados"][0]["estado"] == "SIMULADO"
    assert resultado["resultados"][0]["mensaje"] == mensaje
    assert llamadas == []
    eventos = await _eventos()
    assert {e.accion for e in eventos} == {"CU29 SIMULADO"}
    assert {int(e.registro_id) for e in eventos} == set(CUOTAS)
    assert {set(e.datos_nuevos) == {"tutor", "intento", "dia"} for e in eventos} == {True}
    assert all(e.id_usuario_bitacora and "@" not in str(e.datos_nuevos) for e in eventos)
    assert await _huella_pagos() == antes


async def test_cu29_envio_multiple_y_omisiones(cliente, admin, deudas_cu29, transporte_simulado):
    habilitar, _ = transporte_simulado
    llamadas = habilitar()
    antes = await _huella_pagos()
    vista = await _vista(cliente, admin, _destino(), _destino(SEGUNDO, OTRO_TUTOR),
                         _destino(SIN_CORREO, TUTOR_SIN_CORREO), _destino(SIN_RESPONSABLE, None),
                         _destino(ESTUDIANTE, TUTOR_PRINCIPAL), _destino(SIN_CORREO_VALIDO, TUTOR_INVALIDO))
    resumen = await _confirmar(cliente, admin, vista)
    assert (resumen["enviados"], resumen["simulados"], resumen["omitidos"], resumen["fallidos"]) == (2, 0, 4, 0)
    assert [para for para, _ in llamadas] == ["primero@example.test", "segundo@example.test"]
    assert [r["estado"] for r in resumen["resultados"]] == ["ENVIADO", "ENVIADO"] + ["OMITIDO"] * 4
    eventos = await _eventos()
    assert len(eventos) == 6 and all(e.id_usuario_bitacora for e in eventos)
    assert {e.accion for e in eventos} == {"CU29 RESERVADO", "CU29 ENVIADO"}
    assert await _huella_pagos() == antes


async def test_cu29_deduplica_por_cuota_tutor_y_dia(cliente, admin, deudas_cu29, transporte_simulado):
    habilitar, _ = transporte_simulado
    llamadas = habilitar()
    vista = await _vista(cliente, admin, _destino(), _destino(ESTUDIANTE, TUTORA_ADICIONAL))
    primero = await _confirmar(cliente, admin, vista)
    repetido = await _confirmar(cliente, admin, vista)
    assert primero["enviados"] == repetido["omitidos"] == len(llamadas) == 2
    assert {para for para, _ in llamadas} == {"primero@example.test", "adicional@example.test"}
    assert sum(e.accion == "CU29 ENVIADO" for e in await _eventos()) == 4


async def test_cu29_un_envio_confirmado_ayer_no_bloquea_hoy(cliente, admin, deudas_cu29, transporte_simulado):
    habilitar, _ = transporte_simulado
    llamadas = habilitar()
    async with bd._fabrica() as sesion:
        await sesion.execute(text("""
            INSERT INTO bitacora (accion, modulo, tabla_afectada, registro_id, datos_nuevos, fecha_hora)
            VALUES ('CU29 ENVIADO', 'CU29', 'pago_mensualidad', '1900290010',
                    jsonb_build_object('tutor', CAST(:tutor AS text), 'intento', 'anterior', 'dia', CURRENT_DATE - 1),
                    now() - interval '1 day')
        """), {"tutor": sha256(TUTOR.encode()).hexdigest()})
        await sesion.commit()
    resultado = await _confirmar(cliente, admin, await _vista(cliente, admin, _destino()))
    assert resultado["enviados"] == len(llamadas) == 1
    assert "Marzo, Abril" in llamadas[0][1]


async def test_cu29_simular_no_reserva_un_envio_real(cliente, admin, deudas_cu29, transporte_simulado):
    habilitar, _ = transporte_simulado
    vista = await _vista(cliente, admin, _destino())
    assert (await _confirmar(cliente, admin, vista))["simulados"] == 1
    llamadas = habilitar()
    assert (await cliente.post(f"{URL}/enviar", headers=admin, json={"token": vista["token"]})).status_code == 409
    vista_real = await _vista(cliente, admin, _destino())
    assert (await _confirmar(cliente, admin, vista_real))["enviados"] == len(llamadas) == 1


async def test_cu29_fallo_del_proveedor_no_se_registra_como_entregado(cliente, admin, deudas_cu29, transporte_simulado):
    habilitar, _ = transporte_simulado
    habilitar(falla=True)
    vista = await _vista(cliente, admin, _destino(), _destino(SEGUNDO, OTRO_TUTOR))
    resultado = await _confirmar(cliente, admin, vista)
    assert resultado["fallidos"] == 2 and resultado["enviados"] == 0
    assert resultado["resultados"][0]["motivo"] == "El proveedor no confirmó la aceptación del correo."
    assert {e.accion for e in await _eventos()} == {"CU29 RESERVADO", "CU29 FALLIDO"}
    habilitar()
    assert (await _confirmar(cliente, admin, vista))["omitidos"] == 2


async def test_cu29_excluye_pago_y_anulacion_posteriores_a_vista_previa(cliente, admin, deudas_cu29):
    vista = await _vista(cliente, admin, _destino(), _destino(SEGUNDO, OTRO_TUTOR))
    async with bd._fabrica() as sesion:
        await sesion.execute(text("""
            UPDATE pago_mensualidad
               SET estado_pago = 'pagado', fecha_pago = CURRENT_DATE, numero_recibo = 1900290001,
                   ci_administrativo_pago = (SELECT min(ci_administrativo) FROM administrativo),
                   metodo_pago = 'efectivo'
             WHERE id_pago = 1900290010
        """))
        await sesion.execute(text("UPDATE pago_mensualidad SET estado_pago = 'anulado' WHERE id_pago = 1900290015"))
        await sesion.commit()
    antes = await _huella_pagos()
    resultado = await _confirmar(cliente, admin, vista)
    assert resultado["simulados"] == resultado["omitidos"] == 1
    mensaje = resultado["resultados"][0]["mensaje"]["cuerpo"]
    assert "Abril" in mensaje and "Marzo" not in mensaje and "Bs 80.50" in mensaje
    assert "Cuotas excluidas" in resultado["resultados"][0]["motivo"]
    assert await _huella_pagos() == antes


async def test_cu29_revalida_responsable_y_correo(cliente, admin, deudas_cu29, transporte_simulado):
    habilitar, _ = transporte_simulado
    llamadas = habilitar()
    vista = await _vista(cliente, admin, _destino(), _destino(SEGUNDO, OTRO_TUTOR))
    async with bd._fabrica() as sesion:
        await sesion.execute(text("""
            UPDATE tutor_estudiante SET es_responsable_pago = false
             WHERE ci_tutor_tutorestudiante = '929101' AND ci_estudiante_tutorestudiante = '929001'
        """))
        await sesion.execute(text("UPDATE persona SET email = 'cambio@example.test' WHERE ci = '929102'"))
        await sesion.commit()
    resultado = await _confirmar(cliente, admin, vista)
    assert resultado["omitidos"] == 2 and not llamadas
    assert "responsable" in resultado["resultados"][0]["motivo"]
    assert "Cambió el correo" in resultado["resultados"][1]["motivo"]


async def test_cu29_requiere_confirmacion_valida_y_rechaza_correos_arbitrarios(cliente, admin, deudas_cu29):
    assert (await cliente.get(URL, params={"id_gestion": GESTION})).status_code == 401
    assert (await cliente.get(URL, headers=admin, params={"id_gestion": 0})).status_code == 422
    assert (await cliente.get(URL, headers=admin, params={"id_gestion": 2147483647})).status_code == 404
    assert (await cliente.post(f"{URL}/enviar", headers=admin, json={"token": "inventado"})).status_code == 409
    datos = {"id_gestion": GESTION, "destinatarios": [{**_destino(), "correo": "arbitrario@example.test"}]}
    assert (await cliente.post(f"{URL}/vista-previa", headers=admin, json=datos)).status_code == 422
    vista = await _vista(cliente, admin, _destino())
    secretaria = await iniciar(cliente, "secretaria")
    assert (await cliente.post(f"{URL}/enviar", headers=secretaria, json={"token": vista["token"]})).status_code == 409
    assert await _eventos() == []
