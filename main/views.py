from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.hashers import check_password
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_http_methods
import json
from django.utils import timezone
from .forms import RegistroPacienteForm, LoginForm, PrimeraConsultaForm, ParejaForm, EstudiosOrdenForm, OvocitoEstadoForm
from .models import OrdenMedica, OrdenPagoRegistro, PagoEvento, Persona, PrimeraConsulta, Pareja, Revision, SeguimientoEmbrion, SegundaConsulta
from .services import TurnosAPIService, EstudiosAPIService, TerminosMedicosAPIService
from .models import Persona, PrimeraConsulta, Pareja, OvocitoHistorial
from .services import TurnosAPIService, EstudiosAPIService, TerminosMedicosAPIService, OvocitosAPIService, PagosAPIService, AvisosAPIService,GametosCompatibilidadAPIService 
from .forms import RegistroPacienteForm, LoginForm, CrearGrillaTurnosForm
from .models import Persona
from .services import TurnosAPIService
from django.forms import inlineformset_factory
from django.db import transaction
from .models import Tratamiento, Puncion, Ovocito
from .forms import PuncionForm, OvocitoForm
from datetime import datetime, timedelta


def index(request):
    # Verificar si hay una persona logueada
    persona_id = request.session.get('paciente_id')  # Mantener el nombre de la variable de sesión por compatibilidad
    persona = None
    if persona_id:
        try:
            persona = Persona.objects.get(id=persona_id, activo=True)
        except Persona.DoesNotExist:
            # Si la persona no existe o está inactiva, limpiar la sesión
            request.session.flush()
    
    return render(request, 'main/index.html', {'paciente': persona})


def login_paciente(request):
    """Vista para el login de usuarios (pacientes y médicos)"""
    # Si ya está logueado, redirigir al dashboard
    if request.session.get('paciente_id'):
        return redirect('main:dashboard')
    
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            
            try:
                persona = Persona.objects.get(mail=email, activo=True)
                # Verificar la contraseña
                if check_password(password, persona.password):
                    # Guardar el ID de la persona en la sesión
                    request.session['paciente_id'] = persona.id
                    messages.success(request, f'¡Bienvenido/a {persona.get_nombre_completo()}!')
                    return redirect('main:dashboard')
                else:
                    messages.error(request, 'Email o contraseña incorrectos.')
            except Persona.DoesNotExist:
                messages.error(request, 'Email o contraseña incorrectos.')
    else:
        form = LoginForm()
    
    
    return render(request, 'main/login.html', {'form': form})


def logout_paciente(request):
    """Vista para cerrar sesión"""
    from django.db import OperationalError
    import time
    
    # Intentar cerrar la sesión con reintentos en caso de database locked
    max_intentos = 3
    for intento in range(max_intentos):
        try:
            request.session.flush()
            messages.success(request, 'Sesión cerrada correctamente.')
            return redirect('main:index')
        except OperationalError as e:
            if 'database is locked' in str(e) and intento < max_intentos - 1:
                # Esperar un poco antes de reintentar
                time.sleep(0.5)
                continue
            else:
                # Si falla después de todos los intentos, solo limpiamos la sesión
                # sin eliminarla de la BD (será limpiada por el garbage collector)
                request.session.clear()
                request.session.modified = True
                messages.success(request, 'Sesión cerrada correctamente.')
                return redirect('main:index')


def dashboard(request):
    """Vista del panel del usuario (requiere estar logueado)"""
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        context = {'paciente': persona}
        
        # Si es paciente, agregar revisiones pendientes
        if persona.es_paciente():
            from .models import Revision
            revisiones_pendientes = Revision.objects.filter(
                paciente=persona,
                completada=False
            ).select_related('medico', 'tratamiento').order_by('fecha_revision')
            
            context['revisiones_pendientes'] = revisiones_pendientes
            context['tiene_revisiones'] = revisiones_pendientes.exists()
        
        return render(request, 'main/dashboard.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')


