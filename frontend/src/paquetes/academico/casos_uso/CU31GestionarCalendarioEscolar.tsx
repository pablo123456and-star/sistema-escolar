/**
 * CU31 - Gestionar calendario escolar
 * Paquete: academico
 *
 * Actores ........: Administrador (crea/edita/elimina). Todos los autenticados consultan.
 * Backend ........: backend/app/paquetes/academico/casos_uso/cu31_gestionar_calendario.py
 *
 * Calendario mensual con eventos marcados por color seg?n tipo.
 * Solo el director (administrador) puede registrar/modificar/eliminar eventos.
 * Precondici?n: sesi?n iniciada; para modificar, gesti?n abierta.
 * Postcondici?n: eventos del calendario registrados/actualizados/eliminados.
 */
import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { toast } from 'sonner'
import { cn } from 'cn'
import { CalendarDaysIcon, ChevronLeftIcon, ChevronRightIcon, PencilIcon, PlusIcon, Trash2Icon } from 'lucide-react'
import Confirmar from '@/componentes/Confirmar'
import { BotonAccion, Campo, EncabezadoPagina } from '@/componentes/comunes'
import { Button } from '@/componentes/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/componentes/ui/dialog'
import { Input } from '@/componentes/ui/input'
import { mensajeError } from '@/nucleo/api'
import { useSesion } from '@/nucleo/auth/contexto'
import { useEliminarEventoCalendario, useEventosCalendario, useGuardarEventoCalendario, useGestiones } from '../api'
import { esquemaEventoCalendario, type DatosEventoCalendario, type EventoCalendario, type TipoEventoCalendario } from '../schemas'

const TIPOS: { valor: TipoEventoCalendario; etiqueta: string; clase: string; punto: string }[] = [
  { valor: 'feriado', etiqueta: 'Feriado', clase: 'bg-red-100 text-red-800 border-red-200', punto: 'bg-red-500' },
  { valor: 'vacaciones', etiqueta: 'Vacaciones', clase: 'bg-orange-100 text-orange-800 border-orange-200', punto: 'bg-orange-500' },
  { valor: 'examenes', etiqueta: 'Ex?menes', clase: 'bg-blue-100 text-blue-800 border-blue-200', punto: 'bg-blue-500' },
  { valor: 'acto', etiqueta: 'Acto', clase: 'bg-green-100 text-green-800 border-green-200', punto: 'bg-green-500' },
  { valor: 'reunion', etiqueta: 'Reuni?n', clase: 'bg-purple-100 text-purple-800 border-purple-200', punto: 'bg-purple-500' },
  { valor: 'otro', etiqueta: 'Otro', clase: 'bg-slate-100 text-slate-700 border-slate-200', punto: 'bg-slate-500' },
]

const tipoInfo = (t: string) => TIPOS.find((x) => x.valor === t) ?? TIPOS[TIPOS.length - 1]
const pad = (n: number) => String(n).padStart(2, '0')
const iso = (y: number, m: number, d: number) => `${y}-${pad(m)}-${pad(d)}`
const nombreMes = (y: number, m: number) => new Date(y, m - 1, 1).toLocaleDateString('es-BO', { month: 'long', year: 'numeric' })

function diasDelMes(anio: number, mes: number) {
  const primero = new Date(anio, mes - 1, 1)
  const ultimo = new Date(anio, mes, 0).getDate()
  const offset = (primero.getDay() + 6) % 7 // lunes=0
  const celdas: Array<{ dia: number; fecha: string } | null> = []
  for (let i = 0; i < offset; i++) celdas.push(null)
  for (let d = 1; d <= ultimo; d++) celdas.push({ dia: d, fecha: iso(anio, mes, d) })
  while (celdas.length % 7 !== 0) celdas.push(null)
  return celdas
}

