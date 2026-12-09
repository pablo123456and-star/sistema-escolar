"""
CU32 - Actualizar foto de perfil
Paquete: personas

Actores ........: Todos los usuarios (foto propia); Administrativo (foto de cualquier persona)
Rol del sistema : administrador, profesor, estudiante, tutor
Tablas .........: persona (foto_perfil_url); estudiante, inscripcion, evento_calendario (solo lectura)
Usa de la BD ...: Trigger de auditoría de persona

Reglas de negocio que implementa este caso de uso (backend):
    - Cada usuario cambia su propia foto; solo el administrador puede cambiarla a otra persona.
    - La foto es opcional. Se guarda como archivo en backend/static/uploads/perfiles y en la
      base solo queda la ruta relativa (persona.foto_perfil_url). Al reemplazarla se borra la
      anterior. El archivo no se sirve como estático público: se entrega con permisos en
      GET /api/v1/perfil/foto/{ci} (ver router_perfil.py).
    - Formatos aceptados: JPG, PNG o WEBP. Tamaño máximo: 2 MB. El archivo se valida y se
      vuelve a codificar con Pillow (no se guarda el original tal cual).
    - Un estudiante no puede cambiar su foto el día del examen ni el día anterior. Los exámenes
      son días marcados en el calendario escolar (evento_calendario, tipo 'examenes') de la
      gestión abierta; la regla aplica a los estudiantes con inscripción activa en esa gestión.
    - El administrador no tiene esa restricción (puede corregir la foto de cualquiera).
    - Visibilidad de la foto: la propia, el administrador (cualquiera), el profesor (estudiantes
      de sus cursos en la gestión abierta) y el tutor (sus estudiantes). Un estudiante solo ve
      la propia; los demás se muestran con iniciales en la interfaz.

Precondición:
    Sesión iniciada. La persona (destino) existe.

Postcondición:
    La foto queda guardada (y auditada) y se muestra en la interfaz; o se explica por qué no
    se puede cambiar.

Flujo: router_perfil.py -> este caso de uso -> repository.py -> BD / disco.
Estado: IMPLEMENTADO.
"""
import asyncio
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession

from app.nucleo.config import obtener_config
from app.nucleo.dependencias import UsuarioActual
from app.nucleo.errores import ErrorNegocio, NoEncontrado, SinPermiso
from app.paquetes.academico import politicas as academico
from app.paquetes.personas import repository as repo
from app.paquetes.personas.schemas import EstadoFotoPerfilSalida, FotoPerfilSalida

_MENSAJE_EXAMEN = "No puedes cambiar tu foto un día antes ni el día del examen"
_PREFIJO_URL = "/static/uploads/perfiles/"
_FORMATOS = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}
_MIME_POR_EXTENSION = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def _backend_dir() -> Path:
    # .../backend/app/paquetes/personas/casos_uso/ este archivo
    return Path(__file__).resolve().parents[4]


def _directorio() -> Path:
    configurado = Path(obtener_config().DIRECTORIO_FOTOS_PERFIL)
    return configurado if configurado.is_absolute() else _backend_dir() / configurado


def _url_publica(nombre: str) -> str:
    return f"{_PREFIJO_URL}{nombre}"


def _max_bytes() -> int:
    return max(1, obtener_config().FOTO_PERFIL_MAX_MB) * 1024 * 1024


def _normalizar_imagen(contenido: bytes, content_type: str | None) -> tuple[bytes, str]:
    """Valida la imagen y la vuelve a codificar. Devuelve (bytes, extensión)."""
    if not contenido:
        raise ErrorNegocio("Seleccione una imagen para su foto de perfil.")
    if content_type and not content_type.lower().startswith("image/"):
        raise ErrorNegocio("Formato no permitido. Use una imagen JPG, PNG o WEBP.")
    limite = _max_bytes()
    if len(contenido) > limite:
        raise ErrorNegocio(f"La foto no puede superar los {obtener_config().FOTO_PERFIL_MAX_MB} MB.")

    try:
        with Image.open(BytesIO(contenido)) as imagen:
            imagen.load()
            formato = (imagen.format or "").upper()
            if formato not in _FORMATOS:
                raise ErrorNegocio("Formato no permitido. Use una imagen JPG, PNG o WEBP.")
            salida = BytesIO()
            if formato == "JPEG":
                imagen.convert("RGB").save(salida, format="JPEG", quality=90, optimize=True)
            elif formato == "PNG":
                imagen.save(salida, format="PNG", optimize=True)
            else:
                imagen.save(salida, format="WEBP", quality=90, method=4)
    except ErrorNegocio:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ErrorNegocio("El archivo no es una imagen válida.")

    normalizado = salida.getvalue()
    if len(normalizado) > limite:
        raise ErrorNegocio(f"La foto no puede superar los {obtener_config().FOTO_PERFIL_MAX_MB} MB.")
    return normalizado, _FORMATOS[formato][0]


