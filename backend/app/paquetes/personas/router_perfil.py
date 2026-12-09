"""
Endpoints del CU32 (foto de perfil): /api/v1/perfil/...

- POST   /perfil/foto        sube o reemplaza la foto propia
- PUT    /perfil/foto/{ci}   el administrador cambia la foto de otra persona
- GET    /perfil/foto/estado estado de la foto propia (puede_cambiar / motivo)
- GET    /perfil/foto/{ci}   entrega la imagen (con la visibilidad del CU32)
"""
from typing import Annotated

from fastapi import APIRouter, File, Path, UploadFile
from fastapi.responses import FileResponse

from app.nucleo.dependencias import Sesion, Usuario
from app.paquetes.personas.casos_uso import cu32_actualizar_foto_perfil as cu32
from app.paquetes.personas.schemas import PATRON_CI, EstadoFotoPerfilSalida, FotoPerfilSalida

router = APIRouter(prefix="/perfil", tags=["perfil"])

CiRuta = Annotated[str, Path(pattern=PATRON_CI)]
ArchivoFoto = Annotated[UploadFile, File(description="Imagen JPG, PNG o WEBP de hasta 2 MB")]


@router.get("/foto/estado", response_model=EstadoFotoPerfilSalida,
            summary="CU32 - Estado de mi foto de perfil")
async def estado_foto(usuario: Usuario, sesion: Sesion):
    return await cu32.estado(sesion, usuario)


@router.post("/foto", response_model=FotoPerfilSalida, summary="CU32 - Subir mi foto de perfil")
async def subir_foto(usuario: Usuario, sesion: Sesion, archivo: ArchivoFoto):
    return await cu32.actualizar(sesion, usuario, usuario.ci, archivo)


@router.put("/foto/{ci}", response_model=FotoPerfilSalida,
            summary="CU32 - Cambiar la foto de otra persona (administrador)")
async def cambiar_foto(ci: CiRuta, usuario: Usuario, sesion: Sesion, archivo: ArchivoFoto):
    return await cu32.actualizar(sesion, usuario, ci, archivo)


@router.get("/foto/{ci}", response_class=FileResponse, summary="CU32 - Ver foto de perfil")
async def ver_foto(ci: CiRuta, usuario: Usuario, sesion: Sesion):
    ruta, tipo = await cu32.ver(sesion, usuario, ci)
    # no-store: al cambiar la foto, la interfaz no debe mostrar la anterior desde la caché
    return FileResponse(ruta, media_type=tipo, headers={"Cache-Control": "no-store"})