def mis_revisiones(request):
    """Vista para que el paciente vea sus revisiones programadas y saque turnos"""
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea paciente
        if not persona.es_paciente():
            messages.error(request, 'Solo los pacientes pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        from .models import Revision
        from .services import TurnosAPIService
        from datetime import datetime
        
        # Obtener revisiones pendientes y completadas
        revisiones_pendientes = Revision.objects.filter(
            paciente=persona,
            completada=False
        ).select_related('medico', 'tratamiento').order_by('fecha_revision')
        
        revisiones_completadas = Revision.objects.filter(
            paciente=persona,
            completada=True
        ).select_related('medico', 'tratamiento').order_by('-fecha_realizacion')
        
        # Obtener turnos del paciente desde la API
        turnos_service = TurnosAPIService()
        turnos_response = turnos_service.obtener_turnos_paciente(persona.id)
        
        turnos_paciente = []
        if turnos_response.get('success') and turnos_response.get('data'):
            turnos_paciente = turnos_response['data']
        
        # DEBUG: Imprimir turnos recibidos
        print(f"\n{'='*80}")
        print(f"DEBUG - Turnos del paciente {persona.id} ({persona.get_nombre_completo()}):")
        print(f"Total turnos recibidos: {len(turnos_paciente)}")
        for i, turno in enumerate(turnos_paciente):
            print(f"  Turno {i+1}: {turno}")
        print(f"{'='*80}\n")
        
        # Crear un diccionario de fechas con turnos para comparación rápida
        fechas_con_turno = {}
        for turno in turnos_paciente:
            if isinstance(turno, dict):
                # La API puede devolver 'fecha_turno' o 'fecha_hora'
                fecha_campo = turno.get('fecha_turno') or turno.get('fecha_hora')
                
                if fecha_campo:
                    try:
                        # Parsear la fecha del turno - intentar varios formatos
                        fecha_turno_str = fecha_campo
                        
                        # Si tiene formato ISO con T, separar
                        if 'T' in fecha_turno_str:
                            fecha_turno_str = fecha_turno_str.split('T')[0]
                        
                        # Si tiene formato con espacios, tomar solo la fecha
                        if ' ' in fecha_turno_str:
                            fecha_turno_str = fecha_turno_str.split(' ')[0]
                        
                        # Si tiene zona horaria +00:00, quitarla
                        if '+' in fecha_turno_str:
                            fecha_turno_str = fecha_turno_str.split('+')[0]
                        
                        fecha_turno = datetime.strptime(fecha_turno_str, '%Y-%m-%d').date()
                        
                        # Obtener hora si está disponible
                        hora = None
                        if 'T' in fecha_campo:
                            hora_parte = fecha_campo.split('T')[1]
                            # Quitar zona horaria si existe
                            if '+' in hora_parte:
                                hora_parte = hora_parte.split('+')[0]
                            hora = hora_parte[:5]
                        elif ' ' in fecha_campo and ':' in fecha_campo:
                            hora = fecha_campo.split(' ')[1][:5]
                        
                        # Agregar al diccionario con información del turno
                        fechas_con_turno[fecha_turno] = {
                            'id_turno': turno.get('id'),
                            'hora': hora,
                            'id_medico': turno.get('id_medico')
                        }
                        
                        print(f"✓ Turno procesado: fecha={fecha_turno}, medico_id={turno.get('id_medico')} (tipo: {type(turno.get('id_medico'))}), hora={hora}")
                    except (ValueError, AttributeError) as e:
                        print(f"✗ Error procesando turno: {turno}, error: {e}")
                        continue
        
        print(f"\nDiccionario de fechas con turno: {fechas_con_turno}\n")
        
        # Enriquecer las revisiones pendientes con información de turnos
        revisiones_con_estado = []
        for revision in revisiones_pendientes:
            revision_dict = {
                'revision': revision,
                'tiene_turno': False,
                'info_turno': None
            }
            
            print(f"\n--- Procesando Revisión ---")
            print(f"  Fecha revisión: {revision.fecha_revision} (tipo: {type(revision.fecha_revision)})")
            print(f"  Médico revisión: {revision.medico.get_nombre_completo()} (ID: {revision.medico.id}, tipo: {type(revision.medico.id)})")
            
            # Verificar si hay un turno para esta fecha
            if revision.fecha_revision in fechas_con_turno:
                turno_info = fechas_con_turno[revision.fecha_revision]
                print(f"  ✓ Turno encontrado para fecha {revision.fecha_revision}")
                print(f"    Médico del turno: ID={turno_info['id_medico']} (tipo: {type(turno_info['id_medico'])})")
                print(f"    Comparación: {turno_info['id_medico']} == {revision.medico.id}")
                print(f"    Comparación int: {int(turno_info['id_medico'])} == {int(revision.medico.id)}")
                
                # Verificar si el turno es con el mismo médico de la revisión
                # Convertir ambos a int para comparación
                if int(turno_info['id_medico']) == int(revision.medico.id):
                    revision_dict['tiene_turno'] = True
                    revision_dict['info_turno'] = turno_info
                    print(f"    ✓✓ COINCIDE - Turno válido para esta revisión")
                else:
                    print(f"    ✗✗ NO COINCIDE - Turno con médico diferente")
            else:
                print(f"  ✗ NO hay turno para la fecha {revision.fecha_revision}")
                print(f"    Fechas disponibles: {list(fechas_con_turno.keys())}")
            
            revisiones_con_estado.append(revision_dict)
        
        context = {
            'paciente': persona,
            'revisiones_pendientes': revisiones_con_estado,
            'revisiones_completadas': revisiones_completadas,
            'tiene_revisiones': len(revisiones_con_estado) > 0
        }
        
        return render(request, 'main/mis_revisiones.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')


def mis_turnos(request):
    """Vista para la gestión de turnos del usuario (paciente o médico)"""
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')
    
    # Determinar si es médico o paciente
    context = {
        'persona_id': persona.id,
        'paciente': persona,
        'es_medico': persona.es_medico(),
        'es_paciente': persona.es_paciente()
    }
    
    return render(request, 'main/turnos.html', context)


def historia_clinica(request):
    persona_id = request.session.get('paciente_id')

    if not persona_id:
        messages.warning(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        paciente = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # Tratamientos
    tratamientos = paciente.tratamientos.all()
    tratamientos_activos = tratamientos.filter(estado='Activo')

    # Consultas
    consultas = paciente.consultas.all()
    segundas_consultas = paciente.segundas_consultas.all()

    # Revisiones completadas
    revisiones = paciente.revisiones.filter(completada=True)

    # Estudios (si existe relación)
    estudios = getattr(paciente, 'estudios', []).all() if hasattr(paciente, 'estudios') else []

    # Estadísticas
    cant_consultas = consultas.count() + segundas_consultas.count()
    cant_tratamientos_activos = tratamientos_activos.count()
    cant_estudios = len(estudios)

    primera_consulta = paciente.consultas.first()

    contexto = {
        'paciente': paciente,
        'tratamientos': tratamientos,
        'tratamientos_activos': tratamientos_activos,
        'consultas': consultas,
        'segundas_consultas': segundas_consultas,
        'revisiones': revisiones,
        'estudios': estudios,
        'cant_consultas': cant_consultas,
        'cant_tratamientos_activos': cant_tratamientos_activos,
        'cant_estudios': cant_estudios,
        'primera_consulta': primera_consulta,
        #'historial': historial,
    }

    return render(request, 'main/historia_clinica.html', contexto)


def ordenes_medicas(request):
    """Vista para que el paciente vea sus órdenes médicas"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        from .models import OrdenMedica
        
        paciente = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea paciente
        if not paciente.es_paciente():
            messages.error(request, 'Solo los pacientes pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        # Obtener solo las órdenes médicas exitosas del paciente
        ordenes_exitosas = OrdenMedica.objects.filter(
            paciente=paciente,
            generada_exitosamente=True
        ).select_related(
            'medico', 'primera_consulta'
        ).order_by('-fecha_generacion')
        
        context = {
            'paciente': paciente,
            'ordenes': ordenes_exitosas,
            'ordenes_exitosas': ordenes_exitosas,
            'total_ordenes': ordenes_exitosas.count(),
            'total_exitosas': ordenes_exitosas.count(),
        }
        
        return render(request, 'main/ordenes_medicas.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')


def registrar_paciente(request):
    """Vista para registrar un nuevo paciente"""
    if request.method == 'POST':
        form = RegistroPacienteForm(request.POST)
        if form.is_valid():
            persona = form.save()
            messages.success(
                request,
                f'¡Registro exitoso! Ya puede iniciar sesión con su email y contraseña.'
            )
            return redirect('main:login')
        else:
            messages.error(request, 'Por favor corrija los errores en el formulario.')
    else:
        form = RegistroPacienteForm()
    
    return render(request, 'main/registro.html', {'form': form})


@require_http_methods(["POST"])
def reservar_turno_api(request):
    """
    Vista para reservar un turno mediante la API externa
    Espera un JSON con: { "id_turno": <int> }
    """
    # Verificar que el usuario esté logueado
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para reservar un turno'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Obtener el ID del turno del body de la petición
    try:
        data = json.loads(request.body)
        id_turno = data.get('id_turno')
        
        if not id_turno:
            return JsonResponse({
                'success': False,
                'error': 'Debe proporcionar el ID del turno'
            }, status=400)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Formato JSON inválido'
        }, status=400)
    
    # Llamar al servicio de API
    api_service = TurnosAPIService()
    resultado = api_service.reservar_turno(
        id_paciente=persona.id,
        id_turno=id_turno
    )
    
    # Devolver la respuesta
    if resultado['success']:
    # ENVIAR AVISO POR EMAIL

        avisos = AvisosAPIService()

        # Extraer información del turno desde la API del Grupo 3
        turno_data = resultado.get("data", {}).get("turno", {})
        fecha_hora_iso = turno_data.get("fecha_hora", "Fecha no disponible")
        fecha_hora = formatear_fecha_hora(fecha_hora_iso)
        medico_id = turno_data.get("id_medico")
        # Obtener información del médico para ponerlo en el mail
        try:
            medico = Persona.objects.get(id=medico_id)
            medico_nombre = medico.get_nombre_completo()
        except:
            medico_nombre = f"Médico ID {medico_id}"
        # Crear asunto y cuerpo
        fecha_dt = datetime.strptime(fecha_hora, "%d/%m/%Y %H:%M hs")
        fecha_hora_local = fecha_dt + timedelta(hours=3)
        fecha_formateada = fecha_hora_local.strftime("%d/%m/%Y %H:%M hs")
        asunto = "Confirmación de turno reservado"
        cuerpo = f"""
            <h2>Su turno fue reservado correctamente</h2>
            <p><strong>Paciente:</strong> {persona.get_nombre_completo()}</p>
            <p><strong>Fecha y hora del turno:</strong> {fecha_formateada}</p>
            <p><strong>Médico:</strong> {medico_nombre}</p>
            <br>
            <p>Gracias por usar el sistema Germinare.</p>
        """
        # Enviar
        avisos.enviar_email(
            destinatarios=[persona.mail],
            asunto=asunto,
            cuerpo_html=cuerpo
        )
        return JsonResponse({
            'success': True,
            'message': 'Turno reservado exitosamente',
            'data': resultado.get('data', {})
        }, status=200)
    else:
        status_code = resultado.get('status_code', 500)
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error desconocido'),
            'detail': resultado.get('detail')
        }, status=status_code)

from datetime import datetime
import pytz  

def formatear_fecha_hora(fecha_iso):
    try:
        # Parsear ISO 8601
        dt_utc = datetime.fromisoformat(fecha_iso.replace("Z", "+00:00"))

        # Convertir a hora argentina
        argentina = pytz.timezone("America/Argentina/Buenos_Aires")
        dt_arg = dt_utc.astimezone(argentina)

        # Formato amigable
        return dt_arg.strftime("%d/%m/%Y %H:%M hs")
    except:
        return fecha_iso


@require_http_methods(["GET", "POST"])
def crear_grilla_turnos_view(request, id_medico: int):
    """
    Publica disponibilidad del médico id_medico en un día de la semana y horario dado.
    Crea turnos para las próximas 5 semanas (API /post_turnos).
    """
     # Verificar que el usuario esté logueado
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver los turnos'
        }, status=401)
    
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    if persona.es_medico():
        if persona.id != id_medico and not getattr(persona, 'es_admin', False):
            return JsonResponse({'success': False, 'error': 'No puede publicar agenda de otro médico'}, status=403)
    else:
        return JsonResponse({'success': False, 'error': 'Solo los médicos pueden acceder a esta funcionalidad'}, status=403)
    
    # Verificar que sea médico
    if not persona.es_medico():
        return JsonResponse({
            'success': False,
            'error': 'Solo los médicos pueden acceder a esta funcionalidad'
        }, status=403)
    

    form = CrearGrillaTurnosForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        dia_semana = int(form.cleaned_data['dia_semana'])
        hora_inicio = form.cleaned_data['hora_inicio'].strftime('%H:%M')
        hora_fin = form.cleaned_data['hora_fin'].strftime('%H:%M')

        api = TurnosAPIService()
        result = api.crear_grilla_turnos(
            id_medico=id_medico,
            hora_inicio=hora_inicio,
            hora_fin=hora_fin,
            dia_semana=dia_semana
        )

        if result.get('success'):
            data = result.get('data', {})
            # La API suele devolver resumen (insertados/duplicados/etc.). Mostramos algo útil si viene.
            summary = data.get('summary') or data
            messages.success(request, f'Grilla publicada correctamente.')
            # Redirigimos (ajustá la URL destino a tu flujo)
            return redirect(reverse('main:crear-grilla-turnos', args=[id_medico]))
        else:
            messages.error(request, f"Error: {result.get('error')} - {result.get('detail')}")

    context = {
        'form': form,
        'id_medico': id_medico,
    }
    return render(request, 'main/agenda_nueva.html', context)

def obtener_turnos_disponibles_api(request):
    """
    Vista para obtener los turnos disponibles desde la API externa
    Acepta parámetros: ?id_medico=<int>&fecha=<YYYY-MM-DD>
    """
    # Verificar que el usuario esté logueado
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver los turnos'
        }, status=401)
    
    # Obtener parámetros opcionales
    id_medico = request.GET.get('id_medico')
    fecha = request.GET.get('fecha')
    
    # Llamar al servicio de API
    api_service = TurnosAPIService()
    resultado = api_service.obtener_turnos_disponibles(
        id_medico=id_medico,
        fecha=fecha
    )
    
    # Devolver la respuesta
    if resultado['success']:
        return JsonResponse({
            'success': True,
            'data': resultado.get('data', [])
        }, status=200)
    else:
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error desconocido'),
            'detail': resultado.get('detail')
        }, status=500)


def obtener_mis_turnos_api(request):
    """
    Vista para obtener los turnos del paciente logueado desde la API externa
    """
    # Verificar que el usuario esté logueado
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver sus turnos'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Llamar al servicio de API
    api_service = TurnosAPIService()
    resultado = api_service.obtener_turnos_paciente(id_paciente=persona.id)
    
    # Devolver la respuesta
    if resultado['success']:
        return JsonResponse({
            'success': True,
            'data': resultado.get('data', [])
        }, status=200)
    else:
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error desconocido'),
            'detail': resultado.get('detail')
        }, status=500)


def obtener_turnos_medico_api(request):
    """
    Vista para obtener todos los turnos de un médico (disponibles y ocupados)
    Solo accesible para usuarios con rol de médico
    """
    # Verificar que el usuario esté logueado
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver los turnos'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Verificar que sea médico
    if not persona.es_medico():
        return JsonResponse({
            'success': False,
            'error': 'Solo los médicos pueden acceder a esta funcionalidad'
        }, status=403)
    
    # Llamar al servicio de API
    api_service = TurnosAPIService()
    resultado = api_service.obtener_turnos_medico(id_medico=persona.id)
    
    # Devolver la respuesta
    if resultado['success']:
        return JsonResponse({
            'success': True,
            'data': resultado.get('data', []),
            'turnos_libres': resultado.get('turnos_libres', []),
            'turnos_ocupados': resultado.get('turnos_ocupados', []),
            'total_libres': resultado.get('total_libres', 0),
            'total_ocupados': resultado.get('total_ocupados', 0)
        }, status=200)
    else:
        status_code = resultado.get('status_code', 500)
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error desconocido'),
            'detail': resultado.get('detail')
        }, status=status_code)


@require_http_methods(["POST", "DELETE"])
def cancelar_turno_api(request):
    """
    Vista para cancelar un turno mediante la API externa
    Espera un JSON con: { "id_turno": <int> }
    """
    # Verificar que el usuario esté logueado
    persona_id = request.session.get('paciente_id')
    
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para cancelar un turno'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Obtener el ID del turno del body de la petición
    try:
        data = json.loads(request.body)
        id_turno = data.get('id_turno')
        
        if not id_turno:
            return JsonResponse({
                'success': False,
                'error': 'Debe proporcionar el ID del turno'
            }, status=400)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Formato JSON inválido'
        }, status=400)
    
    # Llamar al servicio de API
    api_service = TurnosAPIService()
    resultado = api_service.cancelar_turno(
        id_paciente=persona.id,
        id_turno=id_turno
    )
    
    # Devolver la respuesta
    if resultado['success']:
        return JsonResponse({
            'success': True,
            'message': 'Turno cancelado exitosamente',
            'data': resultado.get('data', {})
        }, status=200)
    else:
        status_code = resultado.get('status_code', 500)
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error desconocido'),
            'detail': resultado.get('detail')
        }, status=status_code)


@require_http_methods(["GET"])
def buscar_terminos_medicos(request):
    """
    API endpoint para buscar términos médicos CIE-10
    Actúa como proxy entre el frontend y la API de Supabase
    """
    # Verificar que hay una sesión activa
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para buscar términos médicos'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        # Solo médicos pueden buscar términos médicos
        if not persona.es_medico():
            return JsonResponse({
                'success': False,
                'error': 'Esta función es solo para médicos'
            }, status=403)
        
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Obtener parámetros de búsqueda
    query = request.GET.get('q', '').strip()
    page = request.GET.get('page', 1)
    limit = request.GET.get('limit', 10)
    
    # Validar parámetros
    if not query:
        return JsonResponse({
            'success': True,
            'data': {
                'rows': [],
                'total_count': 0
            }
        })
    
    try:
        page = int(page)
        limit = int(limit)
    except (ValueError, TypeError):
        return JsonResponse({
            'success': False,
            'error': 'Parámetros de paginación inválidos'
        }, status=400)
    
    # Llamar a la API de términos médicos
    api_service = TerminosMedicosAPIService()
    result = api_service.buscar_terminos(query, page, limit)
    
    if result.get('success'):
        return JsonResponse(result['data'])
    else:
        return JsonResponse({
            'success': False,
            'error': result.get('error', 'Error desconocido'),
            'detail': result.get('detail')
        }, status=result.get('status_code', 500))


def obtener_medicos_api(request):
    """
    API endpoint para obtener la lista de médicos disponibles
    """
    # Verificar que hay una sesión activa
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver la lista de médicos'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea un paciente
        if not persona.es_paciente():
            return JsonResponse({
                'success': False,
                'error': 'Esta función es solo para pacientes'
            }, status=403)
        
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    try:
        # Obtener todos los médicos activos
        from .models import Rol
        rol_medico = Rol.objects.get(nombre='Medico')
        medicos = Persona.objects.filter(rol=rol_medico, activo=True)
        
        medicos_data = []
        for medico in medicos:
            medicos_data.append({
                'id': medico.id,
                'nombre': medico.get_nombre_completo(),
                'email': medico.mail
            })
        
        return JsonResponse({
            'success': True,
            'medicos': medicos_data,
            'total': len(medicos_data)
        }, status=200)
        
    except Rol.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'No se encontró el rol de médico en el sistema'
        }, status=500)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': 'Error al obtener la lista de médicos',
            'detail': str(e)
        }, status=500)


@require_http_methods(["GET"])
def obtener_turnos_libres_medico_api(request, id_medico):
    """
    API endpoint para obtener turnos libres de un médico específico
    Accesible para pacientes y médicos
    """
    # Verificar que hay una sesión activa
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver turnos disponibles'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Verificar que el médico existe
    try:
        medico = Persona.objects.get(id=id_medico, activo=True)
        if not medico.es_medico():
            return JsonResponse({
                'success': False,
                'error': 'El ID proporcionado no corresponde a un médico'
            }, status=400)
    except Persona.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Médico no encontrado'
        }, status=404)
    
    # Llamar al servicio de API
    api_service = TurnosAPIService()
    resultado = api_service.obtener_turnos_libres_por_medico(id_medico)
    
    if resultado['success']:
        return JsonResponse({
            'success': True,
            'turnos': resultado['turnos'],
            'total': resultado['total'],
            'medico': {
                'id': medico.id,
                'nombre': medico.get_nombre_completo()
            }
        }, status=200)
    else:
        status_code = resultado.get('status_code', 500)
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error desconocido'),
            'detail': resultado.get('detail')
        }, status=status_code)


@require_http_methods(["GET"])
def obtener_todos_turnos_libres_api(request):
    """
    API endpoint para buscar turnos libres por fecha
    Busca en todos los médicos activos y retorna los turnos disponibles
    
    Query params:
        fecha (str): Fecha en formato YYYY-MM-DD
    """
    # Verificar que hay una sesión activa
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver turnos disponibles'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea un paciente
        if not persona.es_paciente():
            return JsonResponse({
                'success': False,
                'error': 'Esta función es solo para pacientes'
            }, status=403)
        
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Obtener la fecha del query param
    fecha = request.GET.get('fecha')
    if not fecha:
        return JsonResponse({
            'success': False,
            'error': 'Debe proporcionar una fecha en formato YYYY-MM-DD'
        }, status=400)
    
    # Validar formato de fecha
    from datetime import datetime
    try:
        datetime.strptime(fecha, '%Y-%m-%d')
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': 'Formato de fecha inválido. Use YYYY-MM-DD'
        }, status=400)
    
    # Obtener todos los médicos activos
    try:
        from .models import Rol
        rol_medico = Rol.objects.get(nombre='Medico')
        medicos = Persona.objects.filter(rol=rol_medico, activo=True)
        lista_ids_medicos = [medico.id for medico in medicos]
        
        if not lista_ids_medicos:
            return JsonResponse({
                'success': True,
                'turnos': [],
                'total': 0,
                'mensaje': 'No hay médicos disponibles en el sistema'
            }, status=200)
        
    except Rol.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'No se encontró el rol de médico en el sistema'
        }, status=500)
    
    # Llamar al servicio de API para buscar turnos por fecha
    api_service = TurnosAPIService()
    resultado = api_service.buscar_turnos_por_fecha(fecha, lista_ids_medicos)
    
    if resultado['success']:
        return JsonResponse({
            'success': True,
            'turnos': resultado['turnos'],
            'total': resultado['total'],
            'fecha': fecha
        }, status=200)
    else:
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error al buscar turnos'),
            'detail': resultado.get('detail')
        }, status=500)


@require_http_methods(["POST"])
def reservar_turno_por_horario_api(request):
    """
    API endpoint para reservar un turno buscando automáticamente un médico disponible
    El sistema busca el primer médico que tenga ese horario libre y lo asigna
    
    Body JSON:
        fecha (str): Fecha en formato YYYY-MM-DD
        hora (str): Hora en formato HH:MM
    """
    # Verificar que hay una sesión activa
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para reservar un turno'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea un paciente
        if not persona.es_paciente():
            return JsonResponse({
                'success': False,
                'error': 'Esta función es solo para pacientes'
            }, status=403)
        
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    # Obtener fecha y hora del body
    try:
        data = json.loads(request.body)
        fecha = data.get('fecha')
        hora = data.get('hora')
        
        if not fecha or not hora:
            return JsonResponse({
                'success': False,
                'error': 'Debe proporcionar fecha (YYYY-MM-DD) y hora (HH:MM)'
            }, status=400)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Formato JSON inválido'
        }, status=400)
    
    # Validar formato de fecha y hora
    from datetime import datetime
    try:
        datetime.strptime(fecha, '%Y-%m-%d')
        datetime.strptime(hora, '%H:%M')
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': 'Formato de fecha u hora inválido. Use YYYY-MM-DD y HH:MM'
        }, status=400)
    
    # Obtener todos los médicos activos
    try:
        from .models import Rol
        rol_medico = Rol.objects.get(nombre='Medico')
        medicos = Persona.objects.filter(rol=rol_medico, activo=True)
        lista_ids_medicos = [medico.id for medico in medicos]
        
        if not lista_ids_medicos:
            return JsonResponse({
                'success': False,
                'error': 'No hay médicos disponibles en el sistema'
            }, status=500)
        
    except Rol.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'No se encontró el rol de médico en el sistema'
        }, status=500)
    
    # Buscar un médico con ese horario disponible
    api_service = TurnosAPIService()
    resultado_busqueda = api_service.buscar_medico_con_horario_disponible(
        fecha, hora, lista_ids_medicos
    )
    
    if not resultado_busqueda['success']:
        return JsonResponse({
            'success': False,
            'error': resultado_busqueda.get('error', 'No hay médicos disponibles en ese horario')
        }, status=404)
    
    # Encontramos un turno disponible, ahora lo reservamos
    turno = resultado_busqueda['turno']
    medico_id = resultado_busqueda['medico_id']
    
    resultado_reserva = api_service.reservar_turno(
        id_paciente=persona.id,
        id_turno=turno['id']
    )
    
    if resultado_reserva['success']:
        # Obtener información del médico asignado
        try:
            medico = Persona.objects.get(id=medico_id)
            medico_nombre = medico.get_nombre_completo()
        except Persona.DoesNotExist:
            medico_nombre = f"Médico ID {medico_id}"

        # ENVIAR AVISO POR EMAIL AL PACIENTE
        avisos = AvisosAPIService()

        # Extraer información del turno desde la API del Grupo 3
        turno_data = resultado_reserva.get("data", {}).get("turno", {})
        fecha_hora_iso = turno_data.get("fecha_hora", "Fecha no disponible")
        fecha_hora = formatear_fecha_hora(fecha_hora_iso)
        medico_id = turno_data.get("id_medico")
        # Obtener información del médico para ponerlo en el mail
        try:
            medico = Persona.objects.get(id=medico_id)
            medico_nombre = medico.get_nombre_completo()
        except:
            medico_nombre = f"Médico ID {medico_id}"
        # Crear asunto y cuerpo
        asunto = "Confirmación de turno reservado"
        cuerpo = f"""
            <h2>Su turno fue reservado correctamente</h2>
            <p><strong>Paciente:</strong> {persona.get_nombre_completo()}</p>
            <p><strong>Fecha y hora del turno:</strong> {fecha_hora}</p>
            <p><strong>Médico:</strong> {medico_nombre}</p>
            <br>
            <p>Gracias por usar el sistema Germinare.</p>
        """
        # Enviar
        avisos.enviar_email(
            destinatarios=[persona.mail],
            asunto=asunto,
            cuerpo_html=cuerpo
        )
        return JsonResponse({
            'success': True,
            'message': 'Turno reservado exitosamente',
            'data': resultado_reserva.get('data', {})
        }, status=200)
    else:
        return JsonResponse({
            'success': False,
            'error': resultado_reserva.get('error', 'Error al reservar el turno'),
            'detail': resultado_reserva.get('detail')
        }, status=500)


@require_http_methods(["GET"])
def obtener_turnos_paciente_api(request):
    """
    Endpoint para obtener todos los turnos de un paciente
    """
    # Verificar autenticación
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'No autenticado'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Usuario no encontrado'
        }, status=404)
    
    # Verificar que sea un paciente
    if persona.es_medico():
        return JsonResponse({
            'success': False,
            'error': 'Esta funcionalidad es solo para pacientes'
        }, status=403)
    
    # Obtener turnos del paciente desde la API
    api_service = TurnosAPIService()
    resultado = api_service.obtener_turnos_paciente(persona.id)
    
    if resultado['success']:
        # Enriquecer los datos con información del médico
        turnos_enriquecidos = []
        for turno in resultado['data']:
            turno_copia = turno.copy()
            
            # Obtener información del médico si está disponible
            id_medico = turno.get('id_medico')
            if id_medico:
                try:
                    medico = Persona.objects.get(id=id_medico, activo=True)
                    turno_copia['medico'] = {
                        'id': medico.id,
                        'nombre': medico.get_nombre_completo(),
                        'especialidad': getattr(medico, 'especialidad', 'General')
                    }
                except Persona.DoesNotExist:
                    turno_copia['medico'] = {
                        'id': id_medico,
                        'nombre': f'Médico ID {id_medico}',
                        'especialidad': 'N/A'
                    }
            
            turnos_enriquecidos.append(turno_copia)
        
        return JsonResponse({
            'success': True,
            'data': turnos_enriquecidos,
            'total': resultado['total']
        }, status=200)
    else:
        return JsonResponse({
            'success': False,
            'error': resultado.get('error', 'Error al obtener turnos'),
            'detail': resultado.get('detail')
        }, status=500)

# views.py

from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Persona, Tratamiento


def pacientes_sistema(request):
    """
    Vista para que el director médico / operador vea todos los pacientes del sistema
    y pueda acceder a su detalle y tratamientos.
    """
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar permisos: ajustá estos métodos a tu modelo
        # Por ejemplo: director médico u operador de laboratorio
        if not usuario.es_director_medico() and not usuario.es_operador_laboratorio():
            messages.error(request, 'No tiene permisos para ver todos los pacientes.')
            return redirect('main:dashboard')
        
        # Obtener TODOS los pacientes del sistema
        # Ajustá el filtro a cómo identifiques pacientes en tu modelo
        pacientes_qs = Persona.objects.filter(activo=True, rol__nombre='Paciente').order_by('apellido', 'nombre')
        # Si no tenés es_paciente, podés filtrar por un campo tipo_rol, etc.

        pacientes_enriquecidos = []
        for paciente in pacientes_qs:
            tiene_tratamiento_activo = Tratamiento.objects.filter(
                paciente=paciente,
                estado='activo'
            ).exists()
            
            pacientes_enriquecidos.append({
                'id': paciente.id,
                'nombre_completo': paciente.get_nombre_completo(),
                'email': paciente.mail,
                'telefono': paciente.telefono,
                'dni': paciente.dni,
                'edad': paciente.get_edad(),
                'sexo': paciente.get_sexo_display(),
                'tiene_tratamiento_activo': tiene_tratamiento_activo,
            })
        
        context = {
            'paciente': usuario,              # Para base.html (nombre en header)
            'usuario': usuario,              # Por si lo necesitás
            'pacientes': pacientes_enriquecidos,
            'total_pacientes': len(pacientes_enriquecidos),
        }
        return render(request, 'main/pacientes_sistema.html', context)
    
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')


def terminos_medicos_view(request):
    """Vista para consultar términos médicos CIE-10 (solo médicos)"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        medico = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea médico
        if not medico.es_medico():
            messages.error(request, 'Solo los médicos pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        # Renderizar el template
        context = {
            'paciente': medico  # Para la navegación
        }
        return render(request, 'main/terminos_medicos.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')


def estudios_disponibles_view(request):
    """Vista para consultar estudios disponibles (solo médicos)"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        medico = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea médico
        if not medico.es_medico():
            messages.error(request, 'Solo los médicos pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        # Renderizar el template
        context = {
            'paciente': medico  # Para la navegación
        }
        return render(request, 'main/estudios_disponibles.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')


def obtener_estudios_disponibles_api(request):
    """API endpoint para obtener todos los estudios disponibles (solo médicos)"""
    # Verificar que hay una sesión activa
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        return JsonResponse({
            'success': False,
            'error': 'Debe iniciar sesión para ver los estudios'
        }, status=401)
    
    try:
        persona = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea médico
        if not persona.es_medico():
            return JsonResponse({
                'success': False,
                'error': 'Esta función es solo para médicos'
            }, status=403)
        
    except Persona.DoesNotExist:
        request.session.flush()
        return JsonResponse({
            'success': False,
            'error': 'Su cuenta no está disponible'
        }, status=403)
    
    try:
        # Obtener estudios de la API
        estudios_service = EstudiosAPIService()
        
        tipos_estudios = [
            'estudios_prequirurgicos',
            'estudios_hormonales',
            'estudios_ginecologicos',
            'estudios_semen'
        ]
        
        estudios_data = {}
        
        for tipo in tipos_estudios:
            estudios = estudios_service.fetch_estudios(tipo)
            estudios_data[tipo] = estudios
        
        return JsonResponse({
            'success': True,
            'estudios': estudios_data
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': 'Error al obtener los estudios disponibles',
            'detail': str(e)
        }, status=500)


def mis_pacientes(request):
    """Vista para que el médico vea todos sus pacientes"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        medico = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea médico
        if not medico.es_medico():
            messages.error(request, 'Solo los médicos pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        # Obtener pacientes del médico usando el servicio
        turnos_service = TurnosAPIService()
        resultado = turnos_service.obtener_pacientes_medico(medico.id)
        
        if resultado.get('success'):
            pacientes_data = resultado.get('pacientes', [])
            
            # Enriquecer los datos con información de la base de datos
            pacientes_enriquecidos = []
            for paciente_data in pacientes_data:
                id_paciente = paciente_data['id_paciente']
                
                try:
                    from .models import Tratamiento
                    from datetime import datetime
                    
                    paciente = Persona.objects.get(id=id_paciente, activo=True)
                    
                    # Verificar si tiene tratamientos activos
                    tiene_tratamiento_activo = Tratamiento.objects.filter(
                        paciente=paciente,
                        medico=medico,
                        estado='activo'
                    ).exists()
                    
                    # Verificar si tiene turno hoy
                    tiene_turno_hoy = False
                    proximo_turno = paciente_data.get('proximo_turno')
                    if proximo_turno and proximo_turno.get('fecha_hora'):
                        fecha_hora_str = proximo_turno['fecha_hora']
                        # Formato: '2025-11-10T09:20:00+00:00'
                        fecha_turno = datetime.fromisoformat(fecha_hora_str.replace('+00:00', '')).date()
                        fecha_hoy = datetime.now().date()
                        tiene_turno_hoy = (fecha_turno == fecha_hoy)
                    
                    paciente_enriquecido = {
                        'id': paciente.id,
                        'nombre_completo': paciente.get_nombre_completo(),
                        'email': paciente.mail,
                        'telefono': paciente.telefono,
                        'dni': paciente.dni,
                        'edad': paciente.get_edad(),
                        'sexo': paciente.get_sexo_display(),
                        'total_turnos': paciente_data['total_turnos'],
                        'ultimo_turno': paciente_data.get('ultimo_turno'),
                        'proximo_turno': paciente_data.get('proximo_turno'),
                        'tiene_tratamiento_activo': tiene_tratamiento_activo,
                        'tiene_turno_hoy': tiene_turno_hoy
                    }
                    pacientes_enriquecidos.append(paciente_enriquecido)
                except Persona.DoesNotExist:
                    # Si el paciente no existe en la BD, agregar datos mínimos
                    paciente_enriquecido = {
                        'id': id_paciente,
                        'nombre_completo': f'Paciente ID {id_paciente}',
                        'email': 'N/A',
                        'telefono': 'N/A',
                        'dni': 'N/A',
                        'edad': 'N/A',
                        'sexo': 'N/A',
                        'total_turnos': paciente_data['total_turnos'],
                        'ultimo_turno': paciente_data.get('ultimo_turno'),
                        'proximo_turno': paciente_data.get('proximo_turno')
                    }
                    pacientes_enriquecidos.append(paciente_enriquecido)
            
            # Ordenar por nombre
            pacientes_enriquecidos.sort(key=lambda p: p['nombre_completo'])
            
            context = {
                'paciente': medico,  # Para base.html (nombre en header)
                'medico': medico,    # Para lógica del template
                'pacientes': pacientes_enriquecidos,
                'total_pacientes': len(pacientes_enriquecidos)
            }
            
            return render(request, 'main/mis_pacientes.html', context)
        else:
            messages.error(request, f"Error al obtener pacientes: {resultado.get('error', 'Error desconocido')}")
            return redirect('main:dashboard')
            
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')


def tratamientos_paciente(request, paciente_id):
    """Vista para ver los tratamientos de un paciente específico.
       - Médico: solo ve sus propios tratamientos sobre ese paciente
       - Director / Operador: ven todos los tratamientos del paciente"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar permisos
        if not (
            usuario.es_medico() or 
            usuario.es_director_medico() or 
            usuario.es_operador_laboratorio()
        ):
            messages.error(request, 'No tiene permisos para acceder a esta página.')
            return redirect('main:dashboard')
        
        # Obtener el paciente
        paciente = get_object_or_404(Persona, id=paciente_id, activo=True)
        
        # Base: todos los tratamientos del paciente
        tratamientos_qs = Tratamiento.objects.filter(
            paciente=paciente
        ).select_related('pareja').order_by('-fecha_inicio')
        
        # Si es médico "común" (no director, no operador), filtrar solo los suyos
        if usuario.es_medico() and not (usuario.es_director_medico() or usuario.es_operador_laboratorio()):
            tratamientos_qs = tratamientos_qs.filter(medico=usuario)
        
        context = {
            # Para base.html (nombre en header)
            'paciente': usuario,
            # Para lógica en templates
            'usuario': usuario,
            'medico': usuario if usuario.es_medico() else None,
            
            'paciente_tratamiento': paciente,
            'tratamientos': tratamientos_qs,
            'total_tratamientos': tratamientos_qs.count(),
            
            # Flags de rol por si querés usarlos en el template
            'es_medico': usuario.es_medico(),
            'es_director_medico': usuario.es_director_medico(),
            'es_operador_laboratorio': usuario.es_operador_laboratorio(),
        }
        
        return render(request, 'main/tratamientos_paciente.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')


def detalle_tratamiento(request, tratamiento_id):
    """Vista para ver el detalle completo de un tratamiento"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesion para acceder a esta pagina.')
        return redirect('main:login')
    
    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
        
        es_paciente = usuario.es_paciente()
        es_medico = usuario.es_medico()
        es_director = usuario.es_director_medico()
        es_operador = usuario.es_operador_laboratorio()
        
        # Base queryset
        qs = Tratamiento.objects.select_related('paciente', 'pareja', 'medico')
        
        # Restringir segun rol
        if es_paciente:
            qs = qs.filter(paciente=usuario)
        elif es_medico and not (es_director or es_operador):
            qs = qs.filter(medico=usuario)
        elif not (es_medico or es_director or es_operador):
            messages.error(request, 'No tiene permisos para acceder a esta pagina.')
            return redirect('main:dashboard')
        
        # Obtener el tratamiento (si es director/operador no se filtra por medico)
        tratamiento = get_object_or_404(
            qs,
            id_tratamiento=tratamiento_id
        )
        
        paciente = tratamiento.paciente
        
        # Verificar si tiene primera y segunda consulta
        tiene_primera_consulta = paciente.consultas.exists()
        tiene_segunda_consulta = paciente.segundas_consultas.filter(
            tratamiento_id=tratamiento_id
        ).exists()

        # Obtener revisiones existentes
        revisiones = tratamiento.revisiones.all()

        # Quedan revisiones pendientes?
        revisiones_pendientes = revisiones.filter(completada=False)
        tiene_revisiones_pendientes = revisiones_pendientes.exists()

        # Puede registrar revision si tiene 1ra y 2da consulta y hay pendientes
        puede_registrar_revision = (
            tiene_primera_consulta
            and tiene_segunda_consulta
            and tiene_revisiones_pendientes
        )

        punciones = tratamiento.punciones.all().select_related("operador").prefetch_related("ovocitos").order_by("-fecha", "-hora")

        embriones = tratamiento.embriones.select_related("ovocito", "operador").order_by("-fecha_fecundacion", "identificador")
        
        # Verificar si hay ovocitos maduros disponibles para registrar embriones
        ovocitos_maduros_disponibles = Ovocito.objects.filter(
            puncion__tratamiento=tratamiento,
            estado_actual='maduro'
        ).exists()
        
        # Verificar si todas las revisiones estan completadas para poder registrar puncion
        todas_revisiones_completadas = revisiones.exists() and not tiene_revisiones_pendientes

        context = {
            'paciente': usuario,  # Para base.html
            'medico': usuario if es_medico else None,
            'usuario': usuario,
            'tratamiento': tratamiento,
            'paciente_tratamiento': paciente,
            'puede_registrar_revision': puede_registrar_revision,
            'tiene_primera_consulta': tiene_primera_consulta,
            'tiene_segunda_consulta': tiene_segunda_consulta,
            'revisiones': revisiones,
            'es_director_medico': es_director,
            'es_operador_laboratorio': es_operador,
            'punciones': punciones,
            'embriones': embriones,
            'todas_revisiones_completadas': todas_revisiones_completadas,
            'ovocitos_maduros_disponibles': ovocitos_maduros_disponibles,
            'es_paciente': es_paciente,
            'mostrar_acciones': es_medico or es_director or es_operador,
            'puede_ver_acciones_medicas': es_medico or es_director,
            'puede_ver_acciones_laboratorio': es_operador,
        }
        
        return render(request, 'main/detalle_tratamiento.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesion invalida. Por favor, inicie sesion nuevamente.')
        return redirect('main:login')


def finalizar_tratamiento(request, tratamiento_id):
    """Vista para finalizar un tratamiento con una causa"""
    # Verificar que hay una persona logueada
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar roles permitidos (solo médicos pueden finalizar tratamientos)
        if not (usuario.es_medico() or usuario.es_director_medico()):
            messages.error(request, 'No tiene permisos para finalizar tratamientos.')
            return redirect('main:dashboard')
        
        # Obtener el tratamiento
        if usuario.es_medico() and not usuario.es_director_medico():
            # Médico común solo puede finalizar sus propios tratamientos
            tratamiento = get_object_or_404(
                Tratamiento,
                id_tratamiento=tratamiento_id,
                medico=usuario
            )
        else:
            # Director puede finalizar cualquier tratamiento
            tratamiento = get_object_or_404(
                Tratamiento,
                id_tratamiento=tratamiento_id
            )
        
        # Verificar que no esté ya finalizado o cancelado
        if tratamiento.estado in ['finalizado', 'cancelado']:
            messages.warning(request, f'Este tratamiento ya está {tratamiento.get_estado_display()}.')
            return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento_id)
        
        if request.method == 'POST':
            causa_fin = request.POST.get('causa_fin', '').strip()
            
            if not causa_fin:
                messages.error(request, 'Debe especificar la causa de finalización.')
                return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento_id)
            
            # Finalizar el tratamiento
            from django.utils import timezone
            tratamiento.estado = 'finalizado'
            tratamiento.causa_fin = causa_fin
            tratamiento.fecha_finalizacion = timezone.now()
            tratamiento.save()
            
            messages.success(
                request,
                f'✅ Tratamiento #{tratamiento.id_tratamiento} finalizado exitosamente. '
                f'Paciente: {tratamiento.paciente.get_nombre_completo()}'
            )
            return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento_id)
        
        # Si es GET, mostrar confirmación
        context = {
            'paciente': usuario,
            'usuario': usuario,
            'tratamiento': tratamiento,
        }
        
        return render(request, 'main/finalizar_tratamiento.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')


def detalle_ovocito(request, ovocito_id):
    # ===== VALIDACIÓN DE SESIÓN =====
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión.')
        return redirect('main:login')

    usuario = get_object_or_404(Persona, id=persona_id, activo=True)

    # ===== PERMISOS =====
    if not (usuario.es_medico() or usuario.es_director_medico() or usuario.es_operador_laboratorio()):
        messages.error(request, 'No tiene permisos para acceder a este ovocito.')
        return redirect('main:dashboard')

    # ===== OBTENER OVOCITO =====
    ovocito = get_object_or_404(
        Ovocito.objects.select_related(
            'puncion__tratamiento',
            'puncion__paciente',
            'puncion__operador'
        ),
        id=ovocito_id
    )

    # ===== CONSULTAR ESTADO EN EL BANCO =====
    api = OvocitosAPIService()

    # No consultar si está descartado
    banco = {}
    esta_guardado = False

    if ovocito.estado_actual != "descartado":
        try:
            banco = api.get_posicion("1", ovocito.identificador)
            # Si NO viene "error", significa que está guardado
            esta_guardado = ("error" not in banco)
        except Exception:
            esta_guardado = False

    # ===== PERMISOS PARA EDITAR =====
    puede_editar_ovocito = usuario.es_operador_laboratorio() or usuario.es_director_medico()

    historial = ovocito.historial.select_related("operador").order_by("-fecha")

    inicio_maduracion = ovocito.historial.filter(
        accion="INICIAR_MADURACION"
    ).order_by("-fecha").first()

    fin_maduracion = ovocito.historial.filter(
        accion="TERMINAR_MADURACION"
    ).order_by("-fecha").first()

    tiempo_maduracion = None

    if inicio_maduracion and fin_maduracion:
        delta = fin_maduracion.fecha - inicio_maduracion.fecha
        tiempo_maduracion = round(delta.total_seconds() / 3600, 2)  # horas

    # ===== CONTEXTO =====
    context = {
        "usuario": usuario,
        "paciente": usuario,               # base.html lo usa
        "ovocito": ovocito,
        "puncion": ovocito.puncion,
        "tratamiento": ovocito.puncion.tratamiento,
        "paciente_tratamiento": ovocito.puncion.paciente,

        # ACCIONES DEL BANCO
        "esta_guardado": esta_guardado,
        "mostrar_guardar": (not esta_guardado and ovocito.estado_actual not in ["descartado"]),
        "mostrar_liberar": esta_guardado,

        # PERMISOS
        "puede_editar_ovocito": puede_editar_ovocito,
        "historial": historial,
        "tiempo_maduracion": tiempo_maduracion,
    }

    return render(request, "main/ovocito_detalle.html", context)


def registrar_primera_consulta(request, paciente_id):
    paciente = get_object_or_404(Persona, id=paciente_id)
    medico_id = request.session.get("paciente_id")
    medico = get_object_or_404(Persona, id=medico_id)

    # ✅ Crear una instancia del servicio de estudios
    estudios_service = EstudiosAPIService()
    pagos_service = PagosAPIService()

    # Si el paciente ya tiene pareja, cargarla en el form
    pareja_existente = getattr(paciente, "pareja", None)
    pareja_form = ParejaForm(instance=pareja_existente)

    if request.method == "POST":
        consulta_form = PrimeraConsultaForm(request.POST)
        pareja_form = ParejaForm(request.POST, instance=pareja_existente)
        estudios_form = EstudiosOrdenForm(request.POST, request.FILES)
        estudios_form.request = request

        objetivo = request.POST.get("objetivo", "").strip()
        pareja_obligatoria = objetivo == "ropa"
        pareja_permitida_masculina = objetivo == "propios"

        # --- Datos de pareja ---
        nombre_pareja = request.POST.get("nombre", "").strip()
        apellido_pareja = request.POST.get("apellido", "").strip()
        sexo_pareja = request.POST.get("sexo", "").strip()
        fecha_nac_pareja = request.POST.get("fecha_nacimiento", "").strip()
        dni_pareja = request.POST.get("dni", "").strip()
        ocupacion_pareja = request.POST.get("ocupacion", "").strip()
        cobertura_pareja = request.POST.get("cobertura_medica", "").strip()
        numero_socio_pareja = request.POST.get("numero_socio", "").strip()
        domicilio_pareja = request.POST.get("domicilio", "").strip()
        localidad_pareja = request.POST.get("localidad", "").strip()
        celular_pareja = request.POST.get("celular", "").strip()
        email_pareja = request.POST.get("email", "").strip()
        antecedentes_masculinos = request.POST.get("antecedentes_masculinos", "").strip()
        antecedentes_personales = request.POST.get("antecedentes_personales", "").strip()
        antecedentes_familiares = request.POST.get("antecedentes_familiares", "").strip()
        antecedentes_genitales = request.POST.get("antecedentes_genitales", "").strip()
        examen_fisico_pareja = request.POST.get("examen_fisico", "").strip()
        cantidad_hijos = request.POST.get("cantidad_hijos", "").strip()
        color_ojos_pareja = request.POST.get("color_ojos_pareja", "").strip()
        color_cabello_pareja = request.POST.get("color_cabello_pareja", "").strip()
        altura_pareja = request.POST.get("altura_pareja", "").strip()
        etnia_pareja = request.POST.get("etnia_pareja", "").strip()

        pareja_completada = any([
            nombre_pareja, apellido_pareja, sexo_pareja, fecha_nac_pareja, dni_pareja,
            ocupacion_pareja, cobertura_pareja, numero_socio_pareja, domicilio_pareja,
            localidad_pareja, celular_pareja, email_pareja, antecedentes_masculinos,
            antecedentes_personales, antecedentes_familiares, antecedentes_genitales,
            examen_fisico_pareja, cantidad_hijos, color_ojos_pareja, color_cabello_pareja,
            altura_pareja, etnia_pareja
        ])

        # Solo validar/guardar pareja en objetivos permitidos
        objetivo_permite_pareja = objetivo in ["propios", "ropa"]
        if not objetivo_permite_pareja:
            pareja_completada = False

        requeridos_femenino = [
            "apellido", "nombre", "dni", "fecha_nacimiento", "ocupacion",
            "cobertura_medica", "numero_socio", "domicilio", "localidad",
            "celular", "email", "color_ojos_pareja", "color_cabello_pareja",
            "altura_pareja", "etnia_pareja"
        ]
        requeridos_masculino = requeridos_femenino + [
            "antecedentes_masculinos", "antecedentes_personales",
            "antecedentes_familiares", "antecedentes_genitales",
            "examen_fisico", "cantidad_hijos"
        ]

        def marcar_invalidos(campos):
            for field in campos:
                if field in pareja_form.fields and not request.POST.get(field, "").strip():
                    pareja_form.fields[field].widget.attrs["class"] = "form-control invalid-border"

        # Reglas de pareja segun objetivo/sexo
        if pareja_obligatoria and not pareja_completada:
            messages.error(request, "Para el metodo ROPA debe completar los datos de la pareja femenina.")
            marcar_invalidos(requeridos_femenino + ["sexo"])
            return render(request, "main/consultas/primera_consulta.html", {
                "form": consulta_form,
                "pareja_form": pareja_form,
                "estudios_form": estudios_form,
                "paciente": paciente
            })

        if pareja_completada:
            if sexo_pareja not in ["M", "F"]:
                messages.error(request, "Seleccione sexo de la pareja (M o F).")
                marcar_invalidos(["sexo"])
                return render(request, "main/consultas/primera_consulta.html", {
                    "form": consulta_form,
                    "pareja_form": pareja_form,
                    "estudios_form": estudios_form,
                    "paciente": paciente
                })

            if objetivo == "ropa" and sexo_pareja != "F":
                messages.error(request, "Para el metodo ROPA la pareja debe ser femenina.")
                marcar_invalidos(["sexo"])
                return render(request, "main/consultas/primera_consulta.html", {
                    "form": consulta_form,
                    "pareja_form": pareja_form,
                    "estudios_form": estudios_form,
                    "paciente": paciente
                })

            if objetivo == "propios" and sexo_pareja != "M":
                messages.error(request, "Para gametos propios, si declara pareja debe ser masculina.")
                marcar_invalidos(["sexo"])
                return render(request, "main/consultas/primera_consulta.html", {
                    "form": consulta_form,
                    "pareja_form": pareja_form,
                    "estudios_form": estudios_form,
                    "paciente": paciente
                })

            campos_requeridos = requeridos_masculino if sexo_pareja == "M" else requeridos_femenino
            faltantes = [c for c in campos_requeridos if not request.POST.get(c, "").strip()]
            if faltantes:
                messages.error(request, "Complete todos los datos requeridos de la pareja antes de continuar.")
                marcar_invalidos(campos_requeridos)
                return render(request, "main/consultas/primera_consulta.html", {
                    "form": consulta_form,
                    "pareja_form": pareja_form,
                    "estudios_form": estudios_form,
                    "paciente": paciente
                })

        # Si objetivo no requiere pareja y no se cargo ningun dato, se permite continuar

        # --- Validar formularios ---
        if (
            consulta_form.is_valid()
            and (not pareja_completada or pareja_form.is_valid())
            and estudios_form.is_valid()
        ):
            pareja = None
            if pareja_completada:
                pareja = pareja_form.save()

            # Guardar la primera consulta
            consulta = consulta_form.save(commit=False)
            consulta.paciente = paciente
            consulta.medico = medico
            consulta.pareja = pareja
            consulta.save()

            # ---------- CREAR TRATAMIENTO ASOCIADO ----------
            try:
                from .models import Tratamiento
                
                # Crear el tratamiento con estado inicial "activo"
                tratamiento = Tratamiento.objects.create(
                    paciente=paciente,
                    medico=medico,
                    pareja=pareja,
                    estado='activo',  # Estado inicial
                    firma_paciente=False  # Sin firma inicialmente
                )
                messages.success(request, f"✅ Tratamiento #{tratamiento.id_tratamiento} creado correctamente.")
            except Exception as e:
                messages.error(request, f"⚠️ Error al crear el tratamiento: {str(e)}")
                # Aunque falle el tratamiento, continuamos con el flujo


             # ---------- 🔹 INTEGRACIÓN CON API DE PAGOS 🔹 ----------
            try:
                # TODO: reemplazar por cómo calculan el arancel de la primera consulta
                MONTO_PRIMERA_CONSULTA = 12000  # ejemplo para la facu

                if paciente.cobertura_medica:
                    pago_data = pagos_service.registrar_orden_pago(
                        id_paciente=paciente.id,
                        monto=MONTO_PRIMERA_CONSULTA,
                        id_obra=paciente.cobertura_medica
                    )

                    # pago_data viene algo así:
                    # {
                    #   "id": 45,
                    #   "id_obra": 3,
                    #   "id_paciente": 8,
                    #   "monto_total": 12000,
                    #   "monto_obra_social": 7200,
                    #   "monto_paciente": 4800
                    # }

                    consulta.pago_api_id = pago_data["id"]
                    consulta.save(update_fields=["pago_api_id"])

                    try:
                        OrdenPagoRegistro.objects.create(
                            tipo_evento="primera",
                            paciente=paciente,
                            medico=medico,
                            primera_consulta=consulta,
                            tratamiento=tratamiento if 'tratamiento' in locals() else None,

                            pago_api_id=pago_data["id"],

                            cobertura_medica_id=paciente.cobertura_medica,                 # o el campo real si es FK/ID
                            cobertura_medica_nombre=getattr(paciente, "cobertura_medica_nombre", "") or "",  # opcional si tenés texto
                            numero_socio=getattr(paciente, "numero_socio", "") or "",

                            monto_total=pago_data.get("monto_total", MONTO_PRIMERA_CONSULTA),
                            monto_obra_social=pago_data.get("monto_obra_social", 0),
                            monto_paciente=pago_data.get("monto_paciente", 0),
                            moneda="ARS",

                            estado="generada",
                            fecha_orden=timezone.now(),
                            respuesta_api=pago_data,
                        )
                    except Exception as e:
                        # No rompas el flujo clínico por analítica
                        messages.warning(request, f"⚠️ Orden creada en API pero no se pudo registrar localmente: {str(e)[:80]}")

                    messages.success(
                        request,
                        f"💰 Orden de pago #{pago_data['id']} generada: "
                        f"Obra social cubre {pago_data['monto_obra_social']}, "
                        f"paciente paga {pago_data['monto_paciente']}."
                    )
                else:
                    messages.warning(
                        request,
                        "⚠️ No se generó orden de pago porque el paciente no tiene obra social cargada."
                    )

            except Exception as e:
                # Para la facu está bueno mostrar que manejan errores de API pero no rompen el flujo clínico
                messages.warning(
                    request,
                    f"⚠️ La primera consulta se guardó, pero falló la generación de la orden de pago: {str(e)[:100]}"
                )


            # ---------- GENERAR ORDENES DE ESTUDIO ----------
            from .models import OrdenMedica
            import json
            
            medico_payload = {"nombre": f"{medico.nombre} {medico.apellido}", "dni": medico.dni}
            paciente_payload = {"nombre": f"{paciente.nombre} {paciente.apellido}", "dni": paciente.dni}
            firma_file = estudios_form.cleaned_data.get("firma_medico")

            sel_pre = estudios_form.cleaned_data.get("estudios_prequirurgicos") or []
            sel_hor = estudios_form.cleaned_data.get("estudios_hormonales") or []
            sel_gin = estudios_form.cleaned_data.get("estudios_ginecologicos") or []
            sel_sem = estudios_form.cleaned_data.get("estudios_semen") or []

            ordenes_generadas = 0
            ordenes_fallidas = 0
            
            # Estudios Prequirúrgicos
            if sel_pre:
                try:
                    print(f"[DEBUG] Intentando generar orden prequirúrgicos...")
                    respuesta = estudios_service.generar_orden_medica(
                        "estudios_prequirurgicos", medico_payload, paciente_payload, sel_pre, firma_file
                    )
                    
                    # Manejar respuesta con o sin URL
                    url_documento = respuesta.get('url') if isinstance(respuesta, dict) else None
                    
                    # Preparar respuesta para guardar (eliminar contenido binario)
                    respuesta_para_guardar = respuesta.copy() if isinstance(respuesta, dict) else {}
                    if 'pdf_content' in respuesta_para_guardar:
                        del respuesta_para_guardar['pdf_content']  # No se puede serializar bytes
                        respuesta_para_guardar['pdf_generado'] = True
                    
                    OrdenMedica.objects.create(
                        primera_consulta=consulta,
                        paciente=paciente,
                        medico=medico,
                        tipo_estudio='estudios_prequirurgicos',
                        determinaciones=json.dumps(sel_pre),
                        url_documento=url_documento,
                        respuesta_api=respuesta_para_guardar,
                        generada_exitosamente=True
                    )
                    ordenes_generadas += 1
                    print(f"[SUCCESS] Orden prequirúrgicos generada correctamente")
                    if not url_documento:
                        messages.info(request, "📄 Orden prequirúrgicos generada (PDF sin URL de descarga)")

                except Exception as e:
                    print(f"[ERROR] Fallo al generar orden prequirúrgicos: {e}")
                    OrdenMedica.objects.create(
                        primera_consulta=consulta,
                        paciente=paciente,
                        medico=medico,
                        tipo_estudio='estudios_prequirurgicos',
                        determinaciones=json.dumps(sel_pre),
                        generada_exitosamente=False,
                        error_mensaje=str(e)
                    )
                    ordenes_fallidas += 1
                    messages.warning(request, f"⚠️ Error al generar orden de estudios prequirúrgicos: {str(e)[:100]}")
            
            # Estudios Hormonales
            if sel_hor:
                try:
                    print(f"[DEBUG] Intentando generar orden hormonales...")
                    respuesta = estudios_service.generar_orden_medica(
                        "estudios_hormonales", medico_payload, paciente_payload, sel_hor, firma_file
                    )
                    
                    url_documento = respuesta.get('url') if isinstance(respuesta, dict) else None
                    
                    # Preparar respuesta para guardar
                    respuesta_para_guardar = respuesta.copy() if isinstance(respuesta, dict) else {}
                    if 'pdf_content' in respuesta_para_guardar:
                        del respuesta_para_guardar['pdf_content']
                        respuesta_para_guardar['pdf_generado'] = True
                    
                    OrdenMedica.objects.create(
                        primera_consulta=consulta,
                        paciente=paciente,
                        medico=medico,
                        tipo_estudio='estudios_hormonales',
                        determinaciones=json.dumps(sel_hor),
                        url_documento=url_documento,
                        respuesta_api=respuesta_para_guardar,
                        generada_exitosamente=True
                    )
                    ordenes_generadas += 1
                    print(f"[SUCCESS] Orden hormonales generada correctamente")
                    if not url_documento:
                        messages.info(request, "📄 Orden hormonales generada (PDF sin URL de descarga)")

                except Exception as e:
                    print(f"[ERROR] Fallo al generar orden hormonales: {e}")
                    OrdenMedica.objects.create(
                        primera_consulta=consulta,
                        paciente=paciente,
                        medico=medico,
                        tipo_estudio='estudios_hormonales',
                        determinaciones=json.dumps(sel_hor),
                        generada_exitosamente=False,
                        error_mensaje=str(e)
                    )
                    ordenes_fallidas += 1
                    messages.warning(request, f"⚠️ Error al generar orden de estudios hormonales: {str(e)[:100]}")
            
            # Estudios Ginecológicos
            if sel_gin:
                try:
                    print(f"[DEBUG] Intentando generar orden ginecológicos...")
                    respuesta = estudios_service.generar_orden_medica(
                        "estudios_ginecologicos", medico_payload, paciente_payload, sel_gin, firma_file
                    )
                    
                    url_documento = respuesta.get('url') if isinstance(respuesta, dict) else None
                    
                    # Preparar respuesta para guardar
                    respuesta_para_guardar = respuesta.copy() if isinstance(respuesta, dict) else {}
                    if 'pdf_content' in respuesta_para_guardar:
                        del respuesta_para_guardar['pdf_content']
                        respuesta_para_guardar['pdf_generado'] = True
                    
                    OrdenMedica.objects.create(
                        primera_consulta=consulta,
                        paciente=paciente,
                        medico=medico,
                        tipo_estudio='estudios_ginecologicos',
                        determinaciones=json.dumps(sel_gin),
                        url_documento=url_documento,
                        respuesta_api=respuesta_para_guardar,
                        generada_exitosamente=True
                    )
                    ordenes_generadas += 1
                    print(f"[SUCCESS] Orden ginecológicos generada correctamente")
                    if not url_documento:
                        messages.info(request, "📄 Orden ginecológicos generada (PDF sin URL de descarga)")

                except Exception as e:
                    print(f"[ERROR] Fallo al generar orden ginecológicos: {e}")
                    OrdenMedica.objects.create(
                        primera_consulta=consulta,
                        paciente=paciente,
                        medico=medico,
                        tipo_estudio='estudios_ginecologicos',
                        determinaciones=json.dumps(sel_gin),
                        generada_exitosamente=False,
                        error_mensaje=str(e)
                    )
                    ordenes_fallidas += 1
                    messages.warning(request, f"⚠️ Error al generar orden de estudios ginecológicos: {str(e)[:100]}")
            
            # Estudios de Semen
            if sel_sem:
                if sexo_pareja == "M":
                    try:
                        print(f"[DEBUG] Intentando generar orden semen...")
                        respuesta = estudios_service.generar_orden_medica(
                            "estudios_semen", medico_payload, paciente_payload, sel_sem, firma_file
                        )
                        
                        url_documento = respuesta.get('url') if isinstance(respuesta, dict) else None
                        
                        # Preparar respuesta para guardar
                        respuesta_para_guardar = respuesta.copy() if isinstance(respuesta, dict) else {}
                        if 'pdf_content' in respuesta_para_guardar:
                            del respuesta_para_guardar['pdf_content']
                            respuesta_para_guardar['pdf_generado'] = True
                        
                        OrdenMedica.objects.create(
                            primera_consulta=consulta,
                            paciente=paciente,
                            medico=medico,
                            tipo_estudio='estudios_semen',
                            determinaciones=json.dumps(sel_sem),
                            url_documento=url_documento,
                            respuesta_api=respuesta_para_guardar,
                            generada_exitosamente=True
                        )
                        ordenes_generadas += 1
                        print(f"[SUCCESS] Orden semen generada correctamente")
                        if not url_documento:
                            messages.info(request, "📄 Orden semen generada (PDF sin URL de descarga)")

                    except Exception as e:
                        print(f"[ERROR] Fallo al generar orden semen: {e}")
                        OrdenMedica.objects.create(
                            primera_consulta=consulta,
                            paciente=paciente,
                            medico=medico,
                            tipo_estudio='estudios_semen',
                            determinaciones=json.dumps(sel_sem),
                            generada_exitosamente=False,
                            error_mensaje=str(e)
                        )
                        ordenes_fallidas += 1
                        messages.warning(request, f"⚠️ Error al generar orden de estudios de semen: {str(e)[:100]}")
                else:
                    messages.warning(request, "Se ignoró 'Estudios de semen' porque la pareja no es masculina.")
            
            # Mensaje final
            if ordenes_generadas > 0:
                messages.success(request, f"✅ {ordenes_generadas} orden(es) médica(s) generada(s) correctamente.")
            if ordenes_fallidas > 0:
                messages.error(request, f"❌ {ordenes_fallidas} orden(es) fallaron. Revise los detalles arriba.")
            
            messages.success(request, "✅ Primera consulta registrada correctamente.")
            return redirect("main:mis_pacientes")

        else:
            # ⚠️ Mostrar alertas personalizadas cuando hay errores de validación
            if not consulta_form.is_valid():
                # Contar campos obligatorios vacíos
                campos_vacios = []
                for field_name, field in consulta_form.fields.items():
                    if field.required and not consulta_form.data.get(field_name, '').strip():
                        campos_vacios.append(field.label or field_name)
                
                if campos_vacios:
                    messages.error(request, f"⚠️ Complete los siguientes campos obligatorios: {', '.join(campos_vacios[:5])}")
                else:
                    messages.error(request, "⚠️ Hay errores en el formulario de Primera Consulta. Revise los campos marcados.")
            
            if pareja_completada and not pareja_form.is_valid():
                messages.error(request, "⚠️ Complete todos los datos de la pareja correctamente.")
            
            if estudios_form.errors.get("firma_medico"):
                messages.error(request, "⚠️ Falta la firma del médico para generar la orden.")
            if estudios_form.errors.get("estudios_semen"):
                messages.error(request, "⚠️ Debe seleccionar un estudio de semen cuando la pareja es masculina.")
    else:
        consulta_form = PrimeraConsultaForm()
        pareja_form = ParejaForm(instance=pareja_existente)
        estudios_form = EstudiosOrdenForm()

    return render(request, "main/consultas/primera_consulta.html", {
        "form": consulta_form,
        "pareja_form": pareja_form,
        "estudios_form": estudios_form,
        "paciente": medico,
        "paciente_act": paciente,
    })

def pagos_online(request):
    paciente_id = request.session.get("paciente_id")
    paciente = get_object_or_404(Persona, id=paciente_id)

    pagos_service = PagosAPIService()

    # --- DEUDA TOTAL ---
    try:
        if paciente.es_paciente():
            deuda_total = pagos_service.deuda_paciente(paciente.id)
        else:
            deuda_total = 79200
    except Exception:
        deuda_total = None

    pagos_pendientes = []
    pagos_pagados = []

    # --- PAGOS DEL GRUPO ---
    try:
        pagos_grupo = pagos_service.get_pagos_grupo()

        for pago in pagos_grupo:
            if pago.get("id_paciente") != paciente.id and not paciente.es_director_medico():
                continue  # Solo pagos de este paciente
            if paciente.es_paciente():
                if pago.get("estado_paciente") == "pagado":
                    pagos_pagados.append(pago)
                else:
                    pagos_pendientes.append(pago)
            else:
                # Directores médicos ven todos los pagos sin filtrar por estado
                if pago.get("estado_obra_social") == "pagado":
                    pagos_pagados.append(pago)
                else:
                    pagos_pendientes.append(pago)

    except Exception as e:
        messages.error(request, f"⚠️ No se pudieron obtener las órdenes de pago: {str(e)[:80]}")

    context = {
        "paciente": paciente,
        "deuda_total": deuda_total,
        "pagos_pendientes": pagos_pendientes,
        "pagos_pagados": pagos_pagados,   # 👈 NUEVO
    }

    return render(request, "main/pagos/pagos_online.html", context)

def pagar_orden_paciente(request, pago_id):
    """El paciente marca como pagada una orden (ej: después de pagar con TPV/MP)."""
    paciente_id = request.session.get("paciente_id")
    paciente = get_object_or_404(Persona, id=paciente_id)

    pagos_service = PagosAPIService()

    try:
        # 1) Verifico que el pago le pertenece
        pago = pagos_service.get_pago(pago_id)
        if pago.get("id_paciente") != paciente.id:
            messages.error(request, "❌ No tiene permiso para pagar esta orden.")
            return redirect("main:pagos_online")

        if pago.get("estado_paciente") == "pagado":
            messages.info(request, "ℹ️ Esta orden ya figura como pagada.")
            return redirect("main:pagos_online")

        # 2) Acá iría la integración real con pasarela de pago (MercadoPago, etc.)
        # Por ahora, para la facu, asumimos que el pago se concretó OK.

        result = pagos_service.actualizar_estado_pago(
            pago_id=pago_id,
            paciente_pagado=True,
            obra_social_pagada=False,
        )

        if result.get("status") == 200:
            messages.success(
                request,
                f"✅ Pago registrado correctamente. Orden #{pago_id} marcada como pagada."
            )
        else:
            messages.warning(
                request,
                "⚠️ La API de pagos no confirmó el pago. Intente nuevamente o contacte a la administración."
            )
        
        if result.get("status") == 200:
            # 1) Actualizar la orden local (si existe)
            orden = OrdenPagoRegistro.objects.filter(pago_api_id=pago_id).first()
            if orden:
                # podés mantener estado general o dejarlo como info
                orden.estado = "pagado_paciente"
                orden.save(update_fields=["estado"])

                # 2) Guardar evento
                PagoEvento.objects.create(
                    orden=orden,
                    registrado_por=paciente,
                    pagador="paciente",
                    exito=True,
                    status_api=result.get("status"),
                    mensaje="Paciente marcó como pagado",
                    estado_paciente="pagado",
                    estado_obra_social="",
                    fecha_evento=timezone.now(),
                    respuesta_api=result,
                )

            messages.success(request, f"✅ Pago registrado correctamente. Orden #{pago_id} marcada como pagada.")
        else:
            # también guardo evento fallido (si existe la orden local)
            orden = OrdenPagoRegistro.objects.filter(pago_api_id=pago_id).first()
            if orden:
                PagoEvento.objects.create(
                    orden=orden,
                    registrado_por=paciente,
                    pagador="paciente",
                    exito=False,
                    status_api=result.get("status"),
                    mensaje="API no confirmó pago del paciente",
                    fecha_evento=timezone.now(),
                    respuesta_api=result,
                )

            messages.warning(request, "⚠️ La API de pagos no confirmó el pago. Intente nuevamente o contacte a la administración.")

    except Exception as e:
        messages.error(request, f"❌ Error al registrar el pago: {str(e)[:100]}")

    return redirect("main:pagos_online")

def pagar_orden_obra_social(request, pago_id):
    """El Director Médico marca como pagada una orden por parte de la obra social."""

    # 1) Validar sesión
    director_id = request.session.get("paciente_id")
    director = get_object_or_404(Persona, id=director_id)

    # 2) Validar rol
    if not director.es_director_medico():
        messages.error(request, "❌ No tiene permisos para acceder a esta acción.")
        return redirect("main:dashboard")

    pagos_service = PagosAPIService()

    try:
        # 3) Obtener el pago
        pago = pagos_service.get_pago(pago_id)

        if pago.get("estado_obra_social") == "pagado":
            messages.info(request, "ℹ️ Esta orden ya fue marcada como pagada por la obra social.")
            return redirect(request.META.get("HTTP_REFERER", "main:dashboard"))

        # 4) Actualizar estado en la API
        result = pagos_service.actualizar_estado_pago(
            pago_id=pago_id,
            obra_social_pagada=True,
            paciente_pagado=False
        )

        # 5) Validar resultado
        if result.get("status") == 200:
            messages.success(
                request,
                f"🏥 La obra social fue marcada como pagadora del pago #{pago_id}."
            )
        else:
            messages.warning(
                request,
                "⚠️ La API no confirmó el pago de la obra social."
            )

        if result.get("status") == 200:
            orden = OrdenPagoRegistro.objects.filter(pago_api_id=pago_id).first()
            if orden:
                orden.estado = "pagado_obra_social"
                orden.save(update_fields=["estado"])

                PagoEvento.objects.create(
                    orden=orden,
                    registrado_por=director,
                    pagador="obra_social",
                    exito=True,
                    status_api=result.get("status"),
                    mensaje="Obra social marcada como pagada por Director Médico",
                    estado_paciente="",
                    estado_obra_social="pagado",
                    fecha_evento=timezone.now(),
                    respuesta_api=result,
                )

            messages.success(request, f"🏥 La obra social fue marcada como pagadora del pago #{pago_id}.")
        else:
            orden = OrdenPagoRegistro.objects.filter(pago_api_id=pago_id).first()
            if orden:
                PagoEvento.objects.create(
                    orden=orden,
                    registrado_por=director,
                    pagador="obra_social",
                    exito=False,
                    status_api=result.get("status"),
                    mensaje="API no confirmó pago de obra social",
                    fecha_evento=timezone.now(),
                    respuesta_api=result,
                )

            messages.warning(request, "⚠️ La API no confirmó el pago de la obra social.")

    except Exception as e:
        messages.error(request, f"❌ Error al actualizar pago: {str(e)[:100]}")

    return redirect(request.META.get("HTTP_REFERER", "main:dashboard"))


def registrar_segunda_consulta(request, paciente_id):
    """Vista para registrar la segunda consulta del paciente"""
    # Verificar autenticación
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        medico = Persona.objects.get(id=persona_id, activo=True)
        
        # Verificar que sea médico
        if not medico.es_medico():
            messages.error(request, 'Solo los médicos pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        from django.shortcuts import get_object_or_404
        from .models import Tratamiento, SegundaConsulta
        from .forms import SegundaConsultaForm
        
        paciente = get_object_or_404(Persona, id=paciente_id, activo=True)
        
        # Verificar que existe una primera consulta
        primera_consulta = paciente.consultas.first()
        if not primera_consulta:
            messages.error(request, 'El paciente no tiene una primera consulta registrada.')
            return redirect('main:mis_pacientes')
        
        # Obtener o crear tratamiento
        tratamiento = Tratamiento.objects.filter(
            paciente=paciente,
            medico=medico
        ).first()

        pagos_service = PagosAPIService()
        MONTO_SEGUNDA_CONSULTA = 10000

        if request.method == 'POST':
            form = SegundaConsultaForm(request.POST, request.FILES)
            
            if form.is_valid():
                segunda_consulta = form.save(commit=False)
                segunda_consulta.paciente = paciente
                segunda_consulta.medico = medico
                segunda_consulta.primera_consulta = primera_consulta
                segunda_consulta.tratamiento = tratamiento
                
                # ⚠️ VALIDACIÓN CRÍTICA: Si los óvocitos de la paciente no son viables, cancelar el tratamiento
                if not segunda_consulta.ovocitos_viables:
                    segunda_consulta.save()
                    
                    # Cancelar el tratamiento si existe
                    if tratamiento:
                        tratamiento.estado = 'cancelado'
                        tratamiento.save()
                        
                        messages.warning(
                            request,
                            f'⚠️ Tratamiento cancelado: Los óvocitos de {paciente.get_nombre_completo()} no son viables. '
                            f'No se pueden realizar procedimientos de fertilización sin óvocitos viables de la paciente.'
                        )
                    else:
                        messages.warning(
                            request,
                            f'⚠️ Segunda consulta registrada: Los óvocitos de {paciente.get_nombre_completo()} no son viables. '
                            f'No se puede continuar con el tratamiento.'
                        )
                    
                    return redirect('main:mis_pacientes')
                
                # Procesar fechas de revisiones seleccionadas
                fechas_revisiones = request.POST.get('fechas_revisiones', '')
                if fechas_revisiones:
                    from .models import Revision
                    from datetime import datetime
                    
                    fechas_list = [f.strip() for f in fechas_revisiones.split(',') if f.strip()]
                    segunda_consulta.cant_revisiones = len(fechas_list)
                    segunda_consulta.save()
                    
                    # Crear registros de Revision para cada fecha seleccionada
                    for fecha_str in fechas_list:
                        try:
                            fecha_obj = datetime.strptime(fecha_str, '%Y-%m-%d').date()
                            Revision.objects.create(
                                paciente=paciente,
                                medico=medico,
                                tratamiento=tratamiento,
                                fecha_revision=fecha_obj,
                                completada=False,
                                observaciones=None
                            )
                        except ValueError:
                            messages.warning(request, f'Fecha inválida ignorada: {fecha_str}')

                    # 🔹 INTEGRACIÓN PAGOS: generar orden de pago de la segunda consulta
                    try:
                        if getattr(paciente, "cobertura_medica", None):
                            pago_data = pagos_service.registrar_orden_pago(
                                id_paciente=paciente.id,
                                monto=MONTO_SEGUNDA_CONSULTA,
                                id_obra=paciente.cobertura_medica
                            )
                            segunda_consulta.pago_api_id = pago_data["id"]
                            segunda_consulta.save(update_fields=["pago_api_id"])

                            try:
                                OrdenPagoRegistro.objects.create(
                                    tipo_evento="segunda",
                                    paciente=paciente,
                                    medico=medico,
                                    segunda_consulta=segunda_consulta,
                                    tratamiento=tratamiento if 'tratamiento' in locals() else getattr(segunda_consulta, "tratamiento", None),

                                    pago_api_id=pago_data["id"],

                                    cobertura_medica_id=getattr(paciente, "cobertura_medica_id", None) or getattr(paciente, "cobertura_medica", None),
                                    cobertura_medica_nombre=str(getattr(paciente, "cobertura_medica", "") or ""),
                                    numero_socio=getattr(paciente, "numero_socio", "") or "",

                                    monto_total=pago_data.get("monto_total", MONTO_SEGUNDA_CONSULTA),
                                    monto_obra_social=pago_data.get("monto_obra_social", 0),
                                    monto_paciente=pago_data.get("monto_paciente", 0),
                                    moneda="ARS",

                                    estado="generada",
                                    fecha_orden=timezone.now(),
                                    respuesta_api=pago_data,
                                )
                            except Exception as e:
                                # No cortamos el flujo clínico por analítica
                                messages.warning(request, f"⚠️ Orden creada en API pero no se pudo registrar localmente: {str(e)[:80]}")

                            messages.success(
                                request,
                                f"💰 Orden de pago #{pago_data['id']} generada para la segunda consulta. "
                                f"Obra social: {pago_data['monto_obra_social']} · Paciente: {pago_data['monto_paciente']}."
                            )
                        else:
                            messages.warning(
                                request,
                                "⚠️ Segunda consulta registrada, pero no se generó orden de pago porque el paciente no tiene obra social asociada a la API."
                            )
                    except Exception as e:
                        messages.warning(
                            request,
                            f"⚠️ Segunda consulta registrada, pero falló la generación de la orden de pago: {str(e)[:100]}"
                        )

                    
                    messages.success(
                        request, 
                        f'✅ Segunda consulta registrada exitosamente. '
                        f'Se programaron {len(fechas_list)} revisión(es) para {paciente.get_nombre_completo()}'
                    )
                else:
                    segunda_consulta.save()
                    messages.success(request, f'✅ Segunda consulta registrada exitosamente para {paciente.get_nombre_completo()}')
                
                # Redirigir al detalle del tratamiento si existe
                if tratamiento:
                    return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento.id_tratamiento)
                else:
                    return redirect('main:mis_pacientes')
            else:
                messages.error(request, '❌ Por favor corrija los errores en el formulario.')
        else:
            form = SegundaConsultaForm()
        
        context = {
            'medico': medico,
            'paciente': medico,  # Para que base.html muestre la navegación del médico
            'paciente_tratamiento': paciente,  # Los datos del paciente real
            'primera_consulta': primera_consulta,
            'tratamiento': tratamiento,
            'form': form
        }
        
        return render(request, 'main/consultas/segunda_consulta.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

def registrar_revision(request, tratamiento_id):
    """Registrar una revisión realizada por el médico"""

    # Verificar autenticación
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        medico = Persona.objects.get(id=persona_id, activo=True)

        if not medico.es_medico():
            messages.error(request, 'Solo los médicos pueden acceder.')
            return redirect('main:dashboard')

        from .models import Tratamiento, Revision
        from .forms import RevisionForm

        tratamiento = get_object_or_404(
            Tratamiento.objects.select_related('paciente'),
            id_tratamiento=tratamiento_id,
            medico=medico
        )

        paciente = tratamiento.paciente

        # 🔍 Buscar la próxima revisión pendiente
        revision = Revision.objects.filter(
            tratamiento=tratamiento,
            paciente=paciente,
            completada=False
        ).order_by('fecha_revision').first()

        if not revision:
            messages.error(request, 'No hay revisiones pendientes.')
            return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento_id)

        if request.method == 'POST':
            form = RevisionForm(request.POST)
            if form.is_valid():
                revision.observaciones = form.cleaned_data['observaciones']
                revision.completada = True
                revision.fecha_realizacion = timezone.now()
                revision.medico = medico
                revision.save()

                # 🔹 GENERAR ORDEN DE PAGO AUTOMÁTICA
                # ================================
                pagos_service = PagosAPIService()
                MONTO_REVISION = 6000  # Ajustá este valor según tu regla de negocio

                try:
                    if getattr(paciente, "cobertura_medica", None):
                        pago_data = pagos_service.registrar_orden_pago(
                            id_paciente=paciente.id,
                            monto=MONTO_REVISION,
                            id_obra=paciente.cobertura_medica
                        )

                        # Guardar ID del pago en la revisión
                        revision.pago_api_id = pago_data["id"]
                        revision.save(update_fields=["pago_api_id"])

                        try:
                            OrdenPagoRegistro.objects.create(
                                tipo_evento="revision",
                                paciente=paciente,
                                medico=getattr(revision, "medico", None),     # si Revision tiene medico; si no, podés pasar el medico de sesión
                                revision=revision,
                                tratamiento=tratamiento,

                                pago_api_id=pago_data["id"],

                                cobertura_medica_id=getattr(paciente, "cobertura_medica_id", None) or getattr(paciente, "cobertura_medica", None),
                                cobertura_medica_nombre=str(getattr(paciente, "cobertura_medica", "") or ""),
                                numero_socio=getattr(paciente, "numero_socio", "") or "",

                                monto_total=pago_data.get("monto_total", MONTO_REVISION),
                                monto_obra_social=pago_data.get("monto_obra_social", 0),
                                monto_paciente=pago_data.get("monto_paciente", 0),
                                moneda="ARS",

                                estado="generada",
                                fecha_orden=timezone.now(),
                                respuesta_api=pago_data,
                            )
                        except Exception as e:
                            messages.warning(request, f"⚠️ Pago creado en API pero no se pudo registrar localmente: {str(e)[:80]}")

                        messages.success(
                            request,
                            f"💰 Orden de pago #{pago_data['id']} generada. "
                            f"Obra social cubre {pago_data['monto_obra_social']}, "
                            f"paciente paga {pago_data['monto_paciente']}."
                        )
                    else:
                        messages.warning(
                            request,
                            "⚠️ Revisión registrada, pero no se generó orden de pago "
                            "porque el paciente no tiene obra social configurada."
                        )

                except Exception as e:
                    messages.warning(
                        request,
                        f"⚠️ Revisión registrada, pero falló la generación del pago: {str(e)[:120]}"
                    )

                messages.success(request, 'Revisión registrada correctamente.')
                return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento_id)

        else:
            form = RevisionForm()

        return render(request, 'main/consultas/registrar_revision.html', {
            'medico': medico,
            'paciente': paciente,
            'tratamiento': tratamiento,
            'revision': revision,   # Mostrar fecha sugerida
            'form': form,
        })

    except Persona.DoesNotExist:
        request.session.flush()
        return redirect('main:login')

