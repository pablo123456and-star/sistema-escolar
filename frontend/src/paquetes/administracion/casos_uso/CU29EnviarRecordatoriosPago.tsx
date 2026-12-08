import { useState } from 'react'
import { EyeIcon, Loader2Icon, MailIcon, SendIcon } from 'lucide-react'
import Confirmar from '@/componentes/Confirmar'
import { Campo, EncabezadoPagina, FilaMensaje, Paginacion } from '@/componentes/comunes'
import { Badge } from '@/componentes/ui/badge'
import { Button } from '@/componentes/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/componentes/ui/card'
import { Checkbox } from '@/componentes/ui/checkbox'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/componentes/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/componentes/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { bolivianos } from '@/lib/formato'
import { mensajeError } from '@/nucleo/api'
import { useGestiones } from '@/paquetes/academico/api'
import { useDeudasRecordatorios, useEnviarRecordatorios, useVistaRecordatorios } from '../api'
import { MESES, type DestinatarioRecordatorio, type MensajeRecordatorio } from '../schemas'

const TAMANO = 10

function clave(d: DestinatarioRecordatorio): string {
  return JSON.stringify([d.ci_estudiante, d.ci_tutor])
}

function ContenidoMensaje({ mensaje }: { mensaje: MensajeRecordatorio }) {
  return (
    <div className="min-w-0 space-y-2 text-sm text-slate-700">
      <p className="break-words"><span className="font-medium">Para</span> · {mensaje.correo}</p>
      <p className="break-words"><span className="font-medium">Asunto</span> · {mensaje.asunto}</p>
      <p className="whitespace-pre-wrap break-words rounded-md border bg-slate-50 p-3">{mensaje.cuerpo}</p>
    </div>
  )
}

