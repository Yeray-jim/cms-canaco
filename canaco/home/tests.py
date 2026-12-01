import json
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Categoria, Comentario, Publicacion
from .views import guardar_archivo


class GoogleAnalyticsTests(TestCase):
    @override_settings(GOOGLE_ANALYTICS_ID='G-TEST123456')
    def test_script_se_incluye_cuando_hay_id(self):
        response = self.client.get(reverse('home:index'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'G-TEST123456')
        self.assertContains(response, 'googletagmanager.com/gtag/js')

    @override_settings(GOOGLE_ANALYTICS_ID='')
    def test_script_no_se_incluye_sin_id(self):
        response = self.client.get(reverse('home:index'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'googletagmanager.com/gtag/js')


class ComentarioAjaxTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(
            username='lector',
            password='clave12345',
        )
        self.publicacion = Publicacion.objects.create(
            titulo='Noticia de prueba',
            resumen='Resumen',
            contenido='Contenido',
            estado=Publicacion.ESTADO_PUBLICADO,
        )
        self.url = reverse(
            'home:crear_comentario_ajax',
            args=[self.publicacion.pk],
        )

    def publicar(self, contenido):
        return self.client.post(
            self.url,
            data=json.dumps({'contenido': contenido}),
            content_type='application/json',
            headers={'X-Requested-With': 'XMLHttpRequest'},
        )

    def test_requiere_autenticacion(self):
        response = self.publicar('Comentario de prueba')

        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()['ok'])
        self.assertEqual(Comentario.objects.count(), 0)

    def test_rechaza_contenido_vacio(self):
        self.client.force_login(self.usuario)

        response = self.publicar('   ')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()['ok'])
        self.assertEqual(Comentario.objects.count(), 0)

    def test_rechaza_json_invalido(self):
        self.client.force_login(self.usuario)

        response = self.client.post(
            self.url,
            data='{contenido',
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Comentario.objects.count(), 0)

    def test_crea_comentario_pendiente(self):
        self.client.force_login(self.usuario)

        response = self.publicar('Muy buena noticia')
        datos = response.json()

        self.assertEqual(response.status_code, 201)
        self.assertTrue(datos['ok'])
        self.assertEqual(datos['comentario']['contenido'], 'Muy buena noticia')
        self.assertEqual(datos['comentario']['usuario'], 'lector')

        comentario = Comentario.objects.get()
        self.assertEqual(comentario.estado, Comentario.ESTADO_PENDIENTE)
        self.assertEqual(comentario.publicacion, self.publicacion)
        self.assertEqual(comentario.user, self.usuario)

    def test_rechaza_metodo_get(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

    def test_envio_con_csrf_de_la_pagina(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuario)

        detalle = cliente.get(
            reverse('home:noticia_detalle', args=[self.publicacion.pk])
        )
        token = detalle.cookies['csrftoken'].value

        response = cliente.post(
            self.url,
            data=json.dumps({'contenido': 'Comentario con CSRF'}),
            content_type='application/json',
            headers={'X-CSRFToken': token},
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()['ok'])


class CategoriaAjaxTests(TestCase):
    def setUp(self):
        self.categoria = Categoria.objects.create(nombre='Tecnología')
        self.otra_categoria = Categoria.objects.create(nombre='Deportes')
        self.publicada = Publicacion.objects.create(
            titulo='Noticia publicada',
            resumen='Resumen',
            contenido='Contenido',
            categoria=self.categoria,
            estado=Publicacion.ESTADO_PUBLICADO,
        )
        Publicacion.objects.create(
            titulo='Noticia oculta',
            resumen='Resumen',
            contenido='Contenido',
            categoria=self.categoria,
            estado=Publicacion.ESTADO_BORRADOR,
        )
        self.url = reverse('home:categoria_detalle', args=[self.categoria.pk])

    def test_ajax_devuelve_solo_lista_de_noticias(self):
        response = self.client.get(
            self.url,
            headers={'X-Requested-With': 'XMLHttpRequest'},
        )
        datos = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn('Noticia publicada', datos['html'])
        self.assertNotIn('Noticia oculta', datos['html'])
        self.assertEqual(datos['titulo'], 'Categoría: Tecnología')
        self.assertEqual(datos['categoria_id'], self.categoria.pk)

    def test_ajax_categoria_inexistente_devuelve_404_json(self):
        url = reverse('home:categoria_detalle', args=[999999])

        response = self.client.get(
            url,
            headers={'X-Requested-With': 'XMLHttpRequest'},
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn('error', response.json())

    def test_peticion_normal_mantiene_pagina_completa(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'home/categoria.html')
        self.assertTemplateUsed(response, 'home/includes/lista_noticias.html')
        self.assertContains(response, 'Noticia publicada')
        self.assertContains(response, 'id="lista-noticias"')


class CrearPublicacionTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username='editor',
            password='clave12345',
            is_staff=True,
        )
        self.client.force_login(self.staff)

    def test_formulario_crear_no_muestra_etiqueta_literal(self):
        response = self.client.get(reverse('home:crear_publicacion'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '{{')
        self.assertNotContains(response, '}}')

    def test_formulario_editar_precarga_el_titulo(self):
        publicacion = Publicacion.objects.create(
            titulo='Noticia de prueba',
            resumen='Resumen',
            contenido='Contenido',
            autor=self.staff,
        )

        response = self.client.get(
            reverse('home:editar_publicacion', args=[publicacion.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="Noticia de prueba"')
        self.assertNotContains(response, '{{')


class WelcomeCardTests(TestCase):
    def test_inicio_muestra_card_de_bienvenida(self):
        response = self.client.get(reverse('home:index'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="welcome-card"')
        self.assertContains(response, '¡Bienvenido a Canaco!')
        self.assertContains(response, 'js/welcome.js')

    def test_otras_paginas_no_muestran_la_card(self):
        response = self.client.get(reverse('home:categoria'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="welcome-card"')
        self.assertNotContains(response, 'js/welcome.js')


class MediaServingTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user(
            username='lector',
            password='clave12345',
        )

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
    def test_archivo_subido_se_sirve_con_debug_false(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                archivo = guardar_archivo(
                    SimpleUploadedFile(
                        'foto.png',
                        b'contenido',
                        content_type='image/png',
                    ),
                    self.usuario,
                )

                self.assertEqual(archivo.display_url, '/media/uploads/foto.png')

                response = self.client.get(archivo.display_url)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    b''.join(response.streaming_content),
                    b'contenido',
                )