def _guardar_sincrono(contenido: bytes, extension: str, ci: str) -> str:
    carpeta = _directorio()
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = f"{ci}_{uuid4().hex}{extension}"
    (carpeta / nombre).write_bytes(contenido)
    return _url_publica(nombre)


def _borrar_sincrono(url: str | None) -> None:
    """Borra el archivo anterior, solo si está dentro del directorio de fotos."""
    if not url:
        return
    carpeta = _directorio().resolve()
    destino = (carpeta / Path(url).name).resolve()
    if destino.parent != carpeta:
        return
    try:
        destino.unlink()
    except FileNotFoundError:
        pass


def _ruta_fisica(url: str) -> Path | None:
    carpeta = _directorio().resolve()
    destino = (carpeta / Path(url).name).resolve()
    if destino.parent != carpeta or not destino.is_file():
        return None
    return destino


def _mime(ruta: Path) -> str:
    return _MIME_POR_EXTENSION.get(ruta.suffix.lower(), "application/octet-stream")


async def _id_gestion_abierta(sesion: AsyncSession) -> int | None:
    gestion = await academico.gestion_abierta(sesion)
    return gestion.id_gestion if gestion else None


async def _bloqueada_por_examen(sesion: AsyncSession, ci: str) -> bool:
    gestion = await _id_gestion_abierta(sesion)
    if gestion is None:
        return False
    return await repo.estudiante_con_examen_cercano(sesion, ci, gestion)


async def estado(sesion: AsyncSession, usuario: UsuarioActual) -> EstadoFotoPerfilSalida:
    """Estado de la foto propia y si en este momento se puede cambiar."""
    fila = await repo.persona_foto(sesion, usuario.ci)
    if fila is None:
        raise NoEncontrado("No existe una persona con ese CI.")
    motivo = None
    if await repo.es_estudiante(sesion, usuario.ci) and await _bloqueada_por_examen(sesion, usuario.ci):
        motivo = _MENSAJE_EXAMEN
    return EstadoFotoPerfilSalida(
        ci=fila.ci, foto_perfil_url=fila.foto_perfil_url, puede_cambiar=motivo is None, motivo=motivo,
    )


async def actualizar(sesion: AsyncSession, usuario: UsuarioActual, ci: str,
                     archivo: UploadFile) -> FotoPerfilSalida:
    if ci != usuario.ci and usuario.rol != "administrador":
        raise SinPermiso("Solo puede cambiar su propia foto de perfil.")
    fila = await repo.persona_foto(sesion, ci)
    if fila is None:
        raise NoEncontrado("No existe una persona con ese CI.")
    if ci == usuario.ci and usuario.rol == "estudiante" and await _bloqueada_por_examen(sesion, ci):
        raise ErrorNegocio(_MENSAJE_EXAMEN)

    normalizado, extension = _normalizar_imagen(await archivo.read(), archivo.content_type)
    url = await asyncio.to_thread(_guardar_sincrono, normalizado, extension, ci)
    try:
        actualizado = await repo.actualizar_foto_perfil(sesion, ci, url)
    except Exception:
        await asyncio.to_thread(_borrar_sincrono, url)
        raise
    if not actualizado:
        await asyncio.to_thread(_borrar_sincrono, url)
        raise NoEncontrado("No existe una persona con ese CI.")

    if fila.foto_perfil_url and fila.foto_perfil_url != url:
        await asyncio.to_thread(_borrar_sincrono, fila.foto_perfil_url)
    return FotoPerfilSalida(ci=ci, foto_perfil_url=url)


async def ver(sesion: AsyncSession, usuario: UsuarioActual, ci: str) -> tuple[Path, str]:
    """Ruta física y tipo MIME de la foto, si el usuario tiene permiso para verla."""
    if not await repo.puede_ver_foto(
        sesion, usuario.rol, usuario.ci, await _id_gestion_abierta(sesion), ci
    ):
        raise SinPermiso("No tiene permiso para ver esta foto de perfil.")
    fila = await repo.persona_foto(sesion, ci)
    if fila is None:
        raise NoEncontrado("No existe una persona con ese CI.")
    ruta = _ruta_fisica(fila.foto_perfil_url) if fila.foto_perfil_url else None
    if ruta is None:
        raise NoEncontrado("Esta persona no tiene foto de perfil.")
    return ruta, _mime(ruta)
