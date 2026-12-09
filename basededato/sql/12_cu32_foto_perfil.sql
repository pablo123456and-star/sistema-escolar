-- =====================================================================
-- 12 - CU32: FOTO DE PERFIL
-- =====================================================================
-- La foto se guarda como archivo en el backend (backend/static/uploads/perfiles)
-- y en la base solo queda la ruta relativa. Es opcional: mientras no haya foto,
-- la interfaz muestra las iniciales de la persona.
--
-- Este script es aditivo: se puede ejecutar sobre una base ya instalada.
-- =====================================================================

ALTER TABLE persona ADD COLUMN IF NOT EXISTS foto_perfil_url VARCHAR(255);

COMMENT ON COLUMN persona.foto_perfil_url IS
    'Ruta relativa de la foto de perfil (ej. /static/uploads/perfiles/4500001_ab12.jpg). NULL = sin foto.';
