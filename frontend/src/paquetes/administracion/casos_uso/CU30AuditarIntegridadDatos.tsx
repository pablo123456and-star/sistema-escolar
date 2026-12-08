import { Card, CardContent, CardHeader, CardTitle } from '@/componentes/ui/card'
import { Badge } from '@/componentes/ui/badge'
import { Button } from '@/componentes/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/componentes/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { Campo, EncabezadoPagina, FilaMensaje, Paginacion } from '@/componentes/comunes'
import { mensajeError } from '@/nucleo/api'
import { useGestiones } from '@/paquetes/academico/api'
import { useState } from 'react'
import { useAuditarIntegridad } from '../api'

const TAMANO = 20

export default function CU30AuditarIntegridadDatos() {
  const gestiones = useGestiones()
  const auditoria = useAuditarIntegridad()
  const [gestion, cambiarGestion] = useState('todas')
  const [pagina, cambiarPagina] = useState(1)
  const resultado = auditoria.data
  const registros = resultado?.reglas.flatMap((regla) =>
    regla.registros.map((registro) => ({ ...registro, codigo: regla.codigo }))) ?? []
  const indicadores = resultado && [
    { etiqueta: 'Verificaciones ejecutadas', total: resultado.total_verificaciones },
    { etiqueta: 'Inconsistencias', total: resultado.total_inconsistencias },
    { etiqueta: 'Advertencias', total: resultado.total_advertencias },
  ]

  return (
    <div className="space-y-5">
      <EncabezadoPagina titulo="Auditoría de integridad de datos"
        descripcion="Consulta posibles inconsistencias y advertencias en los datos del sistema. La auditoría es de solo lectura." />
      <Card>
        <CardContent>
          <form className="flex flex-wrap items-end gap-3" onSubmit={(evento) => {
            evento.preventDefault()
            cambiarPagina(1)
            auditoria.mutate(gestion === 'todas' ? undefined : Number(gestion))
          }}>
            <Campo etiqueta="Gestión académica" htmlFor="gestion-auditoria">
              <Select value={gestion} disabled={gestiones.isPending || gestiones.isError || auditoria.isPending}
                onValueChange={(valor) => {
                  cambiarGestion(valor)
                  auditoria.reset()
                }}>
                <SelectTrigger id="gestion-auditoria" className="min-w-52"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="todas">Todas las gestiones</SelectItem>
                  {gestiones.data?.map((g) => (
                    <SelectItem key={g.id_gestion} value={String(g.id_gestion)}>{g.anio} ({g.estado_gestion})</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Campo>
            <Button type="submit" disabled={gestiones.isPending || gestiones.isError || auditoria.isPending}>
              {auditoria.isPending ? 'Ejecutando auditoría…' : 'Ejecutar auditoría'}
            </Button>
          </form>
          {gestiones.isPending && <p role="status" className="mt-3 text-sm">Cargando gestiones…</p>}
          {gestiones.isError && (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <p role="alert" className="text-sm text-destructive">{mensajeError(gestiones.error)}</p>
              <Button type="button" variant="outline" size="sm" onClick={() => void gestiones.refetch()}>Reintentar</Button>
            </div>
          )}
        </CardContent>
      </Card>

      {auditoria.isPending && <p role="status" className="text-sm text-slate-600">Consultando las reglas de auditoría…</p>}
      {auditoria.isError && <p role="alert" className="text-sm text-destructive">{mensajeError(auditoria.error)}</p>}

      {resultado && indicadores && (
        <>
          <div className="grid gap-3 sm:grid-cols-3" aria-live="polite">
            {indicadores.map(({ etiqueta, total }) => (
              <Card key={etiqueta}>
                <CardHeader><CardTitle>{etiqueta}</CardTitle></CardHeader>
                <CardContent className="text-2xl font-semibold tabular-nums">{total}</CardContent>
              </Card>
            ))}
          </div>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {resultado.reglas.map((regla) => (
              <Card key={regla.codigo}>
                <CardHeader>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{regla.codigo}</Badge>
                    <Badge variant={regla.clasificacion === 'INCONSISTENCIA' ? 'destructive' : 'secondary'}>
                      {regla.clasificacion === 'INCONSISTENCIA' ? 'Inconsistencia' : 'Advertencia'}
                    </Badge>
                  </div>
                  <CardTitle>{regla.nombre}</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-sm text-slate-600">
                  <p>{regla.descripcion}</p>
                  <p className="font-medium">
                    {regla.estado === 'no_aplica'
                      ? 'No aplica. El alcance seleccionado no tiene una gestión abierta.'
                      : `Ejecutada · ${regla.cantidad} registros afectados`}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
          <Card>
            <CardHeader><CardTitle>Registros afectados</CardTitle></CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Regla</TableHead><TableHead>Registro</TableHead><TableHead>CI</TableHead>
                    <TableHead>Persona</TableHead><TableHead>Gestión</TableHead><TableHead>Detalle</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {registros.length === 0 && <FilaMensaje columnas={6} mensaje="Las verificaciones ejecutadas no encontraron incidencias." />}
                  {registros.slice((pagina - 1) * TAMANO, pagina * TAMANO).map((r) => (
                    <TableRow key={`${r.codigo}-${r.registro}-${r.anio}`}>
                      <TableCell>{r.codigo}</TableCell><TableCell>{r.registro}</TableCell><TableCell>{r.ci}</TableCell>
                      <TableCell>{r.nombre}</TableCell><TableCell>{r.anio ?? 'Global'}</TableCell><TableCell>{r.detalle}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              {registros.length > TAMANO && (
                <Paginacion pagina={pagina} tamano={TAMANO} total={registros.length}
                  etiqueta="registros" onCambiar={cambiarPagina} />
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  )
}