# BANCO DE SEMEN (API Grupo 4)
import os
import requests

def _post_to_criopreservacion(endpoint, body):
    """Helper para interactuar con la API externa de criopreservación."""
    url = f"https://bmcgxbtbcmlzoetyqajn.supabase.co/functions/v1/{endpoint}"
    headers = {
        "Content-Type": "application/json",
        "token": "token-grupo-8"
    }
    response = requests.post(url, json=body, headers=headers)
    return response.json()

def banco_semen(request):
    """Vista principal del banco de semen (solo operador de laboratorio)."""
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder al Banco de Semen.')
        return redirect('main:login')

    persona = Persona.objects.get(id=persona_id)
    if not persona.es_operador_laboratorio():
        messages.error(request, 'Acceso denegado: esta sección es solo para operadores de laboratorio.')
        return redirect('main:dashboard')

    return render(request, "main/banco/banco_semen.html", {"paciente": persona})

def crear_tanque(request):
    persona_id = request.session.get('paciente_id')
    persona = Persona.objects.get(id=persona_id)
    if not persona.es_operador_laboratorio():
        messages.error(request, 'Acceso denegado.')
        return redirect('main:dashboard')

    resultado = None
    if request.method == "POST":
        resultado = _post_to_criopreservacion("crear-tanque", {"group_id": 8})
        messages.info(request, resultado.get("message", "Error desconocido."))

    return render(request, "main/banco/crear_tanque.html", {"paciente": persona, "resultado": resultado})

