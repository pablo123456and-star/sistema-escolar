/** Rutas del paquete administracion: una por caso de uso (roles según la matriz de permisos del CU03). */
import type { ReactNode } from 'react'
import type { RouteObject } from 'react-router'
import RutaProtegida from '@/nucleo/auth/RutaProtegida'
import type { Rol } from '@/paquetes/seguridad/schemas'
import CU25RegistrarPagoMensualidad from './casos_uso/CU25RegistrarPagoMensualidad'
import CU26GestionarInventario from './casos_uso/CU26GestionarInventario'
import CU27GestionarComunicados from './casos_uso/CU27GestionarComunicados'
import CU29EnviarRecordatoriosPago from './casos_uso/CU29EnviarRecordatoriosPago'
import CU30AuditarIntegridadDatos from './casos_uso/CU30AuditarIntegridadDatos'

const para = (roles: Rol[], elemento: ReactNode) => <RutaProtegida roles={roles}>{elemento}</RutaProtegida>

export const rutasAdministracion: RouteObject[] = [
  { path: 'administracion/pagos', element: para(['administrador', 'estudiante', 'tutor'], <CU25RegistrarPagoMensualidad />) },
  { path: 'administracion/inventario', element: para(['administrador'], <CU26GestionarInventario />) },
  { path: 'administracion/recordatorios-pago', element: para(['administrador'], <CU29EnviarRecordatoriosPago />) },
  { path: 'administracion/auditoria-integridad', element: para(['administrador'], <CU30AuditarIntegridadDatos />) },
  { path: 'administracion/cu27', element: para(['administrador', 'profesor', 'estudiante', 'tutor'], <CU27GestionarComunicados />) },
]
