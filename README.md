# Sistema Negocios

Sistema de gestión comercial con API Django REST y frontend React con Vite. Incluye módulos de ventas, compras, inventario, caja, fidelización, reportes y auditoría.

## Estructura

- `DJANGO_PUERTO_REAL/BACKEND/` contiene Django, las aplicaciones y las migraciones.
- `DJANGO_PUERTO_REAL/FRONTEND/` contiene React, Vite y las pruebas de sesión.
- `.env.example` documenta las variables de configuración.
- `CAMBIOS_SEGURIDAD.md` resume las correcciones de seguridad iniciales.

## Requisitos de desarrollo

Se verificaron Python 3.12 y Node.js 24. Para ejecutar la aplicación con su configuración habitual se necesita una instancia MySQL y una base de datos vacía con un usuario autorizado. Las pruebas automatizadas usan SQLite en memoria.

## Configuración local

Desde la raíz del repositorio, en PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
```

Pega el valor generado en `SECRET_KEY` dentro de `.env`. Completa `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` y `DB_PORT` con los datos de tu MySQL local. Conserva `DEBUG=true` solo para desarrollo. El archivo `.env` de la raíz está excluido de Git.

Con la base creada, ejecuta las migraciones y crea un administrador si lo necesitas

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Set-Location DJANGO_PUERTO_REAL\BACKEND
& $python manage.py migrate
& $python manage.py createsuperuser
& $python manage.py runserver 127.0.0.1:8000
```

En otra terminal, desde la raíz

```powershell
Set-Location DJANGO_PUERTO_REAL\FRONTEND
npm ci
npm run dev
```

Abre la dirección que indique Vite. El servidor de desarrollo redirige `/api` y `/auth` a Django en el puerto 8000. El administrador de Django está disponible en `http://127.0.0.1:8000/admin/`.

Los usuarios nuevos reciben un perfil CLIENTE. Para operar como JEFE o EMPLEADO, un administrador debe asignar el rol correspondiente y crear el registro de empleado asociado cuando el flujo lo requiera. Los módulos también esperan datos de referencia, como estados y tipos de eventos y movimientos. Revisa los nombres usados por los servicios antes de cargar datos de prueba. Las migraciones crean las tablas, pero no cargan un catálogo completo.

El inicio de sesión utiliza `POST /auth/api/login/` y devuelve un token. La API recibe el encabezado `Authorization: Token <token>`. No compartas tokens ni contraseñas. El registro público de usuarios todavía no está implementado en la interfaz.

## Verificación

Desde la raíz, con el entorno Python creado

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Set-Location DJANGO_PUERTO_REAL\BACKEND
& $python manage.py test --settings=DJANGO_PUERTO_REAL.test_settings --noinput
& $python manage.py makemigrations --check --dry-run --settings=DJANGO_PUERTO_REAL.test_settings
```

En la carpeta `DJANGO_PUERTO_REAL/FRONTEND`

```powershell
npm ci
npm run lint
npm test
npm run build
```

Las pruebas de Django cubren, entre otros casos, permisos, inicio de sesión, ventas, recepción de compras, ajustes de stock, caja, reportes y auditoría. Las pruebas de React verifican la lectura de sesión y los destinos por rol. La compilación comprueba que Vite puede generar los archivos de distribución. Para validar el entorno real, prueba también con MySQL y realiza un recorrido manual de la interfaz.

## Ramas

`main` y `Produccion` son las ramas iniciales. Crea una rama de trabajo para cada cambio y abre una solicitud de incorporación tras ejecutar las pruebas. La rama `Produccion` por sí sola no despliega la aplicación.

## Antes de publicar

- Revoca o rota las credenciales que estuvieron expuestas en el repositorio original.
- Configura secretos, dominios, HTTPS, CORS y copias de seguridad de la base de datos.
- Usa `DEBUG=false` y ejecuta `manage.py check --deploy` con la configuración de producción.
- Configura un servidor WSGI o ASGI y el servicio de archivos estáticos.
- Verifica permisos, migraciones y restauración de respaldos en un entorno de prueba.

La interfaz incluye pantallas iniciales por rol. Algunos módulos de negocio siguen disponibles principalmente mediante la API. No se ha configurado un despliegue automático.
