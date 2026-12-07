"""CU30 - Auditar integridad y consistencia de datos, en modo de consulta."""
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.paquetes.administracion import repository as repo
from app.paquetes.administracion.schemas import (
    AuditoriaIntegridadSalida, ClasificacionCu30, RegistroAuditoriaSalida, ReglaAuditoriaSalida,
)

_REGLAS: tuple[tuple[str, str, str, ClasificacionCu30], ...] = (
    ("R1", "Usuarios activos vinculados a personas inactivas",
     "Compara los estados de cuenta y persona en todo el sistema. El inicio de sesión ya exige ambos estados activos.",
     "INCONSISTENCIA"),
    ("R2", "Inscripciones activas en gestiones cerradas",
     "El cierre de gestión debe finalizar las inscripciones que estaban activas. Las retiradas se conservan.",
     "INCONSISTENCIA"),
    ("R3", "Docentes sin asignación académica",
     "Busca docentes activos sin una asignación de materia y curso en la gestión abierta del alcance seleccionado.",
     "ADVERTENCIA"),
    ("R4", "Estudiantes sin tutor principal",
     "Busca inscripciones activas de estudiantes activos sin un vínculo marcado como tutor principal.",
     "ADVERTENCIA"),
    ("R5", "Cuotas sin inscripción correspondiente",
     "Busca mensualidades pendientes sin inscripción del mismo estudiante y gestión. Una inscripción retirada o finalizada cuenta.",
     "ADVERTENCIA"),
)


async def auditar(sesion: AsyncSession, id_gestion: int | None) -> AuditoriaIntegridadSalida:
    filas = await repo.consultar_integridad_cu30(sesion, id_gestion)
    alcance = filas[0]
    if id_gestion is not None and not alcance["existe_gestion"]:
        raise HTTPException(404, "La gestión académica no existe.")

    registros: dict[str, list[RegistroAuditoriaSalida]] = {codigo: [] for codigo, *_ in _REGLAS}
    for fila in filas:
        if fila["codigo"] is not None:
            registros[fila["codigo"]].append(RegistroAuditoriaSalida.model_validate(dict(fila)))

    reglas = [
        ReglaAuditoriaSalida(
            codigo=codigo, nombre=nombre, descripcion=descripcion, clasificacion=clasificacion,
            estado="no_aplica" if codigo == "R3" and not alcance["hay_abierta"] else "ejecutada",
            cantidad=len(registros[codigo]), registros=registros[codigo],
        )
        for codigo, nombre, descripcion, clasificacion in _REGLAS
    ]
    return AuditoriaIntegridadSalida(
        id_gestion=id_gestion,
        total_verificaciones=sum(regla.estado == "ejecutada" for regla in reglas),
        total_inconsistencias=sum(regla.cantidad for regla in reglas if regla.clasificacion == "INCONSISTENCIA"),
        total_advertencias=sum(regla.cantidad for regla in reglas if regla.clasificacion == "ADVERTENCIA"),
        reglas=reglas,
    )
