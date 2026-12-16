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

Los usuarios nuevos reciben un perfil CLIENTE. Para operar como JEFE o EMPLEADO, un administrador debe asignar el rol correspondiente y crear el registro de empleado asociado cuando el flujo lo requiera. Después de migrar, ejecuta `python manage.py cargar_referencias` y `python manage.py preparar_pos` desde `BACKEND` para cargar de forma repetible los estados, movimientos y eventos base. Los productos y usuarios de negocio se cargan aparte.

El inicio de sesión utiliza `POST /auth/api/login/` y devuelve un token. La API recibe el encabezado `Authorization: Token <token>`. El inicio está limitado a 10 intentos por minuto y la ruta heredada comparte el límite. Cerrar sesión con `POST /auth/api/logout/` revoca el token presentado. No compartas tokens ni contraseñas. El registro público de usuarios todavía no está implementado en la interfaz.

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

## Herramientas de desarrollo

- TypeScript comprueba los tipos de la lógica de sesión. El resto de React sigue usando JavaScript y JSX y puede migrarse gradualmente.
- Playwright prueba el inicio de sesión y las rutas por rol en Chromium con una base SQLite aislada.
- GitHub Actions ejecuta las pruebas de Django con SQLite y MySQL, las comprobaciones de frontend y Playwright en cada solicitud de incorporación.
- Docker Compose prepara un entorno de desarrollo con Django, React, MySQL y Redis.
- Sentry es opcional. Define `SENTRY_DSN` para Django y `VITE_SENTRY_DSN` para React si deseas enviar errores a tu proyecto de Sentry. Revisa su política de datos antes de activarlo. El código elimina campos comunes de usuario y solicitud, aunque los mensajes de error también deben revisarse.
- Celery usa Redis para tareas en segundo plano. Se incluye una tarea manual para consultar productos con stock bajo.

### Verificación ampliada

Con Python 3.12 disponible como `python` y las dependencias de `requirements.txt` instaladas, ejecuta desde `DJANGO_PUERTO_REAL/FRONTEND`

```powershell
npm ci
npm run typecheck
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright inicia Django y Vite en los puertos 8001 y 5174. Crea cuentas ficticias en `.e2e/e2e.sqlite3`, que se excluye de Git. Puedes borrar esa base de pruebas cuando los servidores estén detenidos.

### Desarrollo con Docker

Instala Docker con Compose y, desde la raíz, copia el archivo de ejemplo. Cambia todas las claves de ejemplo antes de iniciar.

```powershell
Copy-Item .env.docker.example .env.docker
docker compose --env-file .env.docker up --build
```

Abre `http://localhost:5173`. Para crear un administrador, ejecuta `docker compose --env-file .env.docker exec backend python manage.py createsuperuser`. Para detener los servicios, usa `docker compose --env-file .env.docker down`. El volumen de MySQL conserva sus datos.

Este entorno usa servidores de desarrollo y está pensado para tu equipo local. Si cambias dependencias del frontend, reconstruye la imagen y actualiza el volumen de módulos según corresponda.

### Tareas en segundo plano

Para iniciar también el trabajador, agrega `--profile jobs` al comando `up`. Luego puedes encolar una revisión desde otra terminal.

```powershell
docker compose --env-file .env.docker --profile jobs up --build
docker compose --env-file .env.docker exec backend python manage.py revisar_stock
```

La tarea devuelve identificadores y cantidades de los productos que alcanzaron su umbral. No está programada periódicamente. Para usarla sin Docker, configura las URL de Redis en `.env` e inicia `celery -A DJANGO_PUERTO_REAL worker --loglevel=INFO` desde el directorio del backend.

## Punto de venta

Los roles EMPLEADO y JEFE con un registro de empleado activo pueden abrir el punto de venta desde su menú. Se requiere una caja abierta para ese empleado y un cliente registrado. El flujo actual registra cobros en efectivo, calcula el vuelto y actualiza stock, caja y auditoría. El servidor calcula el precio y reconoce reintentos de una misma operación.

El punto de venta admite productos con varios lotes y descuenta primero los que vencen antes. Los pagos electrónicos y descuentos requieren ampliaciones. Si se interrumpe la conexión durante el cobro, vuelve a la misma pestaña y consulta la operación pendiente antes de iniciar otra.

