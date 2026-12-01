from functools import wraps
import json
import os

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import F
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils.formats import date_format
from django.views.decorators.http import require_POST

from .models import Archivo, Categoria, Comentario, GaleriaPublicacion, Perfil, Publicacion


def es_operador(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def operador_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('home:login')
        if not es_operador(request.user):
            messages.error(request, 'No tienes permisos para realizar esta acción.')
            return redirect('home:index')
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def guardar_archivo(archivo, user):
    return Archivo.objects.create(
        nombre=archivo.name,
        nombre_temporal=archivo.name,
        ruta=archivo,
        tipo=getattr(archivo, 'content_type', '') or '',
        tamano=archivo.size,
        fk_user=user if user.is_authenticated else None,
    )

def index(request):
    publicaciones = Publicacion.objects.filter(
        estado=Publicacion.ESTADO_PUBLICADO,
    ).select_related('categoria', 'autor', 'imagen_portada').order_by('-createdat')

    return render(request, 'home/index.html', {
        'slider': publicaciones[:3],
        'publicaciones': publicaciones[:3],
    })

def base(request):
    return render(request, 'home/base.html')

def categoria(request, pk=None):
    es_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    categorias = Categoria.objects.all().order_by('nombre')
    categoria_actual = None

    if pk:
        try:
            categoria_actual = Categoria.objects.get(pk=pk)
        except Categoria.DoesNotExist:
            if es_ajax:
                return JsonResponse({'error': 'Categoría no encontrada.'}, status=404)
            raise Http404('Categoría no encontrada')

    publicaciones = Publicacion.objects.filter(
        estado=Publicacion.ESTADO_PUBLICADO
    ).select_related('categoria', 'autor', 'imagen_portada')

    if categoria_actual:
        publicaciones = publicaciones.filter(categoria=categoria_actual)

    publicaciones = publicaciones.order_by('-createdat')

    if es_ajax:
        return JsonResponse({
            'html': render_to_string(
                'home/includes/lista_noticias.html',
                {'publicaciones': publicaciones},
                request=request,
            ),
            'titulo': (
                f'Categoría: {categoria_actual.nombre}'
                if categoria_actual else 'Todas las noticias'
            ),
            'categoria_id': categoria_actual.pk if categoria_actual else None,
        })

    return render(request, 'home/categoria.html', {
        'categorias': categorias,
        'categoria_actual': categoria_actual,
        'publicaciones': publicaciones,
    })

def contactanos(request):
    return render(request, 'home/contactanos.html')

@operador_required
def crear_publicacion(request):
    categorias = Categoria.objects.all().order_by('nombre')
    if request.method == 'POST':
        publicacion = Publicacion.objects.create(
            titulo=request.POST.get('titulo', '').strip(),
            resumen=request.POST.get('resumen', '').strip(),
            contenido=request.POST.get('contenido', '').strip(),
            categoria_id=request.POST.get('categoria') or None,
            estado=request.POST.get('estado') or Publicacion.ESTADO_BORRADOR,
            autor=request.user,
        )
        portada = request.FILES.get('imagen_portada')
        if portada:
            publicacion.imagen_portada = guardar_archivo(portada, request.user)
            publicacion.save()
        for imagen in request.FILES.getlist('galeria'):
            GaleriaPublicacion.objects.create(
                publicacion=publicacion,
                archivo=guardar_archivo(imagen, request.user)
            )
        messages.success(request, 'Publicación creada correctamente.')
        return redirect('home:crud_noticias')
    return render(request, 'home/crear_publicacion.html', {'categorias': categorias})

def crud_cambiar_contrasena(request):
    if request.method == 'POST': 
        actual = request.POST.get('actual') 
        nueva = request.POST.get('nueva') 
        confirmar = request.POST.get('confirmar') 

        user = request.user 

        if not user.check_password(actual): 
            messages.error(request, 'La contraseña actual es incorrecta.') 
            return redirect('home:crud_cambiar_contrasena') 

        if nueva != confirmar: 
            messages.error(request, 'Las nuevas contraseñas no coinciden.') 
            return redirect('home:crud_cambiar_contrasena') 

        user.set_password(nueva) 
        user.save() 
        update_session_auth_hash(request, user) 

        messages.success(request, 'Contraseña actualizada correctamente.') 
        return redirect('home:crud_cambiar_contrasena') 

    return render(request, 'home/crud_cambiar_contraseña.html') 


@operador_required
def crud_categorias(request):
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        if nombre:
            Categoria.objects.create(nombre=nombre, fk_user=request.user)
            messages.success(request, 'Categoría agregada correctamente.')
            return redirect('home:crud_categorias')
    categorias = Categoria.objects.all().order_by('-createdat')
    return render(request, 'home/crud_categorias.html', {'categorias': categorias})


@operador_required
def editar_categoria(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()
        if nombre:
            categoria.nombre = nombre
            categoria.save()
            messages.success(request, 'Categoría actualizada correctamente.')
            return redirect('home:crud_categorias')
    return render(request, 'home/editar_categoria.html', {'categoria': categoria})


@operador_required
def eliminar_categoria(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == 'POST':
        categoria.delete()
        messages.success(request, 'Categoría eliminada correctamente.')
    return redirect('home:crud_categorias')

@operador_required
def crud_comentarios(request):
    comentarios = Comentario.objects.select_related('publicacion', 'user').order_by('-createdat')
    return render(request, 'home/crud_comentarios.html', {'comentarios': comentarios})


@operador_required
def aprobar_comentario(request, pk):
    comentario = get_object_or_404(Comentario, pk=pk)
    comentario.estado = Comentario.ESTADO_APROBADO
    comentario.save()
    return redirect('home:crud_comentarios')


@operador_required
def bloquear_comentario(request, pk):
    comentario = get_object_or_404(Comentario, pk=pk)
    comentario.estado = Comentario.ESTADO_BLOQUEADO
    comentario.save()
    return redirect('home:crud_comentarios')


@operador_required
def eliminar_comentario(request, pk):
    comentario = get_object_or_404(Comentario, pk=pk)
    if request.method == 'POST':
        comentario.delete()
    return redirect('home:crud_comentarios')

@operador_required
def crud_noticias(request):
    publicaciones = Publicacion.objects.select_related('categoria', 'autor').order_by('-createdat')
    return render(request, 'home/crud_noticias.html', {'publicaciones': publicaciones})


@operador_required
def editar_publicacion(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk)
    categorias = Categoria.objects.all().order_by('nombre')
    if request.method == 'POST':
        publicacion.titulo = request.POST.get('titulo', '').strip()
        publicacion.resumen = request.POST.get('resumen', '').strip()
        publicacion.contenido = request.POST.get('contenido', '').strip()
        publicacion.categoria_id = request.POST.get('categoria') or None
        publicacion.estado = request.POST.get('estado') or Publicacion.ESTADO_BORRADOR

        portada = request.FILES.get('imagen_portada')
        if portada:
            publicacion.imagen_portada = guardar_archivo(portada, request.user)
        publicacion.save()

        for imagen in request.FILES.getlist('galeria'):
            GaleriaPublicacion.objects.create(
                publicacion=publicacion,
                archivo=guardar_archivo(imagen, request.user)
            )
        messages.success(request, 'Publicación actualizada correctamente.')
        return redirect('home:crud_noticias')
    return render(request, 'home/crear_publicacion.html', {
        'categorias': categorias,
        'publicacion': publicacion,
    })


@operador_required
def publicar_publicacion(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk)
    publicacion.estado = Publicacion.ESTADO_PUBLICADO if publicacion.estado != Publicacion.ESTADO_PUBLICADO else Publicacion.ESTADO_BORRADOR
    publicacion.save()
    return redirect('home:crud_noticias')


@operador_required
def eliminar_publicacion(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk)
    if request.method == 'POST':
        publicacion.delete()
        messages.success(request, 'Publicación eliminada correctamente.')
    return redirect('home:crud_noticias')

@login_required
def crud_perfil(request):
    user = request.user 
    perfil, _ = Perfil.objects.get_or_create(user=user) 

    if request.method == 'POST': 
        username = request.POST.get('username', '').strip() 
        email = request.POST.get('email', '').strip() 
        first_name = request.POST.get('first_name', '').strip() 
        apellido_paterno = request.POST.get('apellido_paterno', '').strip() 
        apellido_materno = request.POST.get('apellido_materno', '').strip() 
        foto = request.FILES.get('foto') 

        if not username: 
            messages.error(request, 'El usuario es obligatorio.') 
            return redirect('home:crud_perfil') 
        if User.objects.filter(username=username).exclude(pk=user.pk).exists(): 
            messages.error(request, 'Ese nombre de usuario ya está en uso.') 
            return redirect('home:crud_perfil') 

        user.username = username 
        if email: 
            user.email = email 
        user.first_name = first_name 
        user.last_name = ' '.join(filter(None, [apellido_paterno, apellido_materno])) 
        user.save() 

        perfil.apellido_paterno = apellido_paterno 
        perfil.apellido_materno = apellido_materno 

        if foto: 
            if perfil.foto_perfil: 
                archivo_anterior = perfil.foto_perfil 
                if archivo_anterior.ruta and hasattr(archivo_anterior.ruta, 'path') and os.path.exists(archivo_anterior.ruta.path): 
                    os.remove(archivo_anterior.ruta.path) 
                archivo_anterior.delete() 

            perfil.foto_perfil = guardar_archivo(foto, user) 

        perfil.save()  
        messages.success(request, 'Perfil actualizado correctamente.') 
        return redirect('home:perfil') 

    return render(request, 'home/crud_perfil.html', {'perfil_usuario': perfil}) 


def crud_usuarios(request):
    for usuario in User.objects.all(): 
        Perfil.objects.get_or_create(user=usuario) 
    usuarios = User.objects.select_related('perfil').order_by('date_joined') 
    return render(request, 'home/crud_usuarios.html', {'usuarios': usuarios}) 

def crear_usuario(request): 
    if request.method == 'POST': 
        username = request.POST.get('username', '').strip() 
        email = request.POST.get('email', '').strip() 
        first_name = request.POST.get('first_name', '').strip() 
        apellido_paterno = request.POST.get('apellido_paterno', '').strip() 
        apellido_materno = request.POST.get('apellido_materno', '').strip() 
        password1 = request.POST.get('password1', '') 
        password2 = request.POST.get('password2', '') 

        if not username or not password1: 
            messages.error(request, 'Usuario y contraseña son obligatorios.') 
            return redirect('home:crear_usuario') 
        if password1 != password2: 
            messages.error(request, 'Las contraseñas no coinciden.') 
            return redirect('home:crear_usuario') 
        if User.objects.filter(username=username).exists(): 
            messages.error(request, 'El usuario ya existe.') 
            return redirect('home:crear_usuario') 

        user = User.objects.create_user(username=username, email=email, password=password1) 
        user.first_name = first_name 
        user.last_name = ' '.join(filter(None, [apellido_paterno, apellido_materno])) 
        rol = request.POST.get('rol') 
        user.is_staff = rol in ['editor', 'administrador'] 
        user.is_superuser = rol == 'administrador' 
        user.save() 
        perfil, _ = Perfil.objects.get_or_create(user=user) 
        perfil.apellido_paterno = apellido_paterno 
        perfil.apellido_materno = apellido_materno 
        perfil.save() 
        messages.success(request, 'Usuario creado correctamente.') 
        return redirect('home:crud_usuarios') 

    return render(request, 'home/crear_usuario.html')



def editar_categorias(request):
    return render(request, 'home/editar_categorias.html')

def login(request):
    return render(request, 'home/login.html')

def noticia(request, pk=None):
    if pk and es_operador(request.user):
        qs = Publicacion.objects.all()
    else:
        qs = Publicacion.objects.filter(estado=Publicacion.ESTADO_PUBLICADO)

    qs = qs.select_related('categoria', 'autor', 'imagen_portada')
    publicacion = get_object_or_404(qs, pk=pk) if pk else qs.order_by('-createdat').first()

    if not publicacion:
        messages.info(request, 'Todavía no hay noticias publicadas.')
        return redirect('home:index')

    Publicacion.objects.filter(pk=publicacion.pk).update(visitas=F('visitas') + 1)
    publicacion.refresh_from_db()

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Debes iniciar sesión para comentar.')
            return redirect('home:login')

        contenido = request.POST.get('contenido', '').strip()
        if contenido:
            Comentario.objects.create(
                publicacion=publicacion,
                user=request.user,
                contenido=contenido
            )
            messages.success(request, 'Comentario enviado. Será visible cuando lo apruebe el administrador.')
            return redirect('home:noticia_detalle', pk=publicacion.pk)

    recientes = Publicacion.objects.filter(
        estado=Publicacion.ESTADO_PUBLICADO
    ).exclude(pk=publicacion.pk).order_by('-createdat')[:4]

    comentarios = publicacion.comentarios.filter(
        estado=Comentario.ESTADO_APROBADO
    ).select_related('user').order_by('-createdat')

    categorias = Categoria.objects.all().order_by('nombre')

    return render(request, 'home/noticia.html', {
        'publicacion': publicacion,
        'recientes': recientes,
        'comentarios': comentarios,
        'categorias': categorias,
    })


@require_POST
def crear_comentario_ajax(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({
            'ok': False,
            'error': 'Debes iniciar sesión para comentar.',
        }, status=401)

    contenido = ''
    if request.content_type == 'application/json':
        try:
            datos = json.loads(request.body or b'{}')
        except ValueError:
            return JsonResponse({
                'ok': False,
                'error': 'Petición JSON inválida.',
            }, status=400)
        if not isinstance(datos, dict):
            return JsonResponse({
                'ok': False,
                'error': 'Petición JSON inválida.',
            }, status=400)
        contenido = datos.get('contenido', '')
    else:
        contenido = request.POST.get('contenido', '')

    contenido = contenido.strip() if isinstance(contenido, str) else ''
    if not contenido:
        return JsonResponse({
            'ok': False,
            'error': 'Escribe un comentario antes de enviarlo.',
        }, status=400)

    if es_operador(request.user):
        publicaciones = Publicacion.objects.all()
    else:
        publicaciones = Publicacion.objects.filter(estado=Publicacion.ESTADO_PUBLICADO)
    publicacion = get_object_or_404(publicaciones, pk=pk)

    comentario = Comentario.objects.create(
        publicacion=publicacion,
        user=request.user,
        contenido=contenido,
    )

    return JsonResponse({
        'ok': True,
        'mensaje': 'Comentario enviado. Será visible cuando lo apruebe el administrador.',
        'comentario': {
            'id': comentario.pk,
            'usuario': request.user.username,
            'contenido': comentario.contenido,
            'fecha': date_format(comentario.createdat, 'd M Y H:i'),
            'estado': comentario.get_estado_display(),
        },
    }, status=201)


@login_required
def perfil(request):
    perfil_usuario, _ = Perfil.objects.get_or_create(user=request.user)
    return render(request, 'home/perfil.html', {'perfil_usuario': perfil_usuario})

def sign_up(request):
    if request.method == 'POST': 
        username = request.POST.get('username', '').strip() 
        email = request.POST.get('email', '').strip() 
        first_name = request.POST.get('first_name', '').strip() 
        apellido_paterno = request.POST.get('apellido_paterno', '').strip() 
        apellido_materno = request.POST.get('apellido_materno', '').strip() 
        password1 = request.POST.get('password1', '') 
        password2 = request.POST.get('password2', '') 

        if password1 != password2: 
            messages.error(request, 'Las contraseñas no coinciden.') 
            return redirect('home:sign_up') 

        if User.objects.filter(username=username).exists(): 
            messages.error(request, 'El nombre de usuario ya está en uso.') 
            return redirect('home:sign_up') 

        if User.objects.filter(email=email).exists(): 
            messages.error(request, 'El correo electrónico ya está registrado.') 
            return redirect('home:sign_up') 

        user = User.objects.create_user(username=username, email=email, password=password1) 
        user.first_name = first_name 
        user.last_name = ' '.join(filter(None, [apellido_paterno, apellido_materno])) 
        user.save() 
        perfil, _ = Perfil.objects.get_or_create(user=user) 
        perfil.apellido_paterno = apellido_paterno 
        perfil.apellido_materno = apellido_materno 
        perfil.save() 
        messages.success(request, 'Tu cuenta ha sido creada con éxito. Ahora puedes iniciar sesión.') 
        return redirect('home:login') 

    return render(request, 'home/sign_up.html') 
