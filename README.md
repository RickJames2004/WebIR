# Control de asistencia — I.E. 7224

## Operación local y sin Internet

La aplicación registra asistencia en SQLite, en el servidor escolar. La conexión a Internet no es necesaria para consultar el padrón local ni guardar marcaciones; el equipo que ejecuta Django y su red local deben seguir disponibles. Las fotografías se mantienen en el almacenamiento local y no se copian a Supabase.

Supabase recibe una copia de estudiantes y registros cuando un supervisor autenticado usa **Sincronizar con Supabase** en el panel o ejecuta `python manage.py sync_supabase`. La sincronización es manual, de una sola dirección (SQLite → Supabase) y repetible: los identificadores locales permiten actualizar la copia sin duplicar filas. Si no hay conexión, los datos permanecen en SQLite y se puede reintentar luego.

## Configuración de Supabase

1. Crea un proyecto Supabase y ejecuta [`supabase/schema.sql`](supabase/schema.sql) en el SQL Editor.
2. Copia `.env.example` como `.env` en la carpeta raíz del proyecto y completa `SUPABASE_URL` y `SUPABASE_SECRET_KEY`. En la interfaz actual de Supabase usa la **Secret key** (`sb_secret_...`), no la Publishable key. El servidor también acepta `SUPABASE_SERVICE_ROLE_KEY` para proyectos que usan la clave heredada `service_role`. No incluyas ninguna clave secreta en JavaScript ni la publiques en el repositorio.

   El archivo `.env` se carga al iniciar Django y está excluido de Git.

3. Instala dependencias, inicializa la base local y crea el usuario supervisor:

   ```powershell
   python -m pip install -r requirements.txt
   python manage.py migrate
   python manage.py createsuperuser
   ```

4. Inicia la aplicación, inicia sesión en `/admin/login/`, carga el padrón desde el administrador y sincroniza desde el panel cuando haya conexión:

   ```powershell
   python manage.py runserver
   python manage.py sync_supabase
   ```

`sync_supabase` copia estudiantes y registros de `db.sqlite3` hacia Supabase. Si tu base de datos actual está en otro archivo, coloca ese archivo en la ruta configurada en `DATABASES['default']['NAME']` antes de sincronizar. La sincronización no crea el esquema remoto: ejecuta `supabase/schema.sql` primero.

## Sincronización automática cada hora (Windows)

Primero confirma que `python manage.py sync_supabase` termine correctamente. Después, en **Programador de tareas**:

1. Crea una tarea básica con un nombre como `IR-TA - Sincronizar Supabase`.
2. Elige el desencadenador **Diariamente** y, en sus opciones avanzadas, activa **Repetir la tarea cada: 1 hora** durante **1 día**.
3. Como acción selecciona **Iniciar un programa**. En **Programa o script**, indica la ruta de `python.exe` que usas para ejecutar Django. En **Agregar argumentos**, escribe `manage.py sync_supabase`. En **Iniciar en**, escribe `D:\ARDUINO CODE\IR-TA`.
4. Configura la tarea para ejecutarse con tu usuario y activa la opción de iniciar lo antes posible si se pierde una ejecución programada.

La computadora debe estar encendida y el usuario de Windows debe tener acceso al proyecto y a su `.env`. Si estuvo apagada o sin Internet, puedes ejecutar `python manage.py sync_supabase` manualmente al volver.

Los endpoints de búsqueda, registro, reportes, fotos y sincronización requieren sesión autenticada. Configura el servidor de producción para no publicar `MEDIA_ROOT`; las fotografías se entregan por una ruta protegida. El esquema de Supabase activa RLS, no concede acceso a `anon` ni a `authenticated`; la Secret key del servidor tiene privilegios elevados y no debe exponerse.

## Trazabilidad de las semanas 12–14

- **Semana 12:** registro de ingreso, verificación visual, asistencia/tardanza/falta y consulta de métricas/reportes; se bloquean registros repetidos durante el día.
- **Semana 13:** la puerta conserva la búsqueda seguida de una sola confirmación; también se muestran filtros y resultados de reportes.
- **Semana 14:** la puerta cubre CU01–CU03; el panel incluye CU06 (reporte/exportación) y CU08 (métricas).

La interfaz muestra estas referencias junto a las funciones correspondientes. Los términos técnicos principales cuentan con ayudas emergentes accesibles mediante teclado.
