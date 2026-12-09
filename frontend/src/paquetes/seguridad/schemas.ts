/**
 * Tipos y validaciones (Zod) del paquete seguridad. Espejo de backend/app/paquetes/seguridad/schemas.py.
 * Compartido por todos sus casos de uso.
 */
import { z } from 'zod'

export type Rol = 'administrador' | 'profesor' | 'estudiante' | 'tutor'
export type EstadoUsuario = 'activo' | 'inactivo' | 'bloqueado'

// ---- CU01 -------------------------------------------------------------------
export type Perfil = {
  id_usuario: number
  nombre_usuario: string
  rol: Rol
  ci: string
  nombres: string
  apellidos: string
  email: string | null
  cargo: string | null
  ultimo_acceso: string | null
  foto_perfil_url: string | null
}

export type Sesion = { token: string; expira: string; usuario: Perfil }

// ---- CU32 -------------------------------------------------------------------
export type FotoPerfil = { ci: string; foto_perfil_url: string | null }
export type EstadoFotoPerfil = FotoPerfil & { puede_cambiar: boolean; motivo: string | null }

export type ResumenInicio = {
  usuarios_activos: number
  estudiantes_activos: number
  tutores: number
  cursos: number
  gestion: string | null
  actividades: { fecha_hora: string; accion: string; modulo: string | null; nombre_usuario: string | null }[]
}

export const REQUISITOS_CONTRASENA = [
  { id: 'longitud', etiqueta: 'Mínimo 8 caracteres', test: (p: string) => p.length >= 8 },
  { id: 'mayuscula', etiqueta: 'Al menos una letra mayúscula (A-Z)', test: (p: string) => /[A-Z]/.test(p) },
  { id: 'minuscula', etiqueta: 'Al menos una letra minúscula (a-z)', test: (p: string) => /[a-z]/.test(p) },
  { id: 'numero', etiqueta: 'Al menos un número (0-9)', test: (p: string) => /[0-9]/.test(p) },
  { id: 'especial', etiqueta: 'Al menos un carácter especial (!@#$%^&*)', test: (p: string) => /[!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?~`]/.test(p) },
]

export const contrasenaNueva = z
  .string()
  .min(8, 'Mínimo 8 caracteres')
  .max(64, 'Máximo 64 caracteres')
  .regex(/[A-Z]/, 'Debe incluir al menos una letra mayúscula')
  .regex(/[a-z]/, 'Debe incluir al menos una letra minúscula')
  .regex(/[0-9]/, 'Debe incluir al menos un número')
  .regex(/[!@#$%^&*()_+\-=[\]{};':"\\|,.<>/?~`]/, 'Debe incluir al menos un carácter especial (!@#$%^&*)')

export const esquemaLogin = z.object({
  identificador: z.string().trim().min(1, 'Ingrese su usuario o correo'),
  contrasena: z.string().min(1, 'Ingrese su contraseña'),
  recordar: z.boolean(),
})
export type DatosLogin = z.infer<typeof esquemaLogin>

export const esquemaRecuperar = z.object({
  correo: z
    .string()
    .trim()
    .min(1, 'Ingrese su correo electrónico')
    .email('Ingrese un formato de correo electrónico válido (ej. usuario@ejemplo.com)'),
})
export type DatosRecuperar = z.infer<typeof esquemaRecuperar>

export const esquemaRestablecer = z
  .object({
    nueva: contrasenaNueva,
    confirmar: z.string().min(1, 'Confirme su nueva contraseña'),
  })
  .refine((d) => d.nueva === d.confirmar, { message: 'Las contraseñas no coinciden', path: ['confirmar'] })
export type DatosRestablecer = z.infer<typeof esquemaRestablecer>

export const esquemaCambiarContrasena = z
  .object({
    actual: z.string().min(1, 'Ingrese su contraseña actual'),
    nueva: contrasenaNueva,
    confirmar: z.string().min(1, 'Confirme su nueva contraseña'),
  })
  .refine((d) => d.nueva === d.confirmar, { message: 'Las contraseñas no coinciden', path: ['confirmar'] })

// ---- CU02 -------------------------------------------------------------------
export type Usuario = {
  id_usuario: number
  nombre_usuario: string
  estado_usuario: EstadoUsuario
  ultimo_acceso: string | null
  creado_en: string
  id_rol: number
  nombre_rol: Rol
  ci: string
  expedido: string | null
  nombres: string
  apellidos: string
  email: string | null
}

export type PersonaSinCuenta = { ci: string; nombres: string; apellidos: string; email: string | null }

export type SolicitudRecuperacion = {
  id_bitacora: number
  fecha_hora: string
  id_usuario: number
  nombre_usuario: string
  nombres: string
  apellidos: string
  ip: string | null
}

const nombreUsuario = z
  .string()
  .trim()
  .min(3, 'Mínimo 3 caracteres')
  .max(50, 'Máximo 50 caracteres')
  .regex(/^[A-Za-z0-9._-]+$/, 'Solo letras, números, punto, guion y guion bajo (sin espacios ni tildes)')

export const esquemaNuevoUsuario = z
  .object({
    id_rol: z.string().min(1, 'Seleccione el rol'),
    ci_persona: z.string().min(1, 'Seleccione la persona'),
    nombre_usuario: nombreUsuario,
    contrasena: contrasenaNueva,
    confirmar: z.string(),
  })
  .refine((d) => d.contrasena === d.confirmar, { message: 'Las contraseñas no coinciden', path: ['confirmar'] })

export const esquemaEditarUsuario = z.object({
  nombre_usuario: nombreUsuario,
  id_rol: z.string().min(1, 'Seleccione el rol'),
  estado_usuario: z.enum(['activo', 'inactivo', 'bloqueado']),
})

// ---- CU03 -------------------------------------------------------------------
export type RolDetalle = {
  id_rol: number
  nombre_rol: Rol
  descripcion_rol: string | null
  usuarios_activos: number
  usuarios_total: number
}

export type Permiso = { paquete: string; codigo: string; caso_uso: string; roles: Rol[] }

export const esquemaRol = z.object({
  descripcion_rol: z.string().trim().min(1, 'Ingrese la descripción').max(150, 'Máximo 150 caracteres'),
})

// ---- CU04 -------------------------------------------------------------------
export type RegistroBitacora = {
  id_bitacora: number
  fecha_hora: string
  accion: string
  operacion: string | null
  tabla_afectada: string | null
  registro_id: string | null
  modulo: string | null
  ip: string | null
  id_usuario: number | null
  nombre_usuario: string | null
  datos_anteriores: Record<string, unknown> | null
  datos_nuevos: Record<string, unknown> | null
}

export type OpcionesBitacora = { modulos: string[]; tablas: string[]; operaciones: string[] }

export type FiltrosBitacora = {
  desde?: string
  hasta?: string
  modulo?: string
  tabla?: string
  operacion?: string
  usuario?: string
  texto?: string
}
