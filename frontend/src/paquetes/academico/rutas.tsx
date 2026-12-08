/** Rutas del paquete academico: una por caso de uso (roles según la matriz de permisos del CU03). */
import type { ReactNode } from 'react'
import type { RouteObject } from 'react-router'
import RutaProtegida from '@/nucleo/auth/RutaProtegida'
import type { Rol } from '@/paquetes/seguridad/schemas'
import CU12GestionarNivelesCursos from './casos_uso/CU12GestionarNivelesCursos'
import CU13GestionarMaterias from './casos_uso/CU13GestionarMaterias'
import CU14AsignarProfesor from './casos_uso/CU14AsignarProfesor'
import CU15GestionarGestionAcademica from './casos_uso/CU15GestionarGestionAcademica'
import CU16InscribirEstudiante from './casos_uso/CU16InscribirEstudiante'
import CU17ConsultarHistorialInscripciones from './casos_uso/CU17ConsultarHistorialInscripciones'
import CU31GestionarCalendarioEscolar from './casos_uso/CU31GestionarCalendarioEscolar'

const para = (roles: Rol[], elemento: ReactNode) => <RutaProtegida roles={roles}>{elemento}</RutaProtegida>
const soloAdministrador = (elemento: ReactNode) => para(['administrador'], elemento)

export const rutasAcademico: RouteObject[] = [
  { path: 'academico/niveles-cursos', element: soloAdministrador(<CU12GestionarNivelesCursos />) },
  { path: 'academico/materias', element: soloAdministrador(<CU13GestionarMaterias />) },
  { path: 'academico/asignaciones', element: soloAdministrador(<CU14AsignarProfesor />) },
  { path: 'academico/gestiones', element: soloAdministrador(<CU15GestionarGestionAcademica />) },
  { path: 'academico/inscripciones', element: soloAdministrador(<CU16InscribirEstudiante />) },
  { path: 'academico/cu17', element: para(['administrador', 'estudiante', 'tutor'], <CU17ConsultarHistorialInscripciones />) },
  { path: 'academico/calendario', element: para(['administrador', 'profesor', 'estudiante', 'tutor'], <CU31GestionarCalendarioEscolar />) },
]
