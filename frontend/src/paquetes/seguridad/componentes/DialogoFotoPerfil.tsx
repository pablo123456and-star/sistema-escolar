/**
 * CU32 - Actualizar foto de perfil.
 *
 * Permite elegir una imagen JPG, PNG o WEBP de hasta 2 MB, verla antes de guardar
 * y subirla. Si el backend indica que el estudiante no puede cambiarla (día del
 * examen o el anterior), el botón queda deshabilitado y se explica el motivo.
 */
import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { CameraIcon } from 'lucide-react'
import { toast } from 'sonner'
import AvatarPerfil from '@/componentes/AvatarPerfil'
import { Button } from '@/componentes/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/componentes/ui/dialog'
import { nombreCompleto } from '@/lib/formato'
import { mensajeError } from '@/nucleo/api'
import { useSesion } from '@/nucleo/auth/contexto'
import { useEstadoFotoPerfil, useSubirFotoPerfil } from '../api'

const TIPOS_PERMITIDOS = ['image/jpeg', 'image/png', 'image/webp']
const MAX_BYTES = 2 * 1024 * 1024

export default function DialogoFotoPerfil({
  abierto,
  onCambiar,
}: {
  abierto: boolean
  onCambiar: (v: boolean) => void
}) {
  const { usuario, recargarPerfil } = useSesion()
  const estado = useEstadoFotoPerfil(abierto)
  const subir = useSubirFotoPerfil()
  const [archivo, setArchivo] = useState<File | null>(null)
  const [vista, setVista] = useState<string | null>(null)
  const entrada = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!vista) return
    return () => URL.revokeObjectURL(vista)
  }, [vista])

  if (!usuario) return null

  const nombre = nombreCompleto(usuario)
  const bloqueado = estado.data?.puede_cambiar === false

  const cerrar = () => {
    setArchivo(null)
    setVista(null)
    onCambiar(false)
  }

  const elegir = (evento: ChangeEvent<HTMLInputElement>) => {
    const elegido = evento.target.files?.[0]
    evento.target.value = ''
    if (!elegido) return
    if (!TIPOS_PERMITIDOS.includes(elegido.type)) {
      toast.error('Formato no permitido. Use una imagen JPG, PNG o WEBP.')
      return
    }
    if (elegido.size > MAX_BYTES) {
      toast.error('La foto no puede superar los 2 MB.')
      return
    }
    setArchivo(elegido)
    setVista(URL.createObjectURL(elegido))
  }

  const guardar = async () => {
    if (!archivo) return
    try {
      await subir.mutateAsync(archivo)
      await recargarPerfil()
      toast.success('Foto de perfil actualizada.')
      cerrar()
    } catch (e) {
      toast.error(mensajeError(e))
    }
  }

  return (
    <Dialog open={abierto} onOpenChange={(v) => { if (!v) cerrar() }}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Foto de perfil</DialogTitle>
          <DialogDescription>
            Se mostrará en el menú y en las listas donde aparezca su nombre.
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-col items-center gap-3 py-2">
          {vista ? (
            <img src={vista} alt="Vista previa de la nueva foto" className="size-28 rounded-full border object-cover" />
          ) : (
            <AvatarPerfil
              ci={usuario.ci}
              nombre={nombre}
              tieneFoto={usuario.foto_perfil_url}
              className="size-28 text-2xl"
            />
          )}
          <p className="text-xs text-slate-500">JPG, PNG o WEBP · máximo 2 MB</p>
        </div>

        {bloqueado && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
            {estado.data?.motivo ?? 'No puede cambiar su foto en este momento.'}
          </div>
        )}

        <input
          ref={entrada}
          type="file"
          accept={TIPOS_PERMITIDOS.join(',')}
          className="hidden"
          onChange={elegir}
          aria-label="Seleccionar imagen"
        />

        <DialogFooter className="gap-2 sm:justify-between">
          <Button variant="outline" onClick={() => entrada.current?.click()} disabled={bloqueado}>
            <CameraIcon /> {archivo ? 'Elegir otra' : 'Seleccionar imagen'}
          </Button>
          <div className="flex gap-2">
            <Button variant="ghost" onClick={cerrar}>Cancelar</Button>
            <Button onClick={guardar} disabled={!archivo || bloqueado || subir.isPending}>
              {subir.isPending ? 'Guardando...' : 'Guardar foto'}
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
