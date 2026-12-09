"""Pruebas del CU32: foto de perfil.

Verifica la subida/reemplazo, la validación de formatos y tamaño, el bloqueo al
estudiante el día del examen y el día anterior, y la visibilidad por rol.
"""
import os
from io import BytesIO
from pathlib import Path

from PIL import Image
from sqlalchemy import text

from app.nucleo import bd
from tests.conftest import iniciar

MENSAJE_EXAMEN = "No puedes cambiar tu foto un día antes ni el día del examen"


def _imagen(formato: str = "JPEG", color=(40, 90, 160), tamano=(32, 32)) -> bytes:
    salida = BytesIO()
    Image.new("RGB", tamano, color).save(salida, format=formato)
    return salida.getvalue()


def _archivo(contenido: bytes, nombre: str = "foto.jpg", tipo: str = "image/jpeg") -> dict:
    return {"archivo": (nombre, contenido, tipo)}


async def _sql(consulta: str, **params):
    async with bd._fabrica() as sesion:
        resultado = await sesion.execute(text(consulta), params)
        await sesion.commit()
        return resultado


async def _escalar(consulta: str, **params):
    async with bd._fabrica() as sesion:
        return await sesion.scalar(text(consulta), params)


async def _ci(cliente, headers) -> str:
    r = await cliente.get("/seguridad/perfil", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["ci"]


async def _sin_examenes() -> None:
    await _sql("DELETE FROM evento_calendario WHERE tipo_evento = 'examenes'")


async def _gestion_abierta() -> int:
    gestion = await _escalar(
        "SELECT id_gestion FROM gestion WHERE estado_gestion = 'abierta' ORDER BY anio DESC LIMIT 1"
    )
    assert gestion is not None, "La base de prueba necesita una gestión abierta (08_datos_prueba.sql)"
    return gestion


async def _examen_hoy(gestion: int) -> None:
    await _sql(
        """INSERT INTO evento_calendario (titulo, tipo_evento, fecha_inicio_evento, fecha_fin_evento,
                                          descripcion_evento, id_gestion_evento, id_usuario_creador)
           VALUES ('Examen de prueba CU32', 'examenes', CURRENT_DATE, CURRENT_DATE, NULL, :g,
                   (SELECT id_usuario FROM usuario WHERE nombre_usuario = 'direccion'))""",
        g=gestion,
    )


async def test_cu32_sube_reemplaza_y_elimina_la_anterior(cliente):
    await _sin_examenes()
    headers = await iniciar(cliente, "mquispe")
    ci = await _ci(cliente, headers)

    estado = await cliente.get("/perfil/foto/estado", headers=headers)
    assert estado.status_code == 200, estado.text
    assert estado.json()["puede_cambiar"] is True

    r = await cliente.post("/perfil/foto", headers=headers, files=_archivo(_imagen()))
    assert r.status_code == 200, r.text
    url = r.json()["foto_perfil_url"]
    assert url.startswith("/static/uploads/perfiles/")

    carpeta = Path(os.environ["DIRECTORIO_FOTOS_PERFIL"])
    primer_archivo = carpeta / Path(url).name
    assert primer_archivo.is_file()

    perfil = await cliente.get("/seguridad/perfil", headers=headers)
    assert perfil.json()["foto_perfil_url"] == url

    foto = await cliente.get(f"/perfil/foto/{ci}", headers=headers)
    assert foto.status_code == 200, foto.text
    assert foto.headers["content-type"].startswith("image/jpeg")
    assert foto.content[:2] == b"\xff\xd8"

    r = await cliente.post(
        "/perfil/foto", headers=headers, files=_archivo(_imagen("PNG"), "foto.png", "image/png")
    )
    assert r.status_code == 200, r.text
    url_nueva = r.json()["foto_perfil_url"]
    assert url_nueva != url
    assert not primer_archivo.exists(), "La foto anterior debe borrarse al reemplazarla"
    assert (carpeta / Path(url_nueva).name).is_file()


async def test_cu32_valida_formato_y_tamano(cliente):
    await _sin_examenes()
    headers = await iniciar(cliente, "mquispe")

    r = await cliente.post(
        "/perfil/foto", headers=headers,
        files=_archivo(b"%PDF-1.4 esto no es una imagen", "foto.pdf", "application/pdf"),
    )
    assert r.status_code == 400
    assert "imagen" in r.json()["detalle"].lower()

    grande = b"\x00" * (2 * 1024 * 1024 + 1)
    r = await cliente.post("/perfil/foto", headers=headers, files=_archivo(grande))
    assert r.status_code == 400
    assert "2 MB" in r.json()["detalle"]

    r = await cliente.post(
        "/perfil/foto", headers=headers, files=_archivo(_imagen("BMP"), "foto.bmp", "image/bmp")
    )
    assert r.status_code == 400
    assert "JPG" in r.json()["detalle"]


async def test_cu32_bloquea_estudiante_por_examen(cliente, admin):
    headers = await iniciar(cliente, "mquispe")
    ci = await _ci(cliente, headers)
    gestion = await _gestion_abierta()
    await _sin_examenes()
    await _examen_hoy(gestion)

    estado = await cliente.get("/perfil/foto/estado", headers=headers)
    assert estado.status_code == 200, estado.text
    assert estado.json()["puede_cambiar"] is False
    assert estado.json()["motivo"] == MENSAJE_EXAMEN

    r = await cliente.post("/perfil/foto", headers=headers, files=_archivo(_imagen()))
    assert r.status_code == 400
    assert r.json()["detalle"] == MENSAJE_EXAMEN

    # El administrador no tiene la restricción y puede corregir la foto.
    r = await cliente.put(f"/perfil/foto/{ci}", headers=admin, files=_archivo(_imagen()))
    assert r.status_code == 200, r.text


async def test_cu32_visibilidad_por_rol(cliente, admin):
    await _sin_examenes()
    estudiante = await iniciar(cliente, "mquispe")
    ci = await _ci(cliente, estudiante)

    # Todavía no tiene foto.
    r = await cliente.get(f"/perfil/foto/{ci}", headers=estudiante)
    assert r.status_code == 404

    r = await cliente.put(f"/perfil/foto/{ci}", headers=admin, files=_archivo(_imagen()))
    assert r.status_code == 200, r.text

    # La propia, el tutor vinculado y el profesor que le dicta clases.
    assert (await cliente.get(f"/perfil/foto/{ci}", headers=estudiante)).status_code == 200
    tutor = await iniciar(cliente, "marioq")
    assert (await cliente.get(f"/perfil/foto/{ci}", headers=tutor)).status_code == 200
    profesor = await iniciar(cliente, "rflores")
    assert (await cliente.get(f"/perfil/foto/{ci}", headers=profesor)).status_code == 200

    # Un estudiante no ve ni cambia la foto de otro estudiante.
    otro_ci = await _escalar(
        "SELECT ci FROM persona WHERE ci LIKE '45%' AND ci <> :ci ORDER BY ci LIMIT 1", ci=ci
    )
    assert (await cliente.get(f"/perfil/foto/{otro_ci}", headers=estudiante)).status_code == 403
    r = await cliente.put(f"/perfil/foto/{otro_ci}", headers=estudiante, files=_archivo(_imagen()))
    assert r.status_code == 403
