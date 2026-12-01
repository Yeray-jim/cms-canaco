# CMS Canaco — Blog de noticias con Django

Proyecto de un sitio de noticias desarrollado para los laboratorios 11, 12 y 13 de la materia de Desarrollo Web (TecNM), ampliado con Google Analytics 4 e interacciones AJAX. Incluye un frontend público, un panel de administración para operadores y despliegue en Azure App Service.

## Características

- **CRUD de noticias**: crear, editar, publicar/ocultar y eliminar publicaciones, con portada y galería de imágenes.
- **CRUD de categorías**: agregar, editar y eliminar categorías.
- **Gestión de comentarios**: los visitantes envían comentarios que quedan pendientes hasta que un operador los aprueba o bloquea.
- **Vistas públicas**: index con slider y noticias recientes, listado filtrable por categoría y detalle de noticia con galería, visitas y comentarios aprobados.
- **Panel de operadores**: perfiles, usuarios, cambio de contraseña y administración de noticias/comentarios/categorías (acceso restringido a `is_staff` o `is_superuser`).
- **Context processors**: categorías y noticias recientes inyectadas globalmente en todas las plantillas (footer y header).
- **Google Analytics 4**: script `gtag.js` inyectado solo cuando se define `GOOGLE_ANALYTICS_ID`; registra eventos de comentarios enviados y filtros de categoría.
- **AJAX**: envío de comentarios y filtrado de noticias por categoría sin recargar la página, con navegación normal como fallback si JavaScript no está disponible.
- **Card de bienvenida**: aparece en el inicio la primera vez que se visita el sitio y recuerda el cierre en `localStorage`.
- **Interfaz**: tema Untree/Bootstrap personalizado (paleta "editorial clásico": azul marino con acento rojo), botones redondeados y estados de foco accesibles.

## Stack técnico

- Python 3.13, Django 6.1.1
- MySQL/MariaDB (local: MariaDB en Docker; producción: Azure Database for MySQL Flexible Server)
- PyMySQL + django-mysql, Gunicorn, WhiteNoise
- Bootstrap 5 + CSS propio (`static/css/custom.css`) y AJAX nativo con `fetch` (`static/js/ajax.js`)

## Estructura

```
canaco/                     # proyecto Django (manage.py está aquí)
├── canaco/                 # paquete del proyecto (settings.py, urls.py, wsgi.py)
├── home/                   # aplicación principal
│   ├── models.py           # Categoria, Archivo, Perfil, Publicacion, GaleriaPublicacion, Comentario
│   ├── views.py            # vistas públicas y CRUD
│   ├── urls.py             # rutas
│   ├── context_processors.py
│   ├── signals.py          # crea un Perfil al crear un User
│   ├── tests.py            # pruebas de GA y endpoints AJAX
│   ├── migrations/
│   ├── static/             # CSS/JS/imágenes (en canaco/static); ajax.js y welcome.js
│   └── templates/          # plantillas (home/, home/includes/ y partials/)
├── docker/compose.yaml     # MariaDB local
├── requirements.txt
└── startup.sh              # comando de arranque en Azure
requirements.txt            # mismo listado, en la raíz del repo
promp.md                    # especificación de los laboratorios 11-13
```

## Ejecutar en local

1. Levantar la base de datos:

   ```bash
   docker compose -f canaco/docker/compose.yaml up -d
   ```

2. Crear/activar el entorno virtual e instalar dependencias:

   ```bash
   python3 -m venv canaco.venv
   source canaco.venv/bin/activate
   pip install -r requirements.txt
   ```

3. Aplicar migraciones y arrancar:

   ```bash
   cd canaco
   python manage.py migrate
   python manage.py runserver
   ```

4. (Opcional) Habilitar Google Analytics 4 en local:

   ```bash
   export GOOGLE_ANALYTICS_ID=G-XXXXXXXXXX
   ```

   Si la variable no está definida o está vacía, no se carga ningún script externo de Analytics.

