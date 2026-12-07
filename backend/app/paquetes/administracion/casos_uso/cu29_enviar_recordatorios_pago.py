"""CU29 - Consultar mora, generar la vista previa y confirmar recordatorios."""
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from email.errors import HeaderDefect, HeaderParseError
from email.headerregistry import Address
from hashlib import sha256
from hmac import digest
from uuid import uuid4

import jwt
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.nucleo import bd, correo
from app.nucleo.config import obtener_config
from app.nucleo.dependencias import UsuarioActual
from app.nucleo.errores import Conflicto, ErrorNegocio, NoEncontrado
from app.paquetes.administracion import repository as repo
from app.paquetes.administracion.schemas import (
    LIMITE_DESTINATARIOS_CU29, MESES, CuotaRecordatorioCu29, DestinatarioCu29, DeudaRecordatorioCu29,
    DeudasRecordatoriosCu29, EstadoRecordatorioCu29, MensajeRecordatorioCu29, ModoRecordatorioCu29,
    ResultadoEnviosCu29, ResultadoRecordatorioCu29, SeleccionRecordatoriosCu29,
    VistaDestinatarioCu29, VistaRecordatoriosCu29,
)

_ETIQUETA_DOMINIO = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")
_ASUNTO = "Recordatorio de mensualidades — Unidad Educativa Mariscal Sucre G"


class _DestinatarioConfirmado(BaseModel):
    destinatario: DestinatarioCu29
    correo: str | None
    cuotas: dict[int, str]
    motivo: str | None


class _Confirmacion(BaseModel):
    operador: int
    id_gestion: int
    modo: ModoRecordatorioCu29
    destinatarios: list[_DestinatarioConfirmado]


def _correo_valido(valor: str | None) -> str | None:
    if not valor or not valor.strip() or "\r" in valor or "\n" in valor:
        return None
    try:
        direccion = Address(addr_spec=valor.strip())
        dominio = direccion.domain.encode("idna").decode("ascii").lower()
    except (HeaderDefect, HeaderParseError, ValueError):
        return None
    etiquetas = dominio.split(".")
    if not direccion.username or len(etiquetas) < 2 or not all(_ETIQUETA_DOMINIO.fullmatch(e) for e in etiquetas):
        return None
    return Address(username=direccion.username, domain=dominio).addr_spec


async def _anio(sesion: AsyncSession, id_gestion: int) -> int:
    anio = await repo.anio_gestion_cu29(sesion, id_gestion)
    if anio is None:
        raise NoEncontrado("La gestión académica no existe.")
    return anio


async def _deudas(
    sesion: AsyncSession, id_gestion: int, ci_estudiante: str | None = None,
) -> dict[tuple[str, str | None], DeudaRecordatorioCu29]:
    deudas: dict[tuple[str, str | None], DeudaRecordatorioCu29] = {}
    for fila in await repo.cuotas_vencidas_cu29(sesion, id_gestion, ci_estudiante):
        llave = (fila.ci_estudiante, fila.ci_tutor)
        if llave not in deudas:
            email = _correo_valido(fila.email)
            motivo = None
            if not fila.ci_tutor:
                motivo = "El estudiante no tiene tutor responsable de pago."
            elif fila.estado_persona != "activo":
                motivo = "El tutor responsable está inactivo."
            elif not email:
                motivo = "El tutor responsable no tiene un correo válido."
            deudas[llave] = DeudaRecordatorioCu29(
                ci_estudiante=fila.ci_estudiante, estudiante=fila.estudiante, ci_tutor=fila.ci_tutor,
                tutor=fila.tutor or None, correo=email, cuotas=[], deuda=Decimal(0), motivo=motivo,
            )
        deuda = deudas[llave]
        deuda.cuotas.append(CuotaRecordatorioCu29(id_pago=fila.id_pago, mes=fila.mes, monto=fila.monto))
        deuda.deuda += fila.monto
    return deudas


async def listar(sesion: AsyncSession, id_gestion: int) -> DeudasRecordatoriosCu29:
    await _anio(sesion, id_gestion)
    return DeudasRecordatoriosCu29(
        modo=correo.modo_recordatorio_pago(), limite_destinatarios=LIMITE_DESTINATARIOS_CU29,
        deudas=list((await _deudas(sesion, id_gestion)).values()),
    )


