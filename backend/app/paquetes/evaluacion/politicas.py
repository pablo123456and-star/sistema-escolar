"""
Reglas de negocio comunes del paquete evaluacion (compartido).

    - Un profesor solo registra asistencia y notas de SUS clases (asignaciones).
    - Un periodo 'cerrado' solo lo modifica el administrador.
    - Quién ve notas/asistencia/boletines: administrador (todo); profesor (sus estudiantes); tutor (sus estudiantes); estudiante (lo suyo).
    - Las fechas se validan con la hora de Bolivia (America/La_Paz).

Las reglas propias de cada caso de uso están en el encabezado de su archivo en casos_uso/.

Implementado por ahora: lo que usa el CU21 (clase propia, fecha válida, periodo cerrado)
y el CU22 (quién ve a quién).
"""
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.nucleo.dependencias import UsuarioActual
from app.nucleo.errores import ErrorNegocio, NoEncontrado, SinPermiso
from app.paquetes.evaluacion import repository as repo


async def clase_propia(sesion: AsyncSession, usuario: UsuarioActual, id_asignacion: int):
    """La asignación existe y el usuario puede trabajar en ella (administrador o su profesor)."""
    clase = await repo.clase_cu21(sesion, id_asignacion)
    if clase is None:
        raise NoEncontrado("No existe esa clase (asignación de profesor).")
    if usuario.rol != "administrador" and clase.ci_profesor != usuario.ci:
        raise SinPermiso("Solo puede registrar la asistencia de sus propias clases.")
    return clase


async def validar_fecha(sesion: AsyncSession, clase, fecha: date) -> None:
    """La fecha no es futura (hora de Bolivia) y está dentro de la gestión de la clase."""
    if fecha > await repo.hoy(sesion):
        raise ErrorNegocio("No se puede registrar asistencia de una fecha futura.")
    if not clase.fecha_inicio_g <= fecha <= clase.fecha_final_g:
        raise ErrorNegocio(
            f"La fecha debe estar dentro de la gestión {clase.anio} "
            f"({clase.fecha_inicio_g:%d/%m/%Y} al {clase.fecha_final_g:%d/%m/%Y})."
        )
    # CU31: feriados y vacaciones bloquean registro de asistencia.
    tipo = await repo.evento_no_clase_en_fecha_cu31(sesion, fecha)
    if tipo:
        raise ErrorNegocio(f"Ese día no hay clases: {tipo}")


async def restriccion_edicion(sesion: AsyncSession, usuario: UsuarioActual, clase, fecha: date) -> ErrorNegocio | None:
    """Error que impide al usuario modificar la asistencia de esa fecha (None si puede).
    Se devuelve en lugar de lanzarse para que la consulta muestre el motivo sin fallar."""
    if clase.estado_gestion != "abierta":
        return ErrorNegocio(f"La gestión {clase.anio} está cerrada.")
    periodo = await repo.periodo_de_fecha_cu21(sesion, clase.id_gestion, fecha)
    if periodo and periodo.estado_periodo == "cerrado" and usuario.rol != "administrador":
        return SinPermiso(f"El {periodo.nombre_periodo} está cerrado: solo el administrador puede corregir su asistencia.")
    return None


# ============================================================
# CU22 - CONSULTAR HISTORIAL DE ASISTENCIA
# ============================================================

_SOLO_SUYOS = {
    "estudiante": "Solo puede consultar su propia información.",
    "tutor": "Solo puede consultar a los estudiantes de los que es tutor.",
    "profesor": "Solo puede consultar a los estudiantes de los cursos en los que dicta clases.",
}


async def estudiante_visible(sesion: AsyncSession, usuario: UsuarioActual, ci_estudiante: str, id_gestion: int | None):
    """Inscripción del estudiante en la gestión, si el usuario puede verlo: administrador a todos,
    profesor a los de sus cursos, tutor a sus estudiantes y estudiante a sí mismo (si no, 403)."""
    filas = []
    if id_gestion is not None:
        filas = await repo.estudiantes_cu22(sesion, id_gestion, usuario.rol, usuario.ci, ci_estudiante)
    if filas:
        return filas[0]
    if usuario.rol == "administrador":
        raise NoEncontrado("El estudiante no tiene inscripción en esa gestión.")
    raise SinPermiso(_SOLO_SUYOS.get(usuario.rol, "No tiene permiso para esta operación."))


# ============================================================
# CU23 - REGISTRAR CALIFICACIONES Y EVALUACIONES
# ============================================================

async def clase_para_notas(sesion: AsyncSession, usuario: UsuarioActual, id_asignacion: int):
    """La clase existe y el usuario registra sus notas (administrador o el profesor que la dicta)."""
    clase = await repo.clase_cu23(sesion, id_asignacion)
    if clase is None:
        raise NoEncontrado("No existe esa clase (asignación de profesor).")
    if usuario.rol != "administrador" and clase.ci_profesor != usuario.ci:
        raise SinPermiso("Solo puede registrar las notas de las materias que usted dicta.")
    return clase


def restriccion_notas(rol: str, periodo) -> ErrorNegocio | None:
    """Error que impide modificar las notas de ese periodo (None si se puede).

    - Gestión cerrada: nadie (ya tiene sus resultados finales).
    - Periodo que aún no empieza: nadie (evita cargar notas en el trimestre equivocado).
    - Periodo cerrado: solo el administrador corrige.
    Se devuelve en lugar de lanzarse para que la consulta muestre el motivo sin fallar.
    """
    if periodo.estado_gestion != "abierta":
        return ErrorNegocio(f"La gestión {periodo.anio} está cerrada: sus notas ya no se modifican.")
    if not periodo.iniciado:
        return ErrorNegocio(f"El {periodo.nombre_periodo} aún no empieza (inicia el {periodo.fecha_inicio_p:%d/%m/%Y}).")
    if periodo.estado_periodo == "cerrado" and rol != "administrador":
        return SinPermiso(f"El {periodo.nombre_periodo} está cerrado: solo el Director puede corregir sus notas.")
    return None


def puntaje_valido(valor: float, dimension) -> str | None:
    """Mensaje si el puntaje no está entre 0 y el máximo de la dimensión."""
    maximo = float(dimension.puntaje_maximo)
    if valor < 0 or valor > maximo:
        return f"{dimension.nombre_dimension} debe estar entre 0 y {maximo:g}"
    return None