export default function CU31GestionarCalendarioEscolar() {
  const { usuario } = useSesion()
  const esAdmin = usuario?.rol === 'administrador'
  const hoy = new Date()
  const [mes, setMes] = useState(hoy.getMonth() + 1)
  const [anio, setAnio] = useState(hoy.getFullYear())
  const [idGestion, setIdGestion] = useState<number | undefined>(undefined)
  const gestiones = useGestiones()
  const gestionActual = useMemo(() => {
    const lista = gestiones.data ?? []
    if (idGestion) return lista.find((g) => g.id_gestion === idGestion)
    return lista.find((g) => g.estado_gestion === 'abierta') ?? lista[0]
  }, [gestiones.data, idGestion])
  const filtros = { id_gestion: gestionActual?.id_gestion, mes, anio }
  const eventos = useEventosCalendario(filtros)
  const guardar = useGuardarEventoCalendario()
  const eliminar = useEliminarEventoCalendario()

  const [editando, setEditando] = useState<EventoCalendario | null | 'nuevo'>(null)
  const [aEliminar, setAEliminar] = useState<EventoCalendario | null>(null)

  const celdas = useMemo(() => diasDelMes(anio, mes), [anio, mes])
  const porFecha = useMemo(() => {
    const mapa = new Map<string, EventoCalendario[]>()
    for (const ev of eventos.data ?? []) {
      // marcar cada dia del rango que cae en el mes mostrado
      const inicio = ev.fecha_inicio_evento > iso(anio, mes, 1) ? ev.fecha_inicio_evento : iso(anio, mes, 1)
      const finMes = iso(anio, mes, new Date(anio, mes, 0).getDate())
      const fin = ev.fecha_fin_evento < finMes ? ev.fecha_fin_evento : finMes
      let d = new Date(inicio + 'T00:00:00')
      const finD = new Date(fin + 'T00:00:00')
      while (d <= finD) {
        const f = iso(d.getFullYear(), d.getMonth() + 1, d.getDate())
        const arr = mapa.get(f) ?? []
        if (!arr.find((x) => x.id_evento === ev.id_evento)) arr.push(ev)
        mapa.set(f, arr)
        d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1)
      }
    }
    return mapa
  }, [eventos.data, anio, mes])

  const moverMes = (delta: number) => {
    const d = new Date(anio, mes - 1 + delta, 1)
    setMes(d.getMonth() + 1)
    setAnio(d.getFullYear())
  }

  const onGuardar = async (datos: DatosEventoCalendario) => {
    try {
      const id = typeof editando === 'object' && editando ? editando.id_evento : undefined
      await guardar.mutateAsync({
        id,
        datos: { ...datos, id_gestion: gestionActual?.id_gestion, descripcion_evento: datos.descripcion_evento || undefined },
      })
      toast.success(id ? 'Evento actualizado.' : 'Evento registrado.')
      setEditando(null)
    } catch (e) {
      toast.error(mensajeError(e))
    }
  }

  const onEliminar = async () => {
    if (!aEliminar) return
    try {
      await eliminar.mutateAsync(aEliminar.id_evento)
      toast.success('Evento eliminado.')
      setAEliminar(null)
    } catch (e) {
      toast.error(mensajeError(e))
    }
  }

  return (
    <div className="space-y-5">
      <EncabezadoPagina
        titulo="Calendario escolar"
        descripcion="Feriados, vacaciones, ex?menes y actividades de la gesti?n. Los feriados y vacaciones bloquean la asistencia."
        accion={
          esAdmin ? (
            <Button onClick={() => setEditando('nuevo')} disabled={!gestionActual || gestionActual.estado_gestion !== 'abierta'} title={gestionActual?.estado_gestion !== 'abierta' ? 'Solo se puede modificar una gesti?n abierta' : undefined}>
              <PlusIcon /> Nuevo evento
            </Button>
          ) : undefined
        }
      />

      <div className="rounded-xl border bg-white p-4 shadow-sm space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <Button variant="outline" size="icon" onClick={() => moverMes(-1)} aria-label="Mes anterior"><ChevronLeftIcon className="size-4" /></Button>
            <div className="min-w-48 text-center font-semibold capitalize text-slate-800">{nombreMes(anio, mes)}</div>
            <Button variant="outline" size="icon" onClick={() => moverMes(1)} aria-label="Mes siguiente"><ChevronRightIcon className="size-4" /></Button>
          </div>
          <div className="flex items-center gap-2">
            <CalendarDaysIcon className="size-4 text-slate-500" />
            <select
              className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
              value={gestionActual?.id_gestion ?? ''}
              onChange={(e) => setIdGestion(Number(e.target.value))}
            >
              {(gestiones.data ?? []).map((g) => (
                <option key={g.id_gestion} value={g.id_gestion}>Gesti?n {g.anio} ({g.estado_gestion})</option>
              ))}
              {!gestiones.data?.length && <option value="">Sin gesti?n</option>}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          {TIPOS.map((t) => (
            <span key={t.valor} className={cn('inline-flex items-center gap-1 rounded-full border px-2 py-0.5', t.clase)}>
              <span className={cn('size-2 rounded-full', t.punto)} />{t.etiqueta}
            </span>
          ))}
        </div>

        <div className="overflow-x-auto">
          <div className="min-w-[700px]">
            <div className="grid grid-cols-7 border-b bg-slate-50 text-center text-xs font-medium text-slate-600">
              {['Lun', 'Mar', 'Mi?', 'Jue', 'Vie', 'S?b', 'Dom'].map((d) => <div key={d} className="px-2 py-2">{d}</div>)}
            </div>
            <div className="grid grid-cols-7">
              {celdas.map((celda, i) => {
                const evs = celda ? (porFecha.get(celda.fecha) ?? []) : []
                const esHoy = celda?.fecha === iso(hoy.getFullYear(), hoy.getMonth() + 1, hoy.getDate())
                return (
                  <div key={i} className={cn('min-h-24 border-b border-r p-1.5', !celda && 'bg-slate-50/60', esHoy && 'bg-blue-50/40')}>
                    {celda && (
                      <>
                        <div className={cn('mb-1 text-xs font-medium', esHoy ? 'text-blue-700' : 'text-slate-500')}>{celda.dia}</div>
                        <div className="space-y-1">
                          {evs.slice(0, 3).map((ev) => {
                            const t = tipoInfo(ev.tipo_evento)
                            return (
                              <button
                                key={ev.id_evento}
                                type="button"
                                onClick={() => setEditando(ev)}
                                className={cn('block w-full truncate rounded border px-1 py-0.5 text-left text-[11px]', t.clase)}
                                title={`${ev.titulo} (${t.etiqueta})`}
                              >
                                {ev.titulo}
                              </button>
                            )
                          })}
                          {evs.length > 3 && <div className="text-[10px] text-slate-500">+{evs.length - 3} m?s</div>}
                        </div>
                      </>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        {eventos.isError && <p className="text-sm text-red-600">{mensajeError(eventos.error)}</p>}
      </div>

      <div className="rounded-xl border bg-white p-4 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold text-slate-800">Eventos del mes</h2>
        {!eventos.data?.length ? (
          <p className="text-sm text-slate-500">No hay eventos en este mes.</p>
        ) : (
          <ul className="divide-y">
            {eventos.data.map((ev) => {
              const t = tipoInfo(ev.tipo_evento)
              return (
                <li key={ev.id_evento} className="flex items-center justify-between gap-3 py-2">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className={cn('inline-flex rounded-full border px-2 py-0.5 text-xs', t.clase)}>{t.etiqueta}</span>
                      <span className="truncate font-medium text-slate-800">{ev.titulo}</span>
                    </div>
                    <p className="text-xs text-slate-500">
                      {ev.fecha_inicio_evento === ev.fecha_fin_evento ? ev.fecha_inicio_evento : `${ev.fecha_inicio_evento} al ${ev.fecha_fin_evento}`}
                      {ev.descripcion_evento ? ` ? ${ev.descripcion_evento}` : ''}
                    </p>
                  </div>
                  {esAdmin && (
                    <div className="flex shrink-0 gap-1">
                      <BotonAccion etiqueta="Modificar" tono="ambar" onClick={() => setEditando(ev)}><PencilIcon className="size-4" /></BotonAccion>
                      <BotonAccion etiqueta="Eliminar" tono="rojo" onClick={() => setAEliminar(ev)}><Trash2Icon className="size-4" /></BotonAccion>
                    </div>
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </div>

      {editando && (
        <DialogoEvento
          evento={editando === 'nuevo' ? null : editando}
          gestionAnio={gestionActual?.anio}
          gestionInicio={gestionActual?.fecha_inicio_g}
          gestionFin={gestionActual?.fecha_final_g}
          fechaDefecto={iso(anio, mes, 1)}
          onCerrar={() => setEditando(null)}
          onGuardar={onGuardar}
          guardando={guardar.isPending}
        />
      )}

      <Confirmar
        abierto={!!aEliminar}
        onCambiar={(v) => !v && setAEliminar(null)}
        titulo="Eliminar evento"
        descripcion={aEliminar ? `Se eliminar? "${aEliminar.titulo}".` : ''}
        textoConfirmar="Eliminar"
        icono={<Trash2Icon />}
        peligro
        ocupado={eliminar.isPending}
        onConfirmar={onEliminar}
      />
    </div>
  )
}

function DialogoEvento({
  evento, gestionAnio, gestionInicio, gestionFin, fechaDefecto, onCerrar, onGuardar, guardando,
}: {
  evento: EventoCalendario | null
  gestionAnio?: number
  gestionInicio?: string
  gestionFin?: string
  fechaDefecto: string
  onCerrar: () => void
  onGuardar: (d: DatosEventoCalendario) => Promise<void>
  guardando: boolean
}) {
  const esquema = useMemo(() => esquemaEventoCalendario.superRefine((d, ctx) => {
    if (gestionInicio && d.fecha_inicio_evento < gestionInicio) {
      ctx.addIssue({ code: 'custom', path: ['fecha_inicio_evento'], message: `Debe estar dentro de la gesti?n (${gestionInicio} al ${gestionFin}).` })
    }
    if (gestionFin && d.fecha_fin_evento > gestionFin) {
      ctx.addIssue({ code: 'custom', path: ['fecha_fin_evento'], message: `Debe estar dentro de la gesti?n (${gestionInicio} al ${gestionFin}).` })
    }
  }), [gestionInicio, gestionFin])
  const form = useForm<DatosEventoCalendario>({
    resolver: zodResolver(esquema),
    defaultValues: {
      titulo: evento?.titulo ?? '',
      tipo_evento: evento?.tipo_evento ?? 'feriado',
      fecha_inicio_evento: evento?.fecha_inicio_evento ?? fechaDefecto,
      fecha_fin_evento: evento?.fecha_fin_evento ?? fechaDefecto,
      descripcion_evento: evento?.descripcion_evento ?? '',
    },
  })
  const e = form.formState.errors
  return (
    <Dialog open onOpenChange={(v) => !v && onCerrar()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{evento ? 'Modificar evento' : 'Nuevo evento'}</DialogTitle>
          <DialogDescription>
            {gestionAnio ? `Gesti?n ${gestionAnio}. ` : ''}Los feriados y vacaciones bloquean la asistencia.
          </DialogDescription>
        </DialogHeader>
        <form className="grid gap-3" noValidate onSubmit={form.handleSubmit(onGuardar)}>
          <Campo etiqueta="T?tulo" htmlFor="titulo" error={e.titulo?.message}>
            <Input id="titulo" maxLength={150} {...form.register('titulo')} />
          </Campo>
          <Campo etiqueta="Tipo" htmlFor="tipo_evento" error={e.tipo_evento?.message}>
            <select id="tipo_evento" className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm" {...form.register('tipo_evento')}>
              {TIPOS.map((t) => <option key={t.valor} value={t.valor}>{t.etiqueta}</option>)}
            </select>
          </Campo>
          <div className="grid grid-cols-2 gap-3">
            <Campo etiqueta="Fecha inicio" htmlFor="fecha_inicio_evento" error={e.fecha_inicio_evento?.message}>
              <Input id="fecha_inicio_evento" type="date" min={gestionInicio} max={gestionFin} {...form.register('fecha_inicio_evento')} />
            </Campo>
            <Campo etiqueta="Fecha fin" htmlFor="fecha_fin_evento" error={e.fecha_fin_evento?.message}>
              <Input id="fecha_fin_evento" type="date" min={gestionInicio} max={gestionFin} {...form.register('fecha_fin_evento')} />
            </Campo>
          </div>
          <Campo etiqueta="Descripci?n (opcional)" htmlFor="descripcion_evento" error={e.descripcion_evento?.message}>
            <Input id="descripcion_evento" maxLength={1000} {...form.register('descripcion_evento')} />
          </Campo>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onCerrar}>Cancelar</Button>
            <Button type="submit" disabled={guardando}>Guardar</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