def _mensaje(deuda: DeudaRecordatorioCu29, anio: int, cuotas: list[CuotaRecordatorioCu29]) -> MensajeRecordatorioCu29:
    assert deuda.correo and deuda.tutor
    meses = ", ".join(MESES[c.mes - 1] for c in cuotas)
    saldo = sum(c.monto for c in cuotas)
    cuerpo = (
        f"Estimado(a) {deuda.tutor}:\n\n"
        f"Le recordamos que {deuda.estudiante} tiene mensualidades vencidas de la gestión {anio}.\n"
        f"Meses pendientes: {meses}.\n"
        f"Importe adeudado: Bs {saldo:.2f}.\n\n"
        "Para consultas, comuníquese con Secretaría de la Unidad Educativa Mariscal Sucre G. "
        "Si ya realizó el pago, por favor ignore este mensaje."
    )
    return MensajeRecordatorioCu29(correo=deuda.correo, asunto=_ASUNTO, cuerpo=cuerpo)


def _clave() -> bytes:
    # Clave separada de los JWT de inicio de sesión.
    return digest(obtener_config().JWT_SECRETO.encode(), b"cu29:vista-previa", "sha256")


def _huella(valor: str) -> str:
    return sha256(valor.encode()).hexdigest()


def _huella_cuota(cuota: CuotaRecordatorioCu29) -> str:
    return _huella(f"{cuota.mes}:{cuota.monto:.2f}")


async def vista_previa(
    sesion: AsyncSession, usuario: UsuarioActual, datos: SeleccionRecordatoriosCu29,
) -> VistaRecordatoriosCu29:
    anio = await _anio(sesion, datos.id_gestion)
    deudas = await _deudas(sesion, datos.id_gestion)
    modo = correo.modo_recordatorio_pago()
    vistas, confirmados = [], []
    for d in datos.destinatarios:
        deuda = deudas.get((d.ci_estudiante, d.ci_tutor))
        motivo = deuda.motivo if deuda else "No hay cuotas vencidas para este estudiante y tutor responsable."
        mensaje = _mensaje(deuda, anio, deuda.cuotas) if deuda and not motivo else None
        vistas.append(VistaDestinatarioCu29(
            destinatario=d, estudiante=deuda.estudiante if deuda else None, tutor=deuda.tutor if deuda else None,
            mensaje=mensaje, motivo=motivo,
        ))
        confirmados.append(_DestinatarioConfirmado(
            destinatario=d, correo=_huella(mensaje.correo) if mensaje else None,
            cuotas={c.id_pago: _huella_cuota(c) for c in deuda.cuotas} if deuda and mensaje else {}, motivo=motivo,
        ))

    datos_token = _Confirmacion(operador=usuario.id_usuario, id_gestion=datos.id_gestion, modo=modo,
                               destinatarios=confirmados)
    token = jwt.encode({**datos_token.model_dump(mode="json"), "exp": datetime.now(UTC) + timedelta(minutes=10)},
                       _clave(), algorithm="HS256")
    return VistaRecordatoriosCu29(modo=modo, token=token, destinatarios=vistas)


async def _revalidar(sesion: AsyncSession, id_gestion: int, d: _DestinatarioConfirmado, ids: list[int]):
    clave = (d.destinatario.ci_estudiante, d.destinatario.ci_tutor)
    deuda = (await _deudas(sesion, id_gestion, d.destinatario.ci_estudiante)).get(clave)
    if not deuda:
        return None, [], "Las cuotas dejaron de estar vencidas o el tutor ya no es responsable de pago."
    if deuda.motivo:
        return deuda, [], deuda.motivo
    if deuda.correo is None or _huella(deuda.correo) != d.correo:
        return deuda, [], "Cambió el correo del tutor. Genere una vista previa nueva."
    cuotas = [c for c in deuda.cuotas if c.id_pago in ids and _huella_cuota(c) == d.cuotas[c.id_pago]]
    motivo = None if cuotas else "Las cuotas seleccionadas dejaron de estar vencidas o cambiaron de importe."
    return deuda, cuotas, motivo


def _resultado(
    d: _DestinatarioConfirmado, estado: EstadoRecordatorioCu29, deuda: DeudaRecordatorioCu29 | None = None,
    motivo: str | None = None, mensaje: MensajeRecordatorioCu29 | None = None,
) -> ResultadoRecordatorioCu29:
    return ResultadoRecordatorioCu29(
        destinatario=d.destinatario, estado=estado, estudiante=deuda.estudiante if deuda else None,
        tutor=deuda.tutor if deuda else None, motivo=motivo, mensaje=mensaje,
    )