def congelar_muestra(request):
    persona_id = request.session.get('paciente_id')
    persona = Persona.objects.get(id=persona_id)
    if not persona.es_operador_laboratorio():
        messages.error(request, 'Acceso denegado.')
        return redirect('main:dashboard')

    resultado = None
    if request.method == "POST":
        dni = request.POST.get("dni")
        resultado = _post_to_criopreservacion("congelar-semen", {"group_id": 4, "dni": dni})
        messages.info(request, resultado.get("message", "Error desconocido."))

    return render(request, "main/banco/congelar_muestra.html", {"paciente": persona, "resultado": resultado})

def descongelar_muestra(request):
    persona_id = request.session.get('paciente_id')
    persona = Persona.objects.get(id=persona_id)
    if not persona.es_operador_laboratorio():
        messages.error(request, 'Acceso denegado.')
        return redirect('main:dashboard')

    resultado = None
    if request.method == "POST":
        dni = request.POST.get("dni")
        resultado = _post_to_criopreservacion("descongelar-semen", {"group_id": 4, "dni": dni})
        messages.info(request, resultado.get("message", "Error desconocido."))

    return render(request, "main/banco/descongelar_muestra.html", {"paciente": persona, "resultado": resultado})

def verificar_muestra(request):
    persona_id = request.session.get('paciente_id')
    persona = Persona.objects.get(id=persona_id)
    if not persona.es_operador_laboratorio():
        messages.error(request, 'Acceso denegado.')
        return redirect('main:dashboard')

    resultado = None
    if request.method == "POST":
        dni = request.POST.get("dni")
        resultado = _post_to_criopreservacion("dni-tiene-muestra", {"group_id": 4, "dni": dni})
        messages.info(request, resultado.get("message", "Error desconocido."))

    return render(request, "main/banco/verificar_muestra.html", {"paciente": persona, "resultado": resultado})

