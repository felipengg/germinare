def usuario_como_paciente(request):
    if request.user:
        return {"paciente": request.user}
    return {}


def revisiones_pendientes_sin_turno(request):
    """
    Context processor que verifica si el paciente tiene revisiones sin turno asignado.
    Esto se usa para mostrar el enlace "Revisiones" destacado en la navegación.
    Consulta la API de turnos para verificar si existe un turno en la fecha de cada revisión.
    """
    tiene_revisiones_sin_turno = False
    
    persona_id = request.session.get('paciente_id')
    if persona_id:
        try:
            from .models import Persona, Revision
            from .services import TurnosAPIService
            from datetime import datetime
            
            persona = Persona.objects.get(id=persona_id, activo=True)
            
            if persona.es_paciente():
                # Obtener revisiones pendientes
                revisiones_pendientes = Revision.objects.filter(
                    paciente=persona,
                    completada=False
                ).select_related('medico')
                
                if revisiones_pendientes.exists():
                    # Obtener turnos del paciente desde la API
                    turnos_service = TurnosAPIService()
                    turnos_response = turnos_service.obtener_turnos_paciente(persona.id)
                    
                    turnos_paciente = []
                    if turnos_response.get('success') and turnos_response.get('data'):
                        turnos_paciente = turnos_response['data']
                    
                    # Crear conjunto de fechas con turnos
                    fechas_con_turno = {}
                    for turno in turnos_paciente:
                        if isinstance(turno, dict):
                            # La API puede devolver 'fecha_turno' o 'fecha_hora'
                            fecha_campo = turno.get('fecha_turno') or turno.get('fecha_hora')
                            
                            if fecha_campo:
                                try:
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
                                    id_medico = int(turno.get('id_medico'))
                                    
                                    if fecha_turno not in fechas_con_turno:
                                        fechas_con_turno[fecha_turno] = []
                                    fechas_con_turno[fecha_turno].append(id_medico)
                                except (ValueError, AttributeError, TypeError):
                                    continue
                    
                    # Verificar si alguna revisión no tiene turno
                    for revision in revisiones_pendientes:
                        medicos_con_turno = fechas_con_turno.get(revision.fecha_revision, [])
                        if int(revision.medico.id) not in medicos_con_turno:
                            tiene_revisiones_sin_turno = True
                            break
        except:
            pass
    
    return {
        'tiene_revisiones_sin_turno': tiene_revisiones_sin_turno
    }
