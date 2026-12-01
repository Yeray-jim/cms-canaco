(function () {
  'use strict';

  function registrarEvento(nombre, parametros) {
    if (typeof window.gtag === 'function') {
      window.gtag('event', nombre, parametros);
    }
  }

  function mostrarMensaje(contenedor, texto, tipo) {
    if (!contenedor) return;
    contenedor.textContent = texto || '';
    contenedor.className = texto ? 'alert alert-' + tipo + ' py-2 px-3 mt-3 mb-0' : '';
  }

  function agregarComentario(lista, comentario) {
    if (!lista || !comentario) return;

    var sinComentarios = lista.querySelector('[data-sin-comentarios]');
    if (sinComentarios) sinComentarios.remove();

    var item = document.createElement('div');
    item.className = 'border-bottom pb-3 mb-3';

    var autor = document.createElement('strong');
    autor.textContent = comentario.usuario || '';

    var fecha = document.createElement('span');
    fecha.className = 'text-muted ms-2';
    fecha.textContent = comentario.fecha || '';

    var estado = document.createElement('span');
    estado.className = 'badge bg-warning text-dark ms-2';
    estado.textContent = comentario.estado || 'Pendiente';

    var contenido = document.createElement('p');
    contenido.className = 'mb-0';
    contenido.textContent = comentario.contenido || '';

    item.append(autor, fecha, estado, contenido);
    lista.prepend(item);
  }

  function initComentarios() {
    var form = document.querySelector('[data-ajax-comentario]');
    if (!form || typeof window.fetch !== 'function') return;

    var textarea = form.querySelector('textarea[name="contenido"]');
    var boton = form.querySelector('button[type="submit"]');
    var mensaje = document.getElementById('mensaje-comentario');
    var lista = document.getElementById('lista-comentarios');
    var token = form.querySelector('input[name="csrfmiddlewaretoken"]');

    form.addEventListener('submit', async function (evento) {
      evento.preventDefault();

      var contenido = textarea ? textarea.value.trim() : '';
      if (!contenido) {
        mostrarMensaje(mensaje, 'Escribe un comentario antes de enviarlo.', 'warning');
        return;
      }

      if (boton) boton.disabled = true;

      try {
        var respuesta = await fetch(form.dataset.ajaxUrl, {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': token ? token.value : '',
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: JSON.stringify({ contenido: contenido }),
        });
        var datos = await respuesta.json().catch(function () { return {}; });

        if (!respuesta.ok || !datos.ok) {
          throw new Error(datos.error || 'No se pudo enviar el comentario.');
        }

        if (textarea) textarea.value = '';
        mostrarMensaje(mensaje, datos.mensaje, 'success');
        agregarComentario(lista, datos.comentario);
        registrarEvento('comentario_enviado', {
          publicacion_id: Number(form.dataset.publicacionId) || null,
        });
      } catch (error) {
        mostrarMensaje(
          mensaje,
          error.message || 'No se pudo enviar el comentario.',
          'danger'
        );
      } finally {
        if (boton) boton.disabled = false;
      }
    });
  }

  function initCategorias() {
    var select = document.querySelector('[data-ajax-categorias]');
    if (!select || typeof window.fetch !== 'function') return;

    select.onchange = null;

    var lista = document.getElementById('lista-noticias');
    var titulo = document.getElementById('titulo-categorias');
    var cargando = false;

    select.addEventListener('change', async function () {
      var url = select.value;
      if (!url || cargando) return;

      cargando = true;

      try {
        var respuesta = await fetch(url, {
          credentials: 'same-origin',
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
        });
        if (!respuesta.ok) {
          throw new Error('No se pudieron cargar las noticias.');
        }

        var datos = await respuesta.json();
        if (lista) lista.innerHTML = datos.html || '';
        if (titulo) titulo.textContent = datos.titulo || '';
        window.history.pushState({ categoriaUrl: url }, '', url);

        registrarEvento('filtro_categoria', {
          categoria_id: datos.categoria_id || 'todas',
        });
      } catch (error) {
        window.alert(error.message || 'No se pudieron cargar las noticias.');
      } finally {
        cargando = false;
      }
    });

    window.addEventListener('popstate', function () {
      window.location.reload();
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initComentarios();
    initCategorias();
  });
})();