def chatbot(request):
    paciente = None
    response_text = None

    # Obtener id guardado en sesión
    paciente_id = request.session.get("paciente_id")

    if paciente_id:
        paciente = Persona.objects.get(id=paciente_id)

    if request.method == "POST":
        user_message = request.POST.get("message")

        payload = {
            "patientId": paciente.id,
            "patientName": paciente.get_nombre_completo(),
            "birthDate": str(paciente.fecha_nacimiento),
            "gender": paciente.sexo,
            "messages": [
                {"role": "user", "parts": [{"text": user_message}]}
            ]
        }

        chatbot_token = os.getenv("CHATBOT_API_TOKEN", "")
        chatbot_url = os.getenv("CHATBOT_API_URL", "")
        if not chatbot_token or not chatbot_url:
            return JsonResponse({"error": "Chatbot no configurado para esta instalación."}, status=503)
        headers = {
            "Authorization": "Bearer " + chatbot_token,
            "Content-Type": "application/json"
        }

        r = requests.post(
            chatbot_url,
            json=payload,
            headers=headers
        )

        data = r.json()
        response_text = data.get("respuesta", "Error en el chatbot.")

    return render(request, "main/chatbot.html", {
        "paciente": paciente,
        "response": response_text
    })


OvocitoFormSet = inlineformset_factory(
    Puncion,
    Ovocito,
    form=OvocitoForm,
    extra=1,          # cuantos ovocitos querés mostrar por default
    can_delete=False
)

