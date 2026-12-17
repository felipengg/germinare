# main/views_admin.py
from django.views.generic import ListView, CreateView, UpdateView
from django.urls import reverse_lazy
from django.contrib import messages
from django.http import HttpResponseForbidden
from .models import Persona, Rol
from django import forms
from django.shortcuts import render, redirect
from django.core.paginator import Paginator
from .forms import UsuarioCreateForm, UsuarioUpdateForm
from django.shortcuts import get_object_or_404


# --- Vistas ---
def admin_usuario_list(request):
    """Listado de usuarios (solo para Administrador)."""
    # 1) Sesión
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    # 2) Traer persona activa
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 3) Chequeo de admin (inline, sin helpers externos)
    if not persona.es_admin():
        return HttpResponseForbidden("No tenés permisos para ver esta página.")

    q = request.GET.get('q', '')
    qs = Persona.listar_personas(q)  # 👈 así de simple

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    # 6) Render (paso 'paciente' para que el sidebar muestre la sección Admin)
    context = {
        'usuarios': page_obj,   # tu template puede iterar sobre 'usuarios'
        'page_obj': page_obj,   # y si usás paginación en el template, tenés esto también
        'paginator': paginator,
        'q': q,
        'paciente': persona,
    }
    return render(request, 'main_admin/usuario_lista.html', context)


def admin_usuario_create(request):
    """Alta de usuario (solo para Administrador)."""
    # 1) Sesión
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    # 2) Traer persona activa
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 3) Chequeo de admin
    if not persona.es_admin():
        return HttpResponseForbidden("No tenés permisos para ver esta página.")

    # 4) Form
    form = UsuarioCreateForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            form.save()  # el save() de Persona ya hashea password
            messages.success(request, "Usuario creado correctamente.")
            return redirect('main:admin_usuario_list')
        else:
            messages.error(request, "Revisá los errores del formulario.")

    # 5) Render
    return render(request, 'main_admin/usuario_form.html', {
        'form': form,
        'paciente': persona,  # para que sidebar muestre Administración
    })

def admin_usuario_update(request, pk: int):
    """Edición de usuario (solo para Administrador)."""
    # 1) Sesión
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    # 2) Traer persona activa
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 3) Chequeo de admin
    if not persona.es_admin():
        return HttpResponseForbidden("No tenés permisos para ver esta página.")

    # 4) Obtener usuario a editar + form
    obj = get_object_or_404(Persona, pk=pk)
    form = UsuarioUpdateForm(request.POST or None, instance=obj)

    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Usuario actualizado correctamente.")
            return redirect('main:admin_usuario_list')
        else:
            messages.error(request, "Revisá los errores del formulario.")

    # 5) Render
    return render(request, 'main_admin/usuario_form.html', {
        'form': form,
        'paciente': persona,   # para que el sidebar muestre Administración
        'object': obj,         # para que el template muestre "Editar Usuario"
    })