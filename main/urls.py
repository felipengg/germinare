from django.urls import path
from . import views, views_admin

app_name = 'main'

urlpatterns = [
    path('', views.index, name='index'),
    path('registrarse/', views.registrar_paciente, name='registrar_paciente'),
    path('login/', views.login_paciente, name='login'),
    path('logout/', views.logout_paciente, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('turnos/', views.mis_turnos, name='mis_turnos'),
    path('revisiones/', views.mis_revisiones, name='mis_revisiones'),
    path('tratamientos/', views.mis_tratamientos, name='mis_tratamientos'),
    path('historia-clinica/', views.historia_clinica, name='historia_clinica'),
    path('ordenes-medicas/', views.ordenes_medicas, name='ordenes_medicas'),
    path('mis-pacientes/', views.mis_pacientes, name='mis_pacientes'),
    path('pacientes-sistema/', views.pacientes_sistema, name='pacientes_sistema'),
    path('terminos-medicos/', views.terminos_medicos_view, name='terminos_medicos'),
    path('estudios-disponibles/', views.estudios_disponibles_view, name='estudios_disponibles'),
    path('paciente/<int:paciente_id>/tratamientos/', views.tratamientos_paciente, name='tratamientos_paciente'),
    path('tratamiento/<int:tratamiento_id>/', views.detalle_tratamiento, name='detalle_tratamiento'),
    path('tratamiento/<int:tratamiento_id>/finalizar/', views.finalizar_tratamiento, name='finalizar_tratamiento'),
    path('paciente/<int:paciente_id>/primera-consulta/', views.registrar_primera_consulta, name='registrar_primera_consulta'),
    path('paciente/<int:paciente_id>/segunda-consulta/', views.registrar_segunda_consulta, name='registrar_segunda_consulta'),
    path('tratamiento/<int:tratamiento_id>/revision/', views.registrar_revision, name='registrar_revision'),
    path('tratamiento/<int:tratamiento_id>/revision/', views.registrar_revision, name='registrar_revision'),
    path("tratamiento/<int:tratamiento_id>/puncion/", views.registrar_puncion, name="registrar_puncion"),
    path("pagos-online/", views.pagos_online, name="pagos_online"),
    path("pagos-online/pagar/<int:pago_id>/", views.pagar_orden_paciente, name="pagar_orden_paciente"),
    path(
    "director/pago-obra-social/<int:pago_id>/",
    views.pagar_orden_obra_social,
    name="pagar_orden_obra_social"
    ),  
    path('tratamiento/<int:tratamiento_id>/registrar-embrion/', views.registrar_embrion, name='registrar_embrion'),
    path("embriones/<int:embrion_id>/seguimiento/", views.guardar_seguimiento_embrion, name="guardar_seguimiento_embrion"),
    path('embriones/<int:embrion_id>/pgt/', views.cambiar_pgt_embrion, name='cambiar_pgt_embrion'),

    #API ovocitos
    # Detalle del ovocito (pantalla principal)
    path("ovocito/<int:ovocito_id>/", views.detalle_ovocito, name="detalle_ovocito"),
    # ACCIONES del ovocito (-> ejecutan algo y vuelven al detalle)
    path("ovocito/<int:ovocito_id>/guardar/", views.guardar_ovocito, name="guardar_ovocito"),
    path("ovocito/<int:ovocito_id>/liberar/", views.liberar_ovocito, name="liberar_ovocito"),
    path("ovocito/<int:ovocito_id>/consultar/", views.consultar_ovocito, name="consultar_ovocito"),
    # ESTADOS BIOLÓGICOS
    path("ovocito/<int:ovocito_id>/madurar/", views.madurar_ovocito, name="madurar_ovocito"),
    path("ovocito/<int:ovocito_id>/tratar-inmaduro/", views.tratar_inmaduro, name="tratar_inmaduro"),

    path("ovocito/<int:ovocito_id>/terminar-maduracion/", views.terminar_maduracion, name="terminar_maduracion"),
    path("ovocito/<int:ovocito_id>/descartar/", views.descartar_ovocito, name="descartar_ovocito"),
    path("ovocitos/", views.ovocito_list, name="ovocito_list"),
    
    # Embriones
    path("embriones/", views.embrion_list, name="embrion_list"),
    path("embrion/<int:embrion_id>/", views.detalle_embrion, name="detalle_embrion"),
    path("embrion/<int:embrion_id>/cambiar-estado/", views.cambiar_estado_embrion, name="cambiar_estado_embrion"),
    
    path('medicos/<int:id_medico>/agenda/nueva/', views.crear_grilla_turnos_view, name='crear-grilla-turnos'),


    # API endpoints para gestión de turnos
    path('api/turnos/reservar/', views.reservar_turno_api, name='reservar_turno_api'),
    path('api/turnos/reservar-por-horario/', views.reservar_turno_por_horario_api, name='reservar_turno_por_horario_api'),
    path('api/turnos/disponibles/', views.obtener_turnos_disponibles_api, name='obtener_turnos_disponibles_api'),
    path('api/turnos/mis-turnos/', views.obtener_mis_turnos_api, name='obtener_mis_turnos_api'),
    path('api/turnos/cancelar/', views.cancelar_turno_api, name='cancelar_turno_api'),
    path('api/turnos/todos-libres/', views.obtener_todos_turnos_libres_api, name='obtener_todos_turnos_libres_api'),
    path('api/turnos/medico/<int:id_medico>/libres/', views.obtener_turnos_libres_medico_api, name='obtener_turnos_libres_medico_api'),
    path('api/turnos/medico/', views.obtener_turnos_medico_api, name='obtener_turnos_medico_api'),
    path('api/turnos/paciente/', views.obtener_turnos_paciente_api, name='obtener_turnos_paciente_api'),
    
    # API endpoints para pacientes - solicitar turnos
    path('api/medicos/', views.obtener_medicos_api, name='obtener_medicos_api'),
    
    # API endpoints para términos médicos CIE-10
    path('api/terminos-medicos/', views.buscar_terminos_medicos, name='buscar_terminos_medicos'),
    
    # API endpoints para estudios disponibles
    path('api/estudios/disponibles/', views.obtener_estudios_disponibles_api, name='obtener_estudios_disponibles_api'),
 
    #API Banco de Semen
    path("banco-semen/", views.banco_semen, name="banco_semen"),
    path("banco-semen/crear-tanque/", views.crear_tanque, name="crear_tanque"),
    path("banco-semen/congelar/", views.congelar_muestra, name="congelar_muestra"),
    path("banco-semen/descongelar/", views.descongelar_muestra, name="descongelar_muestra"),
    path("banco-semen/verificar/", views.verificar_muestra, name="verificar_muestra"),


    # Rutas para el panel de administración
    path("admin_panel/usuarios/", views_admin.admin_usuario_list, name="admin_usuario_list"),
    path("admin_panel/usuarios/nuevo/", views_admin.admin_usuario_create, name="admin_usuario_create"),
    path("admin_panel/usuarios/<int:pk>/editar/", views_admin.admin_usuario_update, name="admin_usuario_update"),

    # Director Médico
    path("director/historias/", views.director_buscar_pacientes, name="director_historias"),
    path("director/historias/<int:paciente_id>/", views.director_historia_clinica, name="director_historia_clinica"),
    path("director/historias/<int:paciente_id>/", views.director_historia_clinica, name="director_historia_detalle"),

    path("director/laboratorio/", views.director_buscar_laboratorio, name="director_laboratorio"),
    path("director/laboratorio/ovocito/<int:ovocito_id>/", views.director_detalle_ovocito, name="director_ovocito_detalle"),
    path("director/laboratorio/puncion/<int:puncion_id>/", views.director_detalle_puncion, name="director_puncion_detalle"),
 
    path(
        "director/laboratorio/",
        views.director_buscar_laboratorio,
        name="director_laboratorio",
    ),

    path(
        "director/laboratorio/ovocito/<int:ovocito_id>/",
        views.director_detalle_ovocito,
        name="director_detalle_ovocito",
    ),

    path(
        "director/laboratorio/puncion/<int:puncion_id>/",
        views.director_detalle_puncion,
        name="director_detalle_puncion",
    ),
    #API chatbot para paciente
    path("ayuda/", views.chatbot, name="chatbot")

]