def registrar_puncion(request, tratamiento_id):
    # 1) Autenticación
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        operador = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 2) Permiso: solo operador de laboratorio
    if not operador.es_operador_laboratorio():
        messages.error(request, 'Solo los operadores de laboratorio pueden registrar punciones.')
        return redirect('main:dashboard')

    tratamiento = get_object_or_404(Tratamiento, id_tratamiento=tratamiento_id)
    paciente = tratamiento.paciente

    if request.method == "POST":
        p_form = PuncionForm(request.POST)
        # Creamos instancia "temporal" de punción (todavía no guardada)
        puncion = Puncion(
            tratamiento=tratamiento,
            paciente=paciente,
            operador=operador,
        )
        formset = OvocitoFormSet(request.POST, instance=puncion)

        if p_form.is_valid() and formset.is_valid():
            with transaction.atomic():
                # Guardar punción
                puncion.fecha = p_form.cleaned_data["fecha"]
                puncion.hora = p_form.cleaned_data["hora"]
                puncion.numero_quirofano = p_form.cleaned_data["numero_quirofano"]
                puncion.save()

                # Guardar ovocitos (identificador se genera en el save del modelo)
                ovocitos = formset.save(commit=False)
                for ov in ovocitos:
                    ov.puncion = puncion
                    ov.save()

            # 🔹 INTEGRAR API PAGOS — ORDEN AUTOMÁTICA DE PUNCIÓN
            # ================================================
            pagos_service = PagosAPIService()
            MONTO_PUNCION = 85000  # Ajustá el arancel según tu modelo económico

            try:
                if getattr(paciente, "cobertura_medica", None):
                    pago_data = pagos_service.registrar_orden_pago(
                        id_paciente=paciente.id,
                        monto=MONTO_PUNCION,
                        id_obra=paciente.cobertura_medica
                    )

                    # Guardar ID del pago generado
                    puncion.pago_api_id = pago_data["id"]
                    puncion.save(update_fields=["pago_api_id"])

                    try:
                        OrdenPagoRegistro.objects.create(
                            tipo_evento="puncion",
                            paciente=paciente,
                            medico=getattr(puncion, "medico", None) or medico,  # según cómo lo tengas
                            puncion=puncion,
                            tratamiento=tratamiento if 'tratamiento' in locals() else getattr(puncion, "tratamiento", None),

                            pago_api_id=pago_data["id"],

                            cobertura_medica_id=getattr(paciente, "cobertura_medica_id", None) or getattr(paciente, "cobertura_medica", None),
                            cobertura_medica_nombre=str(getattr(paciente, "cobertura_medica", "") or ""),
                            numero_socio=getattr(paciente, "numero_socio", "") or "",

                            monto_total=pago_data.get("monto_total", MONTO_PUNCION),
                            monto_obra_social=pago_data.get("monto_obra_social", 0),
                            monto_paciente=pago_data.get("monto_paciente", 0),
                            moneda="ARS",

                            estado="generada",
                            fecha_orden=timezone.now(),
                            respuesta_api=pago_data,
                        )
                    except Exception as e:
                        messages.warning(request, f"⚠️ Pago creado en API pero no se pudo registrar localmente: {str(e)[:80]}")

                    messages.success(
                        request,
                        f"💰 Orden de pago #{pago_data['id']} creada: "
                        f"Obra social cubre {pago_data['monto_obra_social']}, "
                        f"paciente paga {pago_data['monto_paciente']}."
                    )
                else:
                    messages.warning(
                        request,
                        "⚠️ Punción registrada, pero no se generó orden de pago "
                        "porque el paciente no tiene obra social configurada."
                    )

            except Exception as e:
                messages.warning(
                    request,
                    f"⚠️ Punción registrada, pero falló la generación del pago: {str(e)[:120]}"
                )

            messages.success(
                request,
                f"Punción registrada para {paciente.get_nombre_completo()} con {len(ovocitos)} ovocito(s)."
            )
            # Después podés redirigir a detalle_tratamiento o detalle de punción
            return redirect("main:detalle_tratamiento", tratamiento_id=tratamiento.id_tratamiento)

        else:
            messages.error(request, "Hay errores en el formulario. Revise los campos marcados.")
    else:
        p_form = PuncionForm()
        # Instancia "dummy" solo para que el formset se arme
        puncion = Puncion(tratamiento=tratamiento, paciente=paciente, operador=operador)
        formset = OvocitoFormSet(instance=puncion)

    return render(request, "main/punciones/registrar_puncion.html", {
        "paciente": operador,             # para base.html
        "operador": operador,
        "tratamiento": tratamiento,
        "paciente_tratamiento": paciente,
        "p_form": p_form,
        "formset": formset,
    })