Para preparar las referencias en una base existente, revisa los nombres de estados y ejecuta desde `BACKEND` el comando `python manage.py preparar_pos`. Aplica antes las migraciones con `python manage.py migrate`.

Para probar con datos ficticios en una SQLite aislada, desde `BACKEND` ejecuta

```powershell
python manage.py migrate --settings=DJANGO_PUERTO_REAL.demo_settings
python manage.py seed_pos_demo --settings=DJANGO_PUERTO_REAL.demo_settings
python manage.py runserver 127.0.0.1:8000 --settings=DJANGO_PUERTO_REAL.demo_settings
```

El comando muestra contraseñas temporales para `demo_cajero`, `demo_jefe` y `demo_cliente`. Inicia Vite en otra terminal con `npm run dev` desde `FRONTEND`. La base de demostración se guarda como `demo.sqlite3` y queda excluida de Git.

## Caja e inventario

Desde el menú de empleado o jefe se puede consultar el inventario por lote y abrir o cerrar la caja propia. El panel de caja muestra el saldo teórico y calcula la diferencia al cierre. Los jefes con registro de empleado activo pueden ajustar un lote indicando cantidad y motivo. Cada ajuste conserva el saldo anterior y el nuevo en el historial.

La cuenta `demo_jefe` permite probar ajustes. La preparación de referencias mediante `preparar_pos` también crea el tipo de movimiento de ajuste si falta.

## Compras, clientes y reportes

El menú de jefe permite gestionar proveedores, crear órdenes pendientes y registrar su recepción. Cada recepción crea un lote trazable y registra su historial una sola vez, incluso si el producto ya tiene varios lotes. Los pagos de compras se gestionan por separado.

Los jefes pueden crear y editar datos de clientes. Los empleados pueden buscarlos y cada cliente puede consultar su perfil y sus puntos. El reporte por período muestra ventas completadas, compras recibidas y productos destacados. Las compras se agrupan por fecha de creación de la orden.

Ejecuta `python manage.py preparar_pos` desde `BACKEND` para preparar las referencias necesarias después de migrar. Revisa los estados existentes antes de ejecutarlo en una base con datos reales.

## Preparar un servidor de pruebas

`compose.staging.yaml` define un entorno separado con MySQL, Redis, Gunicorn, nginx y Caddy. Requiere un servidor Linux con Docker Compose, un dominio que resuelva a su IP y acceso a los puertos 80 y 443. Configura también el cortafuegos del servidor. Caddy solicita y renueva el certificado HTTPS cuando el dominio es accesible.

1. Copia `.env.staging.example` a `.env.staging` en el servidor. Sustituye todas las claves de ejemplo por valores aleatorios. Define el dominio y las IP o redes autorizadas en `STAGING_ALLOWED_CIDRS`, separadas por espacios. Usa una base exclusiva cuyo nombre termine en `_staging`.
2. Valida la configuración con `docker compose --env-file .env.staging -f compose.staging.yaml config --quiet`.
3. Inicia con `docker compose --env-file .env.staging -f compose.staging.yaml up --build -d`.
4. Prepara referencias con `docker compose --env-file .env.staging -f compose.staging.yaml exec backend python manage.py preparar_pos`.
5. Ejecuta `docker compose --env-file .env.staging -f compose.staging.yaml exec backend python manage.py check --deploy` y verifica el acceso HTTPS desde una IP autorizada.

Para cargar datos ficticios en esa base exclusiva, ejecuta `docker compose --env-file .env.staging -f compose.staging.yaml exec -e STAGING_SEED_ENABLED=true backend python manage.py seed_pos_demo`. El comando imprime claves temporales. Consérvalas en un gestor de secretos y evita compartirlas en registros. El comando se niega a sobrescribir cuentas existentes.

La configuración no publica MySQL ni Redis. Mantén las copias de seguridad cifradas fuera del servidor y prueba su restauración. Activa HSTS gradualmente después de verificar HTTPS. Esta configuración requiere validar las imágenes y el acceso real en el servidor antes de usar datos reales.