export default function CU29EnviarRecordatoriosPago() {
  const gestiones = useGestiones()
  const [gestion, setGestion] = useState<number | null>(null)
  const [pagina, setPagina] = useState(1)
  const [marcados, setMarcados] = useState<string[]>([])
  const [vistaAbierta, setVistaAbierta] = useState(false)
  const [confirmar, setConfirmar] = useState(false)
  const consulta = useDeudasRecordatorios(gestion)
  const vista = useVistaRecordatorios()
  const envio = useEnviarRecordatorios()

  const deudas = consulta.data?.deudas ?? []
  const paginaActual = Math.min(pagina, Math.max(1, Math.ceil(deudas.length / TAMANO)))
  const aptos = deudas.filter((d) => !d.motivo)
  const seleccion = aptos.filter((d) => marcados.includes(clave(d)))
  const limite = consulta.data?.limite_destinatarios ?? 0
  const seleccionCompleta = aptos.length > 0 && seleccion.length === Math.min(limite, aptos.length)
  const ocupado = vista.isPending || envio.isPending
  const error = gestiones.error ?? consulta.error ?? vista.error
  const resumen = envio.data

  function cambiarGestion(valor: string) {
    setGestion(Number(valor))
    setPagina(1)
    setMarcados([])
    vista.reset()
    envio.reset()
  }

  function generarVista() {
    if (gestion === null || seleccion.length === 0) return
    envio.reset()
    vista.mutate({
      id_gestion: gestion,
      destinatarios: seleccion.map(({ ci_estudiante, ci_tutor }) => ({ ci_estudiante, ci_tutor })),
    }, { onSuccess: () => setVistaAbierta(true) })
  }

  function enviar() {
    if (!vista.data || !confirmar) return
    envio.mutate(vista.data.token, {
      onSuccess: () => {
        setConfirmar(false)
        setMarcados([])
        vista.reset()
      },
    })
  }

  return (
    <div className="space-y-5">
      <EncabezadoPagina titulo="Recordatorios de pago"
        descripcion="Consulta cuotas vencidas y prepara recordatorios para los tutores responsables de pago." />

      <Card>
        <CardContent className="space-y-4 py-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end">
            <Campo etiqueta="Gestión académica" htmlFor="gestion-recordatorios">
              <Select value={gestion === null ? '' : String(gestion)} onValueChange={cambiarGestion}
                disabled={gestiones.isPending || gestiones.isError || ocupado}>
                <SelectTrigger id="gestion-recordatorios" className="w-full sm:min-w-52">
                  <SelectValue placeholder={gestiones.isPending ? 'Cargando gestiones…' : 'Seleccione una gestión'} />
                </SelectTrigger>
                <SelectContent>
                  {gestiones.data?.map((g) => (
                    <SelectItem key={g.id_gestion} value={String(g.id_gestion)}>{g.anio} ({g.estado_gestion})</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Campo>
            <Button type="button" disabled={!seleccion.length || ocupado || consulta.isError} onClick={generarVista}>
              {vista.isPending ? <Loader2Icon className="animate-spin" /> : <EyeIcon />}
              {vista.isPending ? 'Preparando vista…' : 'Vista previa'}
            </Button>
          </div>
          {consulta.data?.modo === 'SIMULADO' && (
            <p className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
              <Badge variant="secondary">SIMULADO</Badge> Los mensajes se generan para revisión y no se entregan.
            </p>
          )}
          {error && <p role="alert" className="text-sm text-destructive">{mensajeError(error)}</p>}
          {(gestiones.isError || consulta.isError) && (
            <Button variant="outline" size="sm" onClick={() => {
              if (gestiones.isError) void gestiones.refetch()
              else void consulta.refetch()
            }}>Reintentar</Button>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Cuotas vencidas</CardTitle>
          {!!aptos.length && (
            <p className="text-sm text-slate-500">{seleccion.length} seleccionados · Hasta {limite} por envío</p>
          )}
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-10">
                  <Checkbox aria-label="Seleccionar destinatarios elegibles hasta el límite"
                    disabled={!aptos.length || ocupado}
                    checked={seleccionCompleta ? true : seleccion.length > 0 ? 'indeterminate' : false}
                    onCheckedChange={(checked) => setMarcados(checked ? aptos.slice(0, limite).map(clave) : [])} />
                </TableHead>
                <TableHead>Estudiante</TableHead>
                <TableHead>Tutor responsable</TableHead>
                <TableHead>Correo electrónico</TableHead>
                <TableHead>Meses pendientes</TableHead>
                <TableHead className="text-right">Importe adeudado</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(gestion === null || consulta.isPending || consulta.isError || deudas.length === 0) && (
                <FilaMensaje columnas={6} cargando={gestion !== null && consulta.isPending}
                  mensaje={gestion === null ? 'Seleccione una gestión para consultar sus cuotas vencidas.'
                    : consulta.isError ? 'No se pudieron consultar las cuotas vencidas.'
                      : 'No hay cuotas vencidas en esta gestión.'} />
              )}
              {!consulta.isError && deudas.slice((paginaActual - 1) * TAMANO, paginaActual * TAMANO).map((d) => {
                const id = clave(d)
                const elegido = marcados.includes(id)
                return (
                  <TableRow key={id}>
                    <TableCell>
                      <Checkbox aria-label={`Seleccionar a ${d.tutor ?? 'tutor sin responsable'} para ${d.estudiante}`}
                        disabled={!!d.motivo || ocupado || (!elegido && seleccion.length >= limite)}
                        checked={elegido && !d.motivo}
                        onCheckedChange={(checked) => setMarcados((actuales) =>
                          checked ? [...actuales, id] : actuales.filter((valor) => valor !== id))} />
                    </TableCell>
                    <TableCell className="font-medium whitespace-normal">{d.estudiante}</TableCell>
                    <TableCell className="whitespace-normal">
                      {d.tutor ?? '—'}
                      {d.motivo && <p className="text-xs text-slate-500">{d.motivo}</p>}
                    </TableCell>
                    <TableCell>{d.correo ?? '—'}</TableCell>
                    <TableCell className="max-w-64 whitespace-normal">{d.cuotas.map((c) => MESES[c.mes - 1]).join(', ')}</TableCell>
                    <TableCell className="text-right font-medium tabular-nums">{bolivianos(Number(d.deuda))}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
          {deudas.length > TAMANO && !consulta.isError && (
            <Paginacion pagina={paginaActual} tamano={TAMANO} total={deudas.length} etiqueta="registros" onCambiar={setPagina} />
          )}
        </CardContent>
      </Card>

      {resumen && (
        <Card aria-live="polite">
          <CardHeader><CardTitle>Resultado de los recordatorios</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <p><strong>{resumen.enviados}</strong> enviados</p>
              <p><strong>{resumen.simulados}</strong> simulados</p>
              <p><strong>{resumen.omitidos}</strong> omitidos</p>
              <p><strong>{resumen.fallidos}</strong> fallidos</p>
            </div>
            {resumen.resultados.map((r) => {
              const fila = deudas.find((d) => clave(d) === clave(r.destinatario))
              return (
                <div className="space-y-2 rounded-lg border p-3 text-sm" key={clave(r.destinatario)}>
                  <p className="flex flex-wrap items-center gap-2">
                    <Badge variant={r.estado === 'FALLIDO' ? 'destructive' : r.estado === 'ENVIADO' ? 'default' : 'secondary'}>
                      {r.estado}
                    </Badge>
                    <span className="font-medium">{r.estudiante ?? fila?.estudiante ?? 'Destinatario seleccionado'}</span>
                    {(r.tutor ?? fila?.tutor) && <span className="text-slate-500">{r.tutor ?? fila?.tutor}</span>}
                  </p>
                  {r.motivo && <p className="text-slate-600">{r.motivo}</p>}
                  {r.mensaje && <details><summary className="mb-2 cursor-pointer font-medium">Ver correo simulado</summary>
                    <ContenidoMensaje mensaje={r.mensaje} /></details>}
                </div>
              )
            })}
          </CardContent>
        </Card>
      )}

      <Dialog open={vistaAbierta} onOpenChange={setVistaAbierta}>
        <DialogContent className="max-h-[85vh] min-w-0 grid-rows-[auto_minmax(0,1fr)_auto] sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>Vista previa de los recordatorios</DialogTitle>
            <DialogDescription>
              {vista.data?.modo === 'SIMULADO'
                ? 'Revisa el destinatario y el contenido. La simulación no entrega correos.'
                : 'Revisa el destinatario y el contenido antes de continuar con el envío.'}
            </DialogDescription>
          </DialogHeader>
          <div className="min-w-0 space-y-3 overflow-y-auto pr-1">
            {vista.data?.destinatarios.map((r) => (
              <div className="space-y-2 rounded-lg border p-3" key={clave(r.destinatario)}>
                <p className="text-sm font-medium">{r.estudiante ?? 'Destinatario seleccionado'}</p>
                {r.mensaje && <ContenidoMensaje mensaje={r.mensaje} />}
                {r.motivo && <p className="text-sm text-slate-600">{r.motivo}</p>}
              </div>
            ))}
          </div>
          <DialogFooter className="gap-2 border-t pt-4 sm:gap-0">
            <Button variant="outline" onClick={() => setVistaAbierta(false)}>Volver</Button>
            <Button onClick={() => {
              setVistaAbierta(false)
              setConfirmar(true)
            }} disabled={!vista.data?.destinatarios.some((d) => d.mensaje)}>
              <SendIcon /> Enviar recordatorios
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Confirmar abierto={confirmar} ocupado={envio.isPending} onCambiar={(abierto) => {
        if (envio.isPending) return
        setConfirmar(abierto)
        if (!abierto) {
          envio.reset()
          setVistaAbierta(true)
        }
      }}
        titulo={vista.data?.modo === 'SIMULADO' ? 'Confirmar simulación' : 'Confirmar envío de recordatorios'}
        descripcion={<>
          {vista.data?.modo === 'SIMULADO'
            ? 'El sistema volverá a comprobar las cuotas y mostrará el resultado sin entregar correos.'
            : 'El sistema volverá a comprobar las cuotas antes de enviar los mensajes a los tutores responsables.'}
          {envio.isError && <span className="mt-2 block text-destructive" role="alert">{mensajeError(envio.error)}</span>}
        </>}
        textoConfirmar={envio.isPending ? 'Procesando…' : vista.data?.modo === 'SIMULADO' ? 'Simular' : 'Confirmar envío'}
        icono={<MailIcon />} onConfirmar={enviar} />
    </div>
  )
}