#Funcionalidades director médico
def director_buscar_pacientes(request):
    usuario = Persona.objects.get(id=request.session["paciente_id"])

    q = request.GET.get("q", "")

    pacientes = Persona.objects.filter(rol__nombre__iexact="Paciente")

    if q:
        pacientes = pacientes.filter(
            Q(nombre__icontains=q) |
            Q(apellido__icontains=q) |
            Q(dni__icontains=q)
        )

    return render(request, "main/director/buscar_pacientes.html", {
        "paciente": usuario,   # EL DIRECTOR LOGUEADO → NAV CORRECTA
        "pacientes": pacientes,
        "q": q
    })

def director_historia_clinica(request, paciente_id):
    usuario = Persona.objects.get(id=request.session["paciente_id"])  # Director logueado
    paciente_objetivo = get_object_or_404(Persona, id=paciente_id)

    contexto = {
        "paciente": usuario,  # ← siempre el usuario logueado
        "paciente_objetivo": paciente_objetivo,  # ← paciente elegido

        "primera": PrimeraConsulta.objects.filter(paciente=paciente_objetivo).first(),
        "segundas": SegundaConsulta.objects.filter(paciente=paciente_objetivo),
        "tratamientos": Tratamiento.objects.filter(paciente=paciente_objetivo),
        "revisiones": Revision.objects.filter(paciente=paciente_objetivo),
        "ordenes": OrdenMedica.objects.filter(paciente=paciente_objetivo),
        "punciones": Puncion.objects.filter(paciente=paciente_objetivo),
        "ovocitos": Ovocito.objects.filter(puncion__paciente=paciente_objetivo),
    }

    return render(request, "main/director/historia_clinica.html", contexto)

from django.db.models import Q
from .models import Persona, Ovocito, Puncion, Tratamiento

def director_buscar_laboratorio(request):

    q_ovo = request.GET.get("ovocito", "").strip()
    q_pun = request.GET.get("puncion", "").strip()
    q_trat = request.GET.get("tratamiento", "").strip()

    # Ovocitos
    ovocitos = Ovocito.objects.select_related("puncion", "puncion__paciente")
    if q_ovo:
        ovocitos = ovocitos.filter(
            Q(identificador__icontains=q_ovo) |
            Q(puncion__paciente__dni__icontains=q_ovo)
        )

    # Punciones
    punciones = Puncion.objects.select_related("paciente", "tratamiento")
    if q_pun:
        punciones = punciones.filter(
            Q(id__icontains=q_pun) |
            Q(numero_quirofano__icontains=q_pun) |
            Q(paciente__dni__icontains=q_pun)
        )

    # Tratamientos
    tratamientos = Tratamiento.objects.select_related("paciente", "medico")
    if q_trat:
        tratamientos = tratamientos.filter(
            Q(id_tratamiento__icontains=q_trat) |
            Q(paciente__dni__icontains=q_trat)
        )

    return render(request, "main/director/buscar_laboratorio.html", {
        "ovocitos": ovocitos,
        "punciones": punciones,
        "tratamientos": tratamientos,
        "q_ovo": q_ovo,
        "q_pun": q_pun,
        "q_trat": q_trat,
    })

def director_detalle_ovocito(request, ovocito_id):
    ovocito = get_object_or_404(Ovocito, id=ovocito_id)
    return render(request, "main/director/ovocito_detalle.html", {"ovocito": ovocito})

def director_detalle_puncion(request, puncion_id):
    puncion = get_object_or_404(Puncion, id=puncion_id)
    return render(request, "main/director/puncion_detalle.html", {"puncion": puncion})

from django.core.paginator import Paginator
from django.db.models import Q
from .models import Ovocito

def ovocito_list(request):
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')

    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

    # Roles que pueden ver la lista global
    if not (usuario.es_operador_laboratorio() or usuario.es_director_medico() or usuario.es_medico()):
        messages.error(request, 'No tiene permisos para acceder a esta página.')
        return redirect('main:dashboard')

    # Base queryset
    qs = Ovocito.objects.select_related(
        "puncion__paciente",
        "puncion__tratamiento",
        "puncion__operador",
    ).order_by("-puncion__fecha", "-puncion__hora", "id")

    # Si es médico común, solo ve ovocitos de sus tratamientos
    if usuario.es_medico() and not (usuario.es_director_medico() or usuario.es_operador_laboratorio()):
        qs = qs.filter(puncion__tratamiento__medico=usuario)

    # Filtros
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "").strip()

    if q:
        qs = qs.filter(
            Q(identificador__icontains=q) |
            Q(puncion__paciente__nombre__icontains=q) |
            Q(puncion__paciente__apellido__icontains=q) |
            Q(puncion__paciente__dni__icontains=q)
        )

    if estado:
        qs = qs.filter(estado_actual=estado)

    # Paginación
    paginator = Paginator(qs, 25)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "paciente": usuario,  # para base.html
        "usuario": usuario,
        "page_obj": page_obj,
        "q": q,
        "estado": estado,
    }
    return render(request, "main/lista_ovocitos.html", context)


def guardar_ovocito(request, ovocito_id):
    ovocito = get_object_or_404(Ovocito, id=ovocito_id)
    api = OvocitosAPIService()

    respuesta = api.assign_ovocyte("1", ovocito.identificador)

    if "error" in respuesta:
        messages.error(request, respuesta["error"])
    else:
        messages.success(request, "Ovocito almacenado correctamente.")

    return redirect("main:detalle_ovocito", ovocito_id=ovocito.id)

def liberar_ovocito(request, ovocito_id):
    ovocito = get_object_or_404(Ovocito, id=ovocito_id)
    api = OvocitosAPIService()

    # Conseguir ubicación
    ubicacion = api.get_posicion("1", ovocito.identificador)

    if "error" in ubicacion:
        messages.error(request, "El ovocito no está almacenado.")
        return redirect("main:detalle_ovocito", ovocito_id=ovocito.id)

    tanque = ubicacion["tanque_id"]
    rack = ubicacion["rack_id"]

    respuesta = api.deallocate("1", ovocito.identificador, tanque, rack)

    if "error" in respuesta:
        messages.error(request, respuesta["error"])
    else:
        messages.success(request, "Ovocito liberado correctamente.")

    return redirect("main:detalle_ovocito", ovocito_id=ovocito.id)

def consultar_ovocito(request, ovocito_id):
    ovocito = get_object_or_404(Ovocito, id=ovocito_id)
    api = OvocitosAPIService()

    respuesta = api.get_posicion("1", ovocito.identificador)

    if "error" in respuesta:
        messages.error(request, "El ovocito no está en el banco.")
    else:
        messages.info(request, f"Ubicación: Tanque {respuesta['tanque_id']}, Rack {respuesta['rack_id']}, Posición {respuesta['numero_poscion']}")

    return redirect("main:detalle_ovocito", ovocito_id=ovocito.id)

from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from .models import Ovocito, OvocitoHistorial, Persona

def madurar_ovocito(request, ovocito_id):
    # 1) Login
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        operador = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 2) Permiso
    if not operador.es_operador_laboratorio():
        messages.error(request, 'Solo los operadores de laboratorio pueden iniciar la maduración.')
        return redirect('main:dashboard')

    # 3) Solo POST
    if request.method != "POST":
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo = get_object_or_404(Ovocito, id=ovocito_id)
    estado_prev = ovo.estado_actual

    if ovo.estado_actual != "inmaduro":
        messages.error(request, "El ovocito no puede madurar.")
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo.estado_actual = "madurando"
    ovo.save()

    OvocitoHistorial.objects.create(
        ovocito=ovo,
        accion="INICIAR_MADURACION",
        estado_anterior=estado_prev,
        estado_nuevo=ovo.estado_actual,
        operador=operador,
        nota="Inicio de maduración del ovocito."
    )

    messages.success(request, "Maduración iniciada.")
    return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from .models import Ovocito, OvocitoHistorial, Persona

def tratar_inmaduro(request, ovocito_id):
    # 1) Login
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        operador = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 2) Permiso: solo operador de laboratorio
    if not operador.es_operador_laboratorio():
        messages.error(request, 'Solo los operadores de laboratorio pueden realizar esta acción.')
        return redirect('main:dashboard')

    # 3) Solo POST
    if request.method != "POST":
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo = get_object_or_404(Ovocito, id=ovocito_id)
    estado_prev = ovo.estado_actual

    if ovo.estado_actual != "muy_inmaduro":
        messages.error(request, "El ovocito no puede tratarse como inmaduro.")
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo.estado_actual = "inmaduro"
    ovo.save()

    OvocitoHistorial.objects.create(
        ovocito=ovo,
        accion="TRATAR_COMO_INMADURO",
        estado_anterior=estado_prev,
        estado_nuevo=ovo.estado_actual,
        operador=operador,
        nota=""
    )

    messages.success(request, "Ovocito tratado como inmaduro.")
    return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)