async def _procesar(
    usuario: UsuarioActual, ip: str, confirmacion: _Confirmacion, d: _DestinatarioConfirmado,
) -> ResultadoRecordatorioCu29:
    ci_tutor = d.destinatario.ci_tutor
    if d.motivo or not ci_tutor or not d.cuotas:
        return _resultado(d, "OMITIDO", motivo=d.motivo or "El destinatario no es elegible.")

    tutor = _huella(ci_tutor)
    ids = list(d.cuotas)
    intento = uuid4().hex
    real = confirmacion.modo == "REAL"
    id_gestion = confirmacion.id_gestion

    if real:
        # La reserva se confirma antes de contactar al proveedor. Un proceso que
        # caiga tras la aceptación del correo deja una reserva comprobable.
        async with bd.abrir_sesion(usuario.id_usuario, ip) as sesion:
            await repo.bloquear_tutor_cu29(sesion, ci_tutor)
            deuda, cuotas, motivo = await _revalidar(sesion, id_gestion, d, ids)
            if motivo:
                return _resultado(d, "OMITIDO", deuda, motivo)
            vigentes = [c.id_pago for c in cuotas]
            previas = await repo.cuotas_reservadas_cu29(sesion, tutor, vigentes)
            ids = [id_pago for id_pago in vigentes if id_pago not in previas]
            if not ids:
                return _resultado(d, "OMITIDO", deuda, "Las cuotas ya tienen un envío o intento de hoy en la bitácora.")
            await repo.registrar_recordatorio_cu29(sesion, "RESERVADO", tutor, ids, intento)

    async with bd.abrir_sesion(usuario.id_usuario, ip) as sesion:
        if real:
            await repo.bloquear_tutor_cu29(sesion, ci_tutor)
        bloqueadas = await repo.bloquear_datos_envio_cu29(sesion, ci_tutor, ids)
        deuda, cuotas, motivo = await _revalidar(sesion, id_gestion, d, [i for i in ids if i in bloqueadas])
        vigentes = [c.id_pago for c in cuotas]
        if real:
            descartadas = sorted(set(ids) - set(vigentes))
            await repo.registrar_recordatorio_cu29(sesion, "OMITIDO", tutor, descartadas, intento)
        if motivo or not deuda:
            return _resultado(d, "OMITIDO", deuda, motivo)

        mensaje = _mensaje(deuda, await _anio(sesion, id_gestion), cuotas)
        try:
            estado = await correo.enviar_correo_recordatorio_pago(
                mensaje.correo, deuda.tutor or "", mensaje.asunto, mensaje.cuerpo, modo=confirmacion.modo,
            )
        except ErrorNegocio as exc:
            await repo.registrar_recordatorio_cu29(sesion, "FALLIDO", tutor, vigentes, intento)
            return _resultado(d, "FALLIDO", deuda, exc.detalle)

        await repo.registrar_recordatorio_cu29(sesion, estado, tutor, vigentes, intento)
        excluidas = len(d.cuotas) - len(vigentes)
        aviso = f"Cuotas excluidas por cambios o intentos previos: {excluidas}." if excluidas else None
        return _resultado(d, estado, deuda, aviso, mensaje if estado == "SIMULADO" else None)


async def enviar(usuario: UsuarioActual, ip: str, token: str) -> ResultadoEnviosCu29:
    try:
        datos = jwt.decode(token, _clave(), algorithms=["HS256"], options={"require": ["exp"]})
        confirmacion = _Confirmacion.model_validate(datos)
    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise Conflicto("La vista previa no es válida o venció. Genere una nueva.") from exc
    if confirmacion.operador != usuario.id_usuario or confirmacion.modo != correo.modo_recordatorio_pago():
        raise Conflicto("La vista previa ya no corresponde a la sesión o al modo de envío. Genere una nueva.")

    resultados = [await _procesar(usuario, ip, confirmacion, d) for d in confirmacion.destinatarios]
    return ResultadoEnviosCu29(
        enviados=sum(r.estado == "ENVIADO" for r in resultados), simulados=sum(r.estado == "SIMULADO" for r in resultados),
        omitidos=sum(r.estado == "OMITIDO" for r in resultados), fallidos=sum(r.estado == "FALLIDO" for r in resultados),
        resultados=resultados,
    )
