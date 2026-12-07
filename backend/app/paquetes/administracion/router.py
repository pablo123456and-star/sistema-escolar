"""
Endpoints del paquete administracion: /api/v1/administracion/...

Cada endpoint llama a su caso de uso en casos_uso/.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.nucleo.dependencias import Administrador, Sesion, UsuarioActual, ip_cliente, requiere_rol

router = APIRouter(prefix="/administracion", tags=["administracion"])

# ============================================================
# CU25 - REGISTRAR PAGO DE MENSUALIDAD
# ============================================================

from app.paquetes.administracion.casos_uso import cu25_registrar_pago_mensualidad as cu25
from app.paquetes.administracion.schemas import (
    ArancelActualizar, ArancelCrear, ArancelesSalida, ArancelNivelSalida, BecaActualizar, BecaCrear, BecaSalida,
    BecasSalida, CobroEntrada, ConfirmarPagoEnLineaEntrada, EstadoCuentaSalida, EstudiantesPagoSalida,
    GenerarCuotasEntrada, GenerarCuotasSalida, MorososSalida, MotivoEntrada, PagoEnLineaEstadoSalida, PagoEnLineaSalida,
    ReciboSalida,
)

EstudianteOTutor = Annotated[UsuarioActual, Depends(requiere_rol("estudiante", "tutor"))]
ConsultaPagos = Annotated[UsuarioActual, Depends(requiere_rol("administrador", "estudiante", "tutor"))]


@router.get("/aranceles", response_model=ArancelesSalida, summary="CU25 - Aranceles de la gestión abierta por nivel")
async def aranceles(_: Administrador, sesion: Sesion):
    return await cu25.aranceles(sesion)


@router.post("/aranceles", response_model=ArancelNivelSalida, status_code=status.HTTP_201_CREATED,
             summary="CU25 - Registrar arancel de un nivel")
async def registrar_arancel(datos: ArancelCrear, _: Administrador, sesion: Sesion):
    return await cu25.registrar_arancel(sesion, datos)


@router.patch("/aranceles/{id_arancel}", response_model=ArancelNivelSalida, summary="CU25 - Modificar arancel")
async def actualizar_arancel(datos: ArancelActualizar, _: Administrador, sesion: Sesion, id_arancel: int):
    return await cu25.actualizar_arancel(sesion, id_arancel, datos)


@router.get("/becas", response_model=BecasSalida, summary="CU25 - Becas de la gestión abierta")
async def becas(_: Administrador, sesion: Sesion):
    return await cu25.becas(sesion)


@router.post("/becas", response_model=BecaSalida, status_code=status.HTTP_201_CREATED,
             summary="CU25 - Registrar beca de un estudiante")
async def registrar_beca(datos: BecaCrear, _: Administrador, sesion: Sesion):
    return await cu25.registrar_beca(sesion, datos)


@router.patch("/becas/{id_beca}", response_model=BecaSalida, summary="CU25 - Modificar beca")
async def actualizar_beca(datos: BecaActualizar, _: Administrador, sesion: Sesion, id_beca: int):
    return await cu25.actualizar_beca(sesion, id_beca, datos)


@router.post("/cuotas/generar", response_model=GenerarCuotasSalida,
             summary="CU25 - Generar las cuotas de un mes (CALL sp_generar_cuotas_mes)")
async def generar_cuotas(datos: GenerarCuotasEntrada, _: Administrador, sesion: Sesion):
    return await cu25.generar_cuotas(sesion, datos)


@router.get("/pagos/estudiantes", response_model=EstudiantesPagoSalida,
            summary="CU25 - Buscar estudiantes para cobrar (con sus cuotas pendientes)")
async def estudiantes_pago(_: Administrador, sesion: Sesion, buscar: str | None = None):
    return await cu25.estudiantes(sesion, buscar)


@router.get("/cuotas", response_model=EstadoCuentaSalida, summary="CU25 - Cuotas de un estudiante y sus tutores")
async def cuotas(usuario: Administrador, sesion: Sesion, ci_estudiante: str):
    return await cu25.estado_cuenta(sesion, usuario, ci_estudiante.strip())


@router.get("/mis-cuotas", response_model=list[EstadoCuentaSalida],
            summary="CU25 - Cuotas del estudiante o de los estudiantes del tutor")
async def mis_cuotas(usuario: EstudianteOTutor, sesion: Sesion):
    return await cu25.mis_cuotas(sesion, usuario)


@router.post("/pagos/{id_pago}/cobrar", response_model=ReciboSalida, summary="CU25 - Cobrar una cuota pendiente")
async def cobrar(datos: CobroEntrada, usuario: Administrador, sesion: Sesion, id_pago: int):
    return await cu25.cobrar(sesion, usuario, id_pago, datos)


@router.get("/pagos/en-linea/estado", response_model=PagoEnLineaEstadoSalida,
            summary="CU25 - ¿Está habilitado el pago en línea (Stripe, modo de prueba)?")
async def estado_pago_en_linea(_: ConsultaPagos):
    return cu25.estado_pago_en_linea()


@router.post("/pagos/en-linea/confirmar", response_model=ReciboSalida,
             summary="CU25 - Confirmar con Stripe un pago en línea y registrar el cobro")
async def confirmar_pago_en_linea(datos: ConfirmarPagoEnLineaEntrada, usuario: EstudianteOTutor, sesion: Sesion):
    return await cu25.confirmar_pago_en_linea(sesion, usuario, datos)


@router.post("/pagos/{id_pago}/pagar-en-linea", response_model=PagoEnLineaSalida,
             summary="CU25 - Iniciar el pago en línea de una cuota (Stripe, modo de prueba)")
async def pagar_en_linea(usuario: EstudianteOTutor, sesion: Sesion, id_pago: int):
    return await cu25.iniciar_pago_en_linea(sesion, usuario, id_pago)


@router.get("/pagos/{id_pago}/recibo", response_model=ReciboSalida, summary="CU25 - Recibo de pago de una cuota pagada")
async def recibo(usuario: ConsultaPagos, sesion: Sesion, id_pago: int):
    return await cu25.recibo(sesion, usuario, id_pago)


@router.post("/pagos/{id_pago}/revertir", response_model=EstadoCuentaSalida,
             summary="CU25 - Revertir un cobro mal hecho (la cuota vuelve a pendiente)")
async def revertir_cobro(datos: MotivoEntrada, usuario: Administrador, sesion: Sesion, id_pago: int):
    return await cu25.revertir_cobro(sesion, usuario, id_pago, datos)


@router.post("/pagos/{id_pago}/anular", response_model=EstadoCuentaSalida, summary="CU25 - Anular una cuota pendiente")
async def anular(datos: MotivoEntrada, usuario: Administrador, sesion: Sesion, id_pago: int):
    return await cu25.anular(sesion, usuario, id_pago, datos)


@router.get("/morosos", response_model=MorososSalida, summary="CU25 - Estudiantes con cuotas atrasadas")
async def morosos(_: Administrador, sesion: Sesion):
    return await cu25.morosos(sesion)


# ============================================================
# CU26 - GESTIONAR INVENTARIO
# ============================================================
# Los movimientos no tienen PUT/PATCH/DELETE a propósito: se corrigen con un movimiento contrario.

from typing import Literal  # noqa: E402

from app.nucleo.esquemas import Mensaje  # noqa: E402
from app.paquetes.administracion.casos_uso import cu26_gestionar_inventario as cu26  # noqa: E402
from app.paquetes.administracion.schemas import (  # noqa: E402
    BienActualizar, BienCrear, BienSalida, EstadoStock, InventarioSalida, MovimientoCrear,
    MovimientoRegistradoSalida, MovimientosSalida,
)


@router.get("/inventario", response_model=InventarioSalida,
            summary="CU26 - Bienes del inventario con su stock (filtro: sin_stock, bajo, normal)")
async def inventario(_: Administrador, sesion: Sesion, buscar: str | None = None, estado: EstadoStock | None = None):
    return await cu26.listar(sesion, buscar, estado)


@router.post("/inventario", response_model=BienSalida, status_code=status.HTTP_201_CREATED,
             summary="CU26 - Registrar un bien (empieza con cantidad 0)")
async def registrar_bien(datos: BienCrear, _: Administrador, sesion: Sesion):
    return await cu26.registrar(sesion, datos)


@router.patch("/inventario/{id_inventario}", response_model=BienSalida,
              summary="CU26 - Corregir nombre, stock mínimo u observación (nunca la cantidad)")
async def actualizar_bien(datos: BienActualizar, _: Administrador, sesion: Sesion, id_inventario: int):
    return await cu26.actualizar(sesion, id_inventario, datos)


@router.delete("/inventario/{id_inventario}", response_model=Mensaje,
               summary="CU26 - Eliminar un bien sin movimientos (registrado por error)")
async def eliminar_bien(_: Administrador, sesion: Sesion, id_inventario: int):
    return await cu26.eliminar(sesion, id_inventario)


@router.get("/inventario/{id_inventario}/movimientos", response_model=MovimientosSalida,
            summary="CU26 - Historial de entradas y salidas de un bien")
async def movimientos_bien(_: Administrador, sesion: Sesion, id_inventario: int):
    return await cu26.movimientos(sesion, id_inventario)


@router.post("/inventario/{id_inventario}/movimientos", response_model=MovimientoRegistradoSalida,
             status_code=status.HTTP_201_CREATED, summary="CU26 - Registrar una entrada o una salida de stock")
async def registrar_movimiento(datos: MovimientoCrear, usuario: Administrador, sesion: Sesion, id_inventario: int):
    return await cu26.registrar_movimiento(sesion, usuario, id_inventario, datos)


# ============================================================
# CU27 - GESTIONAR COMUNICADOS Y CITACIONES
# ============================================================
from app.paquetes.administracion.casos_uso import cu27_gestionar_comunicados as cu27  # noqa: E402
from app.paquetes.administracion.schemas import (  # noqa: E402
    BandejaSalida, ComunicadoCrear, ComunicadoSalida, DestinosSalida, LecturasSalida,
)

LectorComunicados = Annotated[
    UsuarioActual, Depends(requiere_rol("administrador", "profesor", "estudiante", "tutor"))
]
PublicaComunicados = Annotated[UsuarioActual, Depends(requiere_rol("administrador", "profesor"))]


@router.get("/comunicados", response_model=BandejaSalida,
            summary="CU27 - Comunicados y citaciones que ve el usuario (con su estado de lectura)")
async def comunicados(usuario: LectorComunicados, sesion: Sesion,
                      tipo: Literal["general", "citacion"] | None = None):
    return await cu27.bandeja(sesion, usuario, tipo)


@router.get("/comunicados/destinos", response_model=DestinosSalida,
            summary="CU27 - Cursos y estudiantes a los que el usuario puede publicar")
async def destinos_comunicado(usuario: PublicaComunicados, sesion: Sesion):
    return await cu27.destinos(sesion, usuario)


@router.post("/comunicados", response_model=ComunicadoSalida, status_code=status.HTTP_201_CREATED,
             summary="CU27 - Publicar un comunicado o una citación")
async def publicar_comunicado(datos: ComunicadoCrear, usuario: PublicaComunicados, sesion: Sesion):
    return await cu27.publicar(sesion, usuario, datos)


@router.get("/comunicados/{id_comunicado}", response_model=ComunicadoSalida, summary="CU27 - Ver un comunicado")
async def comunicado(usuario: LectorComunicados, sesion: Sesion, id_comunicado: int):
    return await cu27.detalle(sesion, usuario, id_comunicado)


@router.post("/comunicados/{id_comunicado}/leido", response_model=ComunicadoSalida,
             summary="CU27 - Marcar un comunicado como leído (una vez por persona)")
async def marcar_comunicado_leido(usuario: LectorComunicados, sesion: Sesion, id_comunicado: int):
    return await cu27.marcar_leido(sesion, usuario, id_comunicado)


@router.get("/comunicados/{id_comunicado}/lecturas", response_model=LecturasSalida,
            summary="CU27 - Registro de lectura: quién leyó el comunicado y quién no")
async def lecturas_comunicado(usuario: PublicaComunicados, sesion: Sesion, id_comunicado: int):
    return await cu27.lecturas(sesion, usuario, id_comunicado)


@router.delete("/comunicados/{id_comunicado}", response_model=Mensaje, summary="CU27 - Eliminar un comunicado")
async def eliminar_comunicado(usuario: PublicaComunicados, sesion: Sesion, id_comunicado: int):
    return await cu27.eliminar(sesion, usuario, id_comunicado)



# CU30 - Auditar integridad y consistencia de datos
from app.paquetes.administracion.casos_uso import cu30_auditar_integridad_datos as cu30  # noqa: E402
from app.paquetes.administracion.schemas import AuditoriaIntegridadSalida  # noqa: E402


@router.get("/auditoria-integridad", response_model=AuditoriaIntegridadSalida,
            summary="CU30 - Auditar integridad y consistencia de datos")
async def auditar_integridad(
    _: Administrador, sesion: Sesion,
    id_gestion: Annotated[int | None, Query(ge=1, le=2147483647)] = None,
):
    return await cu30.auditar(sesion, id_gestion)


# CU29 - Enviar recordatorios de pago
from app.paquetes.administracion.casos_uso import cu29_enviar_recordatorios_pago as cu29  # noqa: E402
from app.paquetes.administracion.schemas import (  # noqa: E402
    ConfirmacionRecordatoriosCu29, DeudasRecordatoriosCu29, ResultadoEnviosCu29,
    SeleccionRecordatoriosCu29, VistaRecordatoriosCu29,
)


@router.get("/recordatorios-pago", response_model=DeudasRecordatoriosCu29,
            summary="CU29 - Cuotas vencidas y tutores responsables de pago")
async def listar_recordatorios(
    _: Administrador, sesion: Sesion, id_gestion: Annotated[int, Query(ge=1, le=2147483647)],
):
    return await cu29.listar(sesion, id_gestion)


@router.post("/recordatorios-pago/vista-previa", response_model=VistaRecordatoriosCu29,
             summary="CU29 - Generar la vista previa de los recordatorios")
async def vista_previa_recordatorios(datos: SeleccionRecordatoriosCu29, usuario: Administrador, sesion: Sesion):
    return await cu29.vista_previa(sesion, usuario, datos)


@router.post("/recordatorios-pago/enviar", response_model=ResultadoEnviosCu29,
             summary="CU29 - Confirmar y procesar recordatorios de pago")
async def enviar_recordatorios(
    datos: ConfirmacionRecordatoriosCu29, usuario: Administrador, request: Request, sesion: Sesion,
):
    # La autorización solo lee. Libera su conexión antes de reservar o llamar al proveedor.
    await sesion.rollback()
    return await cu29.enviar(usuario, ip_cliente(request), datos.token)