from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from .models import Ovocito, OvocitoHistorial, Persona

def terminar_maduracion(request, ovocito_id):
    # 1) Login
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        operador = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 2) Permiso
    if not operador.es_operador_laboratorio():
        messages.error(request, 'Solo los operadores de laboratorio pueden finalizar la maduración.')
        return redirect('main:dashboard')

    # 3) Solo POST
    if request.method != "POST":
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo = get_object_or_404(Ovocito, id=ovocito_id)
    estado_prev = ovo.estado_actual

    if ovo.estado_actual != "madurando":
        messages.error(request, "No puede finalizar la maduración.")
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo.estado_actual = "maduro"
    ovo.save()

    OvocitoHistorial.objects.create(
        ovocito=ovo,
        accion="TERMINAR_MADURACION",
        estado_anterior=estado_prev,
        estado_nuevo=ovo.estado_actual,
        operador=operador,
        nota="Finalización de maduración del ovocito."
    )

    messages.success(request, "Ovócito madurado correctamente.")
    return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from .models import Ovocito, OvocitoHistorial, Persona

def descartar_ovocito(request, ovocito_id):
    # 1) Login
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder.')
        return redirect('main:login')

    try:
        operador = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Su cuenta no está disponible.')
        return redirect('main:login')

    # 2) Permiso
    if not operador.es_operador_laboratorio():
        messages.error(request, 'Solo los operadores de laboratorio pueden descartar ovocitos.')
        return redirect('main:dashboard')

    # 3) Solo POST
    if request.method != "POST":
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo = get_object_or_404(Ovocito, id=ovocito_id)
    estado_prev = ovo.estado_actual

    if estado_prev == "descartado":
        messages.info(request, "El ovocito ya estaba descartado.")
        return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)

    ovo.estado_actual = "descartado"
    ovo.save()

    OvocitoHistorial.objects.create(
        ovocito=ovo,
        accion="DESCARTAR_OVOCITO",
        estado_anterior=estado_prev,
        estado_nuevo="descartado",
        operador=operador,
        nota="Ovocito descartado del sistema."
    )

    messages.success(request, "Ovocito descartado.")
    return redirect("main:detalle_ovocito", ovocito_id=ovocito_id)


def registrar_embrion(request, tratamiento_id):
    """Vista para registrar un embrión en un tratamiento"""
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')
    
    try:
        from .models import Embrion, Tratamiento, Ovocito
        from .forms import EmbrionForm
        from django.utils import timezone
        
        usuario = Persona.objects.get(id=persona_id, activo=True)
        
        if not usuario.es_operador_laboratorio():
            messages.error(request, 'Solo los operadores de laboratorio pueden registrar embriones.')
            return redirect('main:dashboard')
        
        tratamiento = get_object_or_404(Tratamiento, id_tratamiento=tratamiento_id)
        
        # Obtener ovocitos maduros del tratamiento
        ovocitos_disponibles = Ovocito.objects.filter(
            puncion__tratamiento=tratamiento,
            estado_actual='maduro',
            embriones__isnull=True,   # <- NO tiene embrion asociado
        ).distinct()
        
        if request.method == 'POST':
            form = EmbrionForm(request.POST)
            if form.is_valid():
                embrion = form.save(commit=False)
                embrion.tratamiento = tratamiento
                embrion.paciente = tratamiento.paciente
                embrion.operador = usuario
                
                # Si no es semen de pareja, buscar esperma compatible del banco
                if not embrion.semen_pareja:
                    try:
                        primera_consulta = tratamiento.paciente.consultas.first()
                        if primera_consulta and primera_consulta.fenotipo:
                            # El fenotipo ahora es JSONField, ya viene como dict
                            fenotipo = primera_consulta.fenotipo
                            
                            # Llamar a la API de gametos
                            gametos_service = GametosCompatibilidadAPIService()
                            resultado = gametos_service.buscar_esperma_compatible(
                                eye_color=fenotipo.get('eye_color', ''),
                                hair_color=fenotipo.get('hair_color', ''),
                                height=int(fenotipo.get('height', 170)),
                                ethnicity=fenotipo.get('ethnicity', '')
                            )
                            
                            if resultado['success']:
                                gamete_data = resultado['data']['gamete']
                                similarity = resultado['data']['similarity']
                                
                                # Agregar información del gameto al campo info_semen
                                gamete_info = f"""Gameto del Banco - ID: {gamete_data['id']}
                                Similitud: {similarity * 100:.1f}%
                                Fenotipo:
                                - Color de ojos: {gamete_data['phenotypes']['eye_color']}
                                - Color de cabello: {gamete_data['phenotypes']['hair_color']}
                                - Altura: {gamete_data['phenotypes']['height']} cm
                                - Etnia: {gamete_data['phenotypes']['ethnicity']}

                                {embrion.info_semen}"""
                                embrion.info_semen = gamete_info
                                
                                messages.info(
                                    request,
                                    f'Se reservó esperma compatible del banco con {similarity * 100:.1f}% de similitud.'
                                )
                            else:
                                messages.warning(
                                    request,
                                    f'No se pudo obtener esperma del banco: {resultado.get("detail", "Error desconocido")}. Se registró el embrión con la información proporcionada.'
                                )
                        else:
                            messages.warning(
                                request,
                                'No se encontró información de fenotipo en la primera consulta. No se pudo buscar esperma compatible.'
                            )
                    except Exception as e:
                        messages.warning(
                            request,
                            f'Error al buscar esperma compatible: {str(e)}. Se registró el embrión con la información proporcionada.'
                        )
                
                embrion.save()
                
                messages.success(
                    request,
                    f'Embrión {embrion.identificador} registrado exitosamente.'
                )
                return redirect('main:detalle_tratamiento', tratamiento_id=tratamiento.id_tratamiento)
            else:
                messages.error(request, 'Por favor corrija los errores en el formulario.')
        else:
            form = EmbrionForm()
        
        # Limitar opciones del select de ovocitos
        form.fields['ovocito'].queryset = ovocitos_disponibles
        
        context = {
            'paciente': usuario,
            'form': form,
            'tratamiento': tratamiento,
            'paciente_tratamiento': tratamiento.paciente,
            'ovocitos_disponibles': ovocitos_disponibles
        }
        
        return render(request, 'main/registrar_embrion.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from .models import Embrion, Persona
from .forms import SeguimientoEmbrionForm

def guardar_seguimiento_embrion(request, embrion_id):
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión.')
        return redirect('main:login')

    usuario = get_object_or_404(Persona, id=persona_id, activo=True)

    if not (usuario.es_operador_laboratorio() or usuario.es_director_medico()):
        messages.error(request, 'No tiene permisos para cargar seguimiento.')
        return redirect('main:dashboard')

    if request.method != "POST":
        return redirect("main:detalle_embrion", embrion_id=embrion_id)

    embrion = get_object_or_404(Embrion, id=embrion_id)

    seguimiento, _ = SeguimientoEmbrion.objects.get_or_create(
        embrion=embrion,
        defaults={"operador": usuario}
    )

    form = SeguimientoEmbrionForm(request.POST, instance=seguimiento)
    if form.is_valid():
        seg = form.save(commit=False)
        seg.operador = usuario
        seg.save()
        messages.success(request, "Seguimiento guardado.")
    else:
        messages.error(request, "Revisá los campos del seguimiento.")

    return redirect("main:detalle_embrion", embrion_id=embrion_id)


def embrion_list(request):
    '''Vista para listar todos los embriones del sistema'''
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')

    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

    # Solo operadores de laboratorio y directores médicos pueden acceder
    if not (usuario.es_operador_laboratorio() or usuario.es_director_medico()):
        messages.error(request, 'No tiene permisos para acceder a esta página.')
        return redirect('main:dashboard')

    from .models import Embrion
    from django.core.paginator import Paginator
    from django.db.models import Q

    # Base queryset
    qs = Embrion.objects.select_related(
        'paciente',
        'tratamiento',
        'operador',
        'ovocito__puncion'
    ).order_by('-fecha_fecundacion', '-creado_en')

    # Filtros
    q = request.GET.get('q', '').strip()
    estado = request.GET.get('estado', '').strip()
    tecnica = request.GET.get('tecnica', '').strip()
    calidad = request.GET.get('calidad', '').strip()

    if q:
        qs = qs.filter(
            Q(identificador__icontains=q) |
            Q(paciente__nombre__icontains=q) |
            Q(paciente__apellido__icontains=q) |
            Q(paciente__dni__icontains=q)
        )

    if estado:
        qs = qs.filter(estado=estado)
    
    if tecnica:
        qs = qs.filter(tecnica=tecnica)
    
    if calidad:
        qs = qs.filter(calidad=int(calidad))

    # Paginación
    paginator = Paginator(qs, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'paciente': usuario,  # para base.html
        'usuario': usuario,
        'page_obj': page_obj,
        'q': q,
        'estado': estado,
        'tecnica': tecnica,
        'calidad': calidad,
    }
    return render(request, 'main/lista_embriones.html', context)


def detalle_embrion(request, embrion_id):
    '''Vista para ver el detalle de un embrión'''
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')

    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

    # Solo operadores de laboratorio, médicos y directores médicos pueden acceder
    if not (usuario.es_operador_laboratorio() or usuario.es_medico() or usuario.es_director_medico()):
        messages.error(request, 'No tiene permisos para acceder a esta página.')
        return redirect('main:dashboard')

    from .models import Embrion
    
    try:
        embrion = Embrion.objects.select_related(
            'paciente',
            'tratamiento__medico',
            'operador',
            'ovocito__puncion'
        ).get(id=embrion_id)
    except Embrion.DoesNotExist:
        messages.error(request, 'Embrión no encontrado.')
        return redirect('main:embrion_list')

    seguimiento = SeguimientoEmbrion.objects.filter(embrion=embrion).first()
    form_seguimiento = SeguimientoEmbrionForm(instance=seguimiento)

    context = {
        'paciente': usuario,
        'usuario': usuario,
        'embrion': embrion,
        'puede_modificar': usuario.es_operador_laboratorio() or usuario.es_director_medico(),
        'seguimiento': seguimiento,
        'form_seguimiento': form_seguimiento,
    }
    return render(request, 'main/detalle_embrion.html', context)


def cambiar_estado_embrion(request, embrion_id):
    '''Vista para cambiar el estado de un embrión (transferir o descartar)'''
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')

    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

    # Solo operadores de laboratorio y directores médicos pueden cambiar estados
    if not (usuario.es_operador_laboratorio() or usuario.es_director_medico()):
        messages.error(request, 'No tiene permisos para realizar esta acción.')
        return redirect('main:dashboard')

    from .models import Embrion
    from django.utils import timezone
    
    try:
        embrion = Embrion.objects.get(id=embrion_id)
    except Embrion.DoesNotExist:
        messages.error(request, 'Embrión no encontrado.')
        return redirect('main:embrion_list')

    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        
        if nuevo_estado not in ['transferido', 'descartado']:
            messages.error(request, 'Estado inválido.')
            return redirect('main:detalle_embrion', embrion_id=embrion_id)
        
        # Verificar que el embrión esté en estado activo o criopreservado
        if embrion.estado not in ['activo', 'criopreservado']:
            messages.error(request, f'No se puede cambiar el estado de un embrión {embrion.get_estado_display()}.')
            return redirect('main:detalle_embrion', embrion_id=embrion_id)
        
        if nuevo_estado == 'transferido':
            if embrion.pgt_estado not in ('aprobado', 'no_requerido'):
                messages.error(request, "❌ No se puede transferir: PGT pendiente o no aprobado.")
                return redirect('main:detalle_embrion', embrion.id)
        
        estado_anterior = embrion.get_estado_display()
        embrion.estado = nuevo_estado
        embrion.fecha_cambio_estado = timezone.now()
        embrion.save()
        
        messages.success(request, f'El embrión {embrion.identificador} ha sido {embrion.get_estado_display().lower()}. Estado anterior: {estado_anterior}.')
        return redirect('main:detalle_embrion', embrion_id=embrion_id)
    
    return redirect('main:detalle_embrion', embrion_id=embrion_id)


def mis_tratamientos(request):
    '''Vista para que el paciente vea sus propios tratamientos'''
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')

    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
        
        # Solo pacientes pueden acceder
        if not usuario.es_paciente():
            messages.error(request, 'Solo los pacientes pueden acceder a esta página.')
            return redirect('main:dashboard')
        
        # Obtener todos los tratamientos del paciente
        tratamientos_qs = Tratamiento.objects.filter(
            paciente=usuario
        ).select_related('medico', 'pareja').order_by('-fecha_inicio')
        
        context = {
            'paciente': usuario,
            'usuario': usuario,
            'tratamientos': tratamientos_qs,
            'total_tratamientos': tratamientos_qs.count(),
        }
        
        return render(request, 'main/mis_tratamientos.html', context)
        
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

def cambiar_pgt_embrion(request, embrion_id):
    persona_id = request.session.get('paciente_id')
    if not persona_id:
        messages.error(request, 'Debe iniciar sesión para acceder a esta página.')
        return redirect('main:login')

    try:
        usuario = Persona.objects.get(id=persona_id, activo=True)
    except Persona.DoesNotExist:
        request.session.flush()
        messages.error(request, 'Sesión inválida. Por favor, inicie sesión nuevamente.')
        return redirect('main:login')

    if not (usuario.es_operador_laboratorio() or usuario.es_director_medico()):
        messages.error(request, 'No tiene permisos para realizar esta acción.')
        return redirect('main:dashboard')

    embrion = get_object_or_404(Embrion, id=embrion_id)

    if request.method != 'POST':
        return redirect('main:detalle_embrion', embrion_id=embrion_id)

    nuevo_pgt = request.POST.get('pgt_estado')
    if nuevo_pgt not in ['no_requerido', 'pendiente', 'aprobado', 'no_aprobado']:
        messages.error(request, 'Estado PGT inválido.')
        return redirect('main:detalle_embrion', embrion_id=embrion_id)

    # Regla extra opcional (pero lógica): si ya fue transferido, no tocar PGT
    if embrion.estado == 'transferido':
        messages.error(request, 'No se puede modificar el PGT de un embrión ya transferido.')
        return redirect('main:detalle_embrion', embrion_id=embrion_id)

    embrion.pgt_estado = nuevo_pgt
    # setear fecha automática cuando queda definido (aprobado/no_aprobado)
    if nuevo_pgt in ['aprobado', 'no_aprobado']:
        embrion.pgt_fecha = timezone.now().date()

    embrion.pgt_observaciones = request.POST.get('pgt_observaciones', '').strip() or None
    embrion.save()

    messages.success(request, f'PGT actualizado: {embrion.get_pgt_estado_display()}.')
    return redirect('main:detalle_embrion', embrion_id=embrion_id)