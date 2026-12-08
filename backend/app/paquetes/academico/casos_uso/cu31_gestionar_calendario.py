"""
CU31 - Gestionar calendario escolar
Paquete: academico

Actores ........: Administrador (gestiona), todos los autenticados (consultan)
Rol del sistema : administrador para crear/editar/eliminar; cualquier usuario autenticado para listar.
Tablas .........: evento_calendario, gestion, asistencia
Usa de la BD ...: (sin procedimientos)

Reglas de negocio:
    - Solo administrador crea, modifica y elimina eventos.
    - Todos los autenticados pueden consultar.
    - Solo se modifica el calendario cuando la gestión está abierta.
    - Las fechas del evento deben estar dentro del rango de la gestión abierta.
    - La fecha de fin no puede ser anterior a la fecha de inicio (también en esquema).
    - "feriado" y "vacaciones" son días sin clases (bloquean asistencia en CU21).
    - Feriados/vacaciones no pueden solaparse entre sí.
    - No se puede declarar feriado/vacaciones en un día que ya tenga asistencia registrada.

Precondición:
    Sesión iniciada. Para modificar: administrador y gestión abierta.

Postcondición:
    El evento queda registrado/actualizado/eliminado en la gestión.

Flujo: router.py -> este caso de uso -> repository.py -> BD.
Estado: IMPLEMENTADO.
"""
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.nucleo.errores import Conflicto, ErrorNegocio, NoEncontrado
from app.paquetes.academico import repository as repo
from app.paquetes.academico.schemas import (
    EventoCalendarioActualizar,
    EventoCalendarioCrear,
    EventoCalendarioSalida,
)


def _fila(fila) -> EventoCalendarioSalida:
    return EventoCalendarioSalida.model_validate(fila._asdict())


async def _gestion(sesion: AsyncSession, id_gestion: int):
    gestion = await repo.obtener_gestion_cu15(sesion, id_gestion)
    if gestion is None:
        raise NoEncontrado("Gestión no encontrada.")
    return gestion


async def _gestion_abierta(sesion: AsyncSession, id_gestion: int):
    gestion = await _gestion(sesion, id_gestion)
    if gestion.estado_gestion != "abierta":
        raise ErrorNegocio(f"La gestión {gestion.anio} está cerrada: no se puede modificar el calendario.")
    return gestion


def _validar_rango(gestion, inicio: date, fin: date) -> None:
    if fin < inicio:
        raise ErrorNegocio("La fecha de fin no puede ser anterior a la fecha de inicio.")
    if inicio < gestion.fecha_inicio_g or fin > gestion.fecha_final_g:
        raise ErrorNegocio(
            f"El evento debe estar dentro de la gestión {gestion.anio} "
            f"({gestion.fecha_inicio_g:%d/%m/%Y} al {gestion.fecha_final_g:%d/%m/%Y})."
        )


async def _validar_no_clases(sesion: AsyncSession, tipo: str, id_gestion: int, inicio: date, fin: date, excepto: int | None = None):
    if tipo not in ("feriado", "vacaciones"):
        return
    choque = await repo.solapamiento_no_clases_cu31(sesion, id_gestion, inicio, fin, excepto)
    if choque:
        raise Conflicto(f"El rango se solapa con otro feriado/vacaciones: \"{choque}\".")
    n = await repo.asistencia_en_rango_cu31(sesion, inicio, fin)
    if n:
        raise Conflicto(
            f"No se puede declarar {tipo} en ese rango porque ya existen {n} registros de asistencia."
        )


async def listar(sesion: AsyncSession, *, id_gestion: int | None = None, mes: int | None = None, anio: int | None = None) -> list[EventoCalendarioSalida]:
    gestion = await repo.obtener_gestion_cu15(sesion, id_gestion) if id_gestion else await repo.gestion_abierta_cu15(sesion)
    if gestion is None:
        return []
    desde = hasta = None
    if mes and anio:
        desde = date(anio, mes, 1)
        # ultimo dia del mes
        if mes == 12:
            hasta = date(anio + 1, 1, 1).fromordinal(date(anio + 1, 1, 1).toordinal() - 1)
        else:
            hasta = date(anio, mes + 1, 1).fromordinal(date(anio, mes + 1, 1).toordinal() - 1)
    elif anio and not mes:
        desde = date(anio, 1, 1)
        hasta = date(anio, 12, 31)
    filas = await repo.listar_eventos_cu31(sesion, gestion.id_gestion, desde, hasta)
    return [_fila(f) for f in filas]


async def crear(sesion: AsyncSession, datos: EventoCalendarioCrear, id_usuario: int) -> EventoCalendarioSalida:
    id_gestion = datos.id_gestion
    if id_gestion is None:
        abierta = await repo.gestion_abierta_cu15(sesion)
        if abierta is None:
            raise ErrorNegocio("No hay una gestión abierta para registrar eventos.")
        id_gestion = abierta.id_gestion
    gestion = await _gestion_abierta(sesion, id_gestion)
    _validar_rango(gestion, datos.fecha_inicio_evento, datos.fecha_fin_evento)
    await _validar_no_clases(sesion, datos.tipo_evento, gestion.id_gestion, datos.fecha_inicio_evento, datos.fecha_fin_evento)
    id_evento = await repo.crear_evento_cu31(
        sesion,
        {
            "titulo": datos.titulo,
            "tipo_evento": datos.tipo_evento,
            "fecha_inicio_evento": datos.fecha_inicio_evento,
            "fecha_fin_evento": datos.fecha_fin_evento,
            "descripcion_evento": datos.descripcion_evento,
            "id_gestion_evento": gestion.id_gestion,
            "id_usuario_creador": id_usuario,
        },
    )
    return _fila(await repo.obtener_evento_cu31(sesion, id_evento))


async def actualizar(sesion: AsyncSession, id_evento: int, datos: EventoCalendarioActualizar) -> EventoCalendarioSalida:
    actual = await repo.obtener_evento_cu31(sesion, id_evento)
    if actual is None:
        raise NoEncontrado("Evento no encontrado.")
    gestion = await _gestion_abierta(sesion, actual.id_gestion_evento)
    nuevos = {
        "titulo": actual.titulo,
        "tipo_evento": actual.tipo_evento,
        "fecha_inicio_evento": actual.fecha_inicio_evento,
        "fecha_fin_evento": actual.fecha_fin_evento,
        "descripcion_evento": actual.descripcion_evento,
        **datos.model_dump(exclude_unset=True),
    }
    _validar_rango(gestion, nuevos["fecha_inicio_evento"], nuevos["fecha_fin_evento"])
    await _validar_no_clases(
        sesion, nuevos["tipo_evento"], gestion.id_gestion, nuevos["fecha_inicio_evento"], nuevos["fecha_fin_evento"], excepto=id_evento
    )
    await repo.actualizar_evento_cu31(sesion, id_evento, nuevos)
    return _fila(await repo.obtener_evento_cu31(sesion, id_evento))


async def eliminar(sesion: AsyncSession, id_evento: int) -> None:
    actual = await repo.obtener_evento_cu31(sesion, id_evento)
    if actual is None:
        raise NoEncontrado("Evento no encontrado.")
    await _gestion_abierta(sesion, actual.id_gestion_evento)
    await repo.eliminar_evento_cu31(sesion, id_evento)
