# Correcciones Backend y Frontend - ElijoHoy

## ✅ Cambios Realizados

### Backend

#### Endpoints Disponibles (`/api/auth`):
1. **POST /register** - Registro de usuario
   - Body: `{ email, password, confirm_password, nombre_completo }`
   - Crea usuario + estudiante automáticamente
   - Retorna: `{ user, access_token, refresh_token }`

2. **POST /login** - Inicio de sesión
   - Body: `{ email, password }`
   - Retorna: `{ user, access_token, refresh_token }`

3. **GET /me** - Obtener usuario actual
   - Header: `Authorization: Bearer <token>`
   - Retorna: `{ user }` (incluye datos de estudiante)

4. **PUT /update-profile** - Actualizar perfil
   - Header: `Authorization: Bearer <token>`
   - Body: Campos del usuario/estudiante a actualizar
   - Retorna: `{ user }`

5. **POST /logout** - Cerrar sesión
   - Header: `Authorization: Bearer <token>`
   - Revoca tokens activos

6. **POST /recover-password** - Recuperar contraseña
   - Body: `{ email }`
   - Envía email con token de recuperación

7. **POST /reset-password** - Restablecer contraseña
   - Body: `{ token, new_password }`
   - Actualiza contraseña con token válido

### Frontend

#### Páginas Corregidas:

**1. LoginPage.vue** ✅
- ❌ Eliminado: Botón "Continuar con Google"
- ❌ Eliminado: Función `loginWithGoogle()`
- ❌ Eliminado: Referencia a `authStore.googleAuth()`
- ❌ Eliminado: Redirect a `/auth/completar-perfil`
- ✅ Ahora: Solo login con email/password → redirect a `/dashboard`

**2. RegistroPage.vue** ✅
- ❌ Eliminado: Botón "Registrarse con Google"
- ❌ Eliminado: Función `registerWithGoogle()`
- ❌ Eliminado: Referencia a `authStore.googleAuth()`
- ❌ Eliminado: Redirect a `/auth/completar-perfil`
- ✅ Ahora: Solo registro con formulario → redirect a `/dashboard`

**3. ConfiguracionesPage.vue** ✅
- ❌ Eliminado: Referencia a `user.perfil_completo`
- ✅ Corregido: `authStore.completeProfile()` → `authStore.updateProfile()`
- ✅ Corregido: Acceso a datos de estudiante mediante `user.estudiante.*`
- ✅ Estado de cuenta simplificado (sin "Perfil Completo/Incompleto")

**4. auth.js (Service)** ✅
- ❌ Eliminado: Método `googleAuth()`
- ❌ Eliminado: Método `completeProfile()`
- ❌ Eliminado: Método `needsProfileCompletion()`
- ✅ Agregado: Método `updateProfile()` → llama a `/api/auth/update-profile`

**5. auth.js (Store)** ✅
- ❌ Eliminado: Acción `googleAuth()`
- ❌ Eliminado: Acción `completeProfile()`
- ❌ Eliminado: Getter `needsProfileCompletion`
- ❌ Eliminado: Propiedad `requiresProfileCompletion` en respuestas
- ✅ Agregado: Acción `updateProfile()`

## 📋 Estructura de Datos

### Usuario (Backend Response):
```json
{
  "id": 1,
  "email": "user@example.com",
  "nombre_completo": "Usuario Ejemplo",
  "activo": true,
  "email_verificado": true,
  "creado_en": "2025-01-01T00:00:00",
  "ultimo_login": "2025-01-15T10:30:00",
  "roles": ["estudiante"],
  "es_admin": false,
  "estudiante": {
    "id": 1,
    "usuario_id": 1,
    "fecha_nacimiento": "2000-01-01",
    "telefono": null,
    "direccion": null,
    "ciudad": null,
    "pais": null,
    "institucion_educativa": "Universidad XYZ",
    "grado": "Tercer Año Universitario",
    "seccion": null,
    "turno": null,
    "intereses": null,
    "objetivos": null,
    "creado_en": "2025-01-01T00:00:00",
    "actualizado_en": "2025-01-15T12:00:00"
  }
}
```

## 🗄️ Base de Datos

### Tablas (PostgreSQL):
1. **usuarios** - Datos de autenticación
2. **estudiantes** - Perfil extendido de estudiantes
3. **roles** - Roles del sistema
4. **usuario_rol** - Relación many-to-many
5. **tokens** - ⭐ Tabla unificada para todos los tokens

### Tipos de Tokens:
- `session` - Tokens de sesión (30 días)
- `refresh` - Tokens de refresco (60 días)
- `password_reset` - Recuperación de contraseña (1 hora)
- `email_verify` - Verificación de email (24 horas)

## 🚀 Para Aplicar Cambios

### 1. Base de Datos:
```bash
# Desde pgAdmin o psql
psql -U elijohoy_user -d elijohoy_db -f migrations_manual.sql
```

### 2. Backend:
```bash
cd elijohoy-backend
# Instalar dependencias si es necesario
pip install -r requirements.txt
# Iniciar servidor
python app.py
```

### 3. Frontend:
```bash
cd elijohoy-fronted
# Instalar dependencias si es necesario
npm install
# Iniciar desarrollo
npm run dev
```

## ✅ Verificación

### APIs que deben funcionar:
- ✅ POST /api/auth/register
- ✅ POST /api/auth/login
- ✅ GET /api/auth/me
- ✅ PUT /api/auth/update-profile
- ✅ POST /api/auth/logout
- ✅ POST /api/auth/recover-password
- ✅ POST /api/auth/reset-password

### Formularios que deben funcionar:
- ✅ Registro de usuario (sin Google)
- ✅ Inicio de sesión (sin Google)
- ✅ Actualizar perfil en Configuraciones
- ✅ Recuperar contraseña
- ✅ Restablecer contraseña
- ⚠️ Cambiar contraseña (pendiente implementar API)

## ⚠️ Funcionalidades Pendientes (No Implementadas):

1. **Cambiar Contraseña** - Falta endpoint en backend
2. **Autenticación con Google** - Eliminado completamente
3. **Refresh Token** - Falta endpoint en backend

## 📝 Notas Importantes:

- El registro ahora crea automáticamente el perfil de estudiante
- Ya no existe el flujo de "completar perfil" después del registro
- Los usuarios pueden actualizar su perfil desde Configuraciones
- Los datos de estudiante están anidados en `user.estudiante`
- Todos los tokens están en una sola tabla unificada