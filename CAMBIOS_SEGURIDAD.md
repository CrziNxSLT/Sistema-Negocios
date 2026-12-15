# Configuración y verificación

## Credenciales

El archivo `.env` dejó de seguirse en Git. Las credenciales anteriores siguen presentes en el historial existente. Rotar la contraseña de MySQL y `SECRET_KEY` en los servicios correspondientes, invalidar las sesiones y revisar el acceso a la base. Coordinar con quienes mantienen el repositorio antes de reescribir el historial y actualizar los clones existentes.

Copiar `.env.example` a `.env` en la raíz del proyecto y completar valores nuevos. Para generar una clave de Django se puede usar `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` después de instalar las dependencias.

## Entorno

`DEBUG` está desactivado por defecto. Configurar `ALLOWED_HOSTS` y `CORS_ALLOWED_ORIGINS` con listas separadas por comas. En producción se activa la redirección HTTPS y las cookies seguras. Si hay un proxy TLS, revisar la configuración de cabeceras del proxy antes del despliegue.

## Permisos

Los administradores de Django y los perfiles `JEFE` pueden gestionar inventario, compras y reportes. `EMPLEADO` puede consultar productos y stock y operar ventas y caja. `CLIENTE` puede consultar sus propios puntos y cupones. Revisar esta distribución con las reglas del negocio antes del despliegue. Los permisos se comprueban en el servidor.

## Pruebas

Desde `DJANGO_PUERTO_REAL/BACKEND`, con las dependencias instaladas, ejecutar `python manage.py test --settings=DJANGO_PUERTO_REAL.test_settings`. Esta configuración usa SQLite en memoria. Ejecutar también las pruebas de integración con MySQL en un entorno aislado antes de desplegar.

La migración `HOME/0009` fue corregida para instalaciones nuevas. Las instalaciones que ya la aplicaron no volverán a ejecutarla. Respaldar la base y revisar el estado de migraciones antes de desplegar.