5. Crear un administrador:

   ```bash
   python manage.py createsuperuser
   # o: python manage.py changepassword <usuario>
   ```

El sitio queda en `http://127.0.0.1:8000/`. Las cookies de sesión/CSRF se marcan como `Secure` solo cuando `DJANGO_DEBUG=False`, para que el login y el AJAX funcionen por HTTP en desarrollo.

## Despliegue en Azure

El repo tiene un flujo de **GitHub Actions** (`.github/workflows/azure-webapps-python.yml`) que despliega manualmente (*workflow_dispatch*) la carpeta `canaco/` en el App Service `canaco-noticias`. Requiere el secreto `AZURE_WEBAPP_PUBLISH_PROFILE`.

1. Crear **Azure Database for MySQL Flexible Server** (MySQL 8.4; Django 6.1 no funciona con 8.0) y la base de datos `canaco_db`. En *Networking*, activar *Allow access from Azure services*.
2. Crear **App Service** en Linux con **Python 3.13** en la región `chilecentral` (plan F1 desplegado; el crédito Azure for Students restringe regiones y la cuota F1 puede agotarse).
3. En *Deployment Center* → GitHub → `Yeray-jim/cms-canaco`, rama `main`, GitHub Actions. Guardar el *publish profile* como secreto `AZURE_WEBAPP_PUBLISH_PROFILE`.
4. Configurar los *App settings*:

   | Variable | Ejemplo |
   |---|---|
   | `DB_HOST` | `servidor.mysql.database.azure.com` |
   | `DB_NAME` | `canaco_db` |
   | `DB_USER` | `canacoadmin` |
   | `DB_PASSWORD` | `<contraseña>` |
   | `DJANGO_SECRET_KEY` | `<clave larga y aleatoria>` |
   | `DJANGO_DEBUG` | `False` |
   | `DJANGO_SUPERUSER_USERNAME` | `admin` |
    | `DJANGO_SUPERUSER_PASSWORD` | `<contraseña>` |
    | `GOOGLE_ANALYTICS_ID` | `G-XXXXXXXXXX` (opcional) |
    | `SCM_DO_BUILD_DURING_DEPLOYMENT` | `1` |

5. En *Startup Command*: `bash startup.sh`. Este script aplica migraciones, recolecta estáticos, crea el directorio de uploads, crea el superusuario si no existe y lanza Gunicorn.
6. Reiniciar el servicio. La URL pública será `https://canaco-noticias.azurewebsites.net`.

Las imágenes subidas se guardan en `/home/data/media` en Azure (fuera de `wwwroot`, por lo que sobreviven a los redespliegues) y se sirven mediante `/media/` incluso con `DEBUG=False`. En local se usa `canaco/media/`. Para una solución multi-instancia o con CDN, el siguiente paso sería Azure Blob Storage.

Si cambias el nombre del App Service, actualiza `app-name` en el workflow. Los errores se revisan en *Log stream* del App Service.

## Verificación

```bash
cd canaco
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput --dry-run
python manage.py test
node --check static/js/welcome.js
```

Las pruebas cubren el snippet de GA4, el alta de comentarios por AJAX (autenticación, validación y estado pendiente), el filtro de categorías por AJAX (HTML parcial, 404 JSON y página completa sin AJAX), el formulario de publicaciones (sin etiquetas literales y con título precargado), el serving de `/media/` con `DEBUG=False` y la card de bienvenida (solo en el inicio).

Para comprobar el comportamiento en el navegador: iniciar sesión, enviar un comentario en una noticia y cambiar la categoría en `/categoria/`; ninguna acción debe recargar la página. En una ventana de incógnito, la card de bienvenida debe aparecer en `/`, ocultarse al pulsar la X y no reaparecer tras recargar. En producción, configurar `GOOGLE_ANALYTICS_ID` y revisar los eventos `comentario_enviado` y `filtro_categoria` en GA4.
