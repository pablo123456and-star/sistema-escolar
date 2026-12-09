/**
 * Avatar de una persona (CU32): muestra su foto de perfil si existe y, si no,
 * sus iniciales. La foto se pide al backend con el token de la sesión (un <img>
 * no envía la cabecera Authorization), por eso se descarga como Blob.
 */
import { useEffect, useState } from 'react'
import { cn } from 'cn'
import { Avatar, AvatarFallback, AvatarImage } from '@/componentes/ui/avatar'
import { AvatarIniciales } from '@/componentes/comunes'
import { iniciales } from '@/lib/formato'
import { obtenerBlob } from '@/nucleo/api'

type ImagenCargada = { clave: string; url: string | null; error: boolean }

export default function AvatarPerfil({
  ci,
  nombre,
  tieneFoto,
  className,
  colorIniciales,
}: {
  ci: string
  nombre: string
  /** null = se sabe que no tiene foto (no se consulta); undefined = consultar. */
  tieneFoto?: string | null
  className?: string
  colorIniciales?: string
}) {
  const clave = `${ci}|${tieneFoto ?? ''}`
  const [cargada, setCargada] = useState<ImagenCargada | null>(null)
  const vigente = cargada !== null && cargada.clave === clave
  const url = vigente && cargada ? cargada.url : null
  const sinFoto = tieneFoto === null || (vigente && cargada?.error === true)

  useEffect(() => {
    if (tieneFoto === null) return
    let activo = true
    let objectUrl: string | null = null
    obtenerBlob(`/perfil/foto/${ci}`)
      .then((blob) => {
        if (!activo) return
        objectUrl = URL.createObjectURL(blob)
        setCargada({ clave, url: objectUrl, error: false })
      })
      .catch(() => {
        if (activo) setCargada({ clave, url: null, error: true })
      })
    return () => {
      activo = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [ci, clave, tieneFoto])

  if (sinFoto || !url) {
    return <AvatarIniciales nombre={nombre} className={cn(colorIniciales, className)} />
  }
  return (
    <Avatar className={className}>
      <AvatarImage src={url} alt={`Foto de ${nombre}`} />
      <AvatarFallback>{iniciales(nombre)}</AvatarFallback>
    </Avatar>
  )
}
