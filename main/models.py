from time import timezone
from django.db import models
from django.contrib.auth.hashers import make_password
from django.db.models import Q
from django.core.validators import FileExtensionValidator


class Rol(models.Model):
    """Modelo para representar los roles de usuarios en el sistema"""
    
    nombre = models.CharField(max_length=50, unique=True, verbose_name='Nombre del Rol')
    descripcion = models.TextField(blank=True, verbose_name='Descripción')
    
    class Meta:
        verbose_name = 'Rol'
        verbose_name_plural = 'Roles'
        ordering = ['nombre']
    
    def __str__(self):
        return self.nombre


class Persona(models.Model):
    """Modelo general para representar personas en el sistema (pacientes, médicos, etc.)"""
    
    SEXO_CHOICES = [
        ('M', 'Masculino'),
        ('F', 'Femenino'),
        ('O', 'Otro'),
    ]
    
    # Rol
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, verbose_name='Rol')
    
    # Datos personales
    nombre = models.CharField(max_length=100, verbose_name='Nombre')
    apellido = models.CharField(max_length=100, verbose_name='Apellido')
    sexo = models.CharField(max_length=1, choices=SEXO_CHOICES, verbose_name='Sexo')
    fecha_nacimiento = models.DateField(verbose_name='Fecha de Nacimiento')
    ocupacion = models.CharField(max_length=150, blank=True, verbose_name='Ocupación')
    
    # Datos de contacto
    telefono = models.CharField(max_length=20, verbose_name='Teléfono')
    mail = models.EmailField(unique=True, verbose_name='Email')
    
    # Identificación
    dni = models.CharField(max_length=20, unique=True, verbose_name='DNI')
    
    # Cobertura médica (solo para pacientes)
    obra_social_nombre = models.CharField(max_length=150, null=True, blank=True)
    obra_social_sigla = models.CharField(max_length=20, null=True, blank=True)
    cobertura_medica = models.CharField(max_length=150, blank=True, null=True, verbose_name='Cobertura Médica')
    nro_socio = models.CharField(max_length=50, blank=True, null=True, verbose_name='Nro. de Socio')
    
    # Seguridad
    password = models.CharField(max_length=128, verbose_name='Contraseña')
    
    # Metadatos
    fecha_registro = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de Registro')
    fecha_actualizacion = models.DateTimeField(auto_now=True, verbose_name='Última Actualización')
    activo = models.BooleanField(default=True, verbose_name='Activo')
    
    class Meta:
        verbose_name = 'Persona'
        verbose_name_plural = 'Personas'
        ordering = ['apellido', 'nombre']
        indexes = [
            models.Index(fields=['dni']),
            models.Index(fields=['mail']),
            models.Index(fields=['rol']),
        ]
    
    def __str__(self):
        return f"{self.apellido}, {self.nombre} ({self.rol.nombre} - DNI: {self.dni})"
    
    def save(self, *args, **kwargs):
        # Hashear la contraseña si es nueva o ha cambiado
        if self.pk is None or not self.password.startswith('pbkdf2_'):
            self.password = make_password(self.password)
        super().save(*args, **kwargs)
    
    def get_nombre_completo(self):
        """Retorna el nombre completo de la persona"""
        return f"{self.nombre} {self.apellido}"
    
    def get_edad(self):
        """Calcula la edad de la persona"""
        from datetime import date
        today = date.today()
        return today.year - self.fecha_nacimiento.year - (
            (today.month, today.day) < (self.fecha_nacimiento.month, self.fecha_nacimiento.day)
        )
    
    def es_paciente(self):
        """Verifica si la persona es un paciente"""
        return self.rol.nombre.lower() == 'paciente'
    
    def es_medico(self):
        """Verifica si la persona es un médico"""
        return self.rol.nombre.lower() == 'medico'
    
    def es_director_medico(self):
        """Verifica si la persona es un director médico"""
        return self.rol.nombre.lower() == 'directormedico'
    
    def es_admin(self):
        """Verifica si la persona es un administrador"""
        return self.rol.nombre.lower() == 'admin'   
    
    def es_operador_laboratorio(self):
        """Verifica si la persona es un operador de laboratorio"""
        return self.rol.nombre.lower() == "operadorlaboratorio"
    
    @classmethod
    def listar_personas(cls, q: str = ""):
        """Devuelve el queryset de personas ordenado; si viene 'q', filtra por nombre, apellido, mail o DNI."""
        qs = cls.objects.all().order_by("apellido", "nombre")
        q = (q or "").strip()
        if q:
            qs = qs.filter(
                Q(apellido__icontains=q) |
                Q(nombre__icontains=q) |
                Q(mail__icontains=q) |
                Q(dni__icontains=q)
            )
        return qs
    

    
class Pareja(models.Model):
    """Modelo para representar la pareja de un paciente"""
    
    id_pareja = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, verbose_name='Nombre')
    apellido = models.CharField(max_length=100, verbose_name='Apellido')
    sexo = models.CharField(max_length=10, verbose_name='Sexo')
    fecha_nacimiento = models.DateField(verbose_name='Fecha de Nacimiento')
    dni = models.CharField(max_length=30, blank=True, null=True, verbose_name='DNI')
    ocupacion = models.CharField(max_length=150, blank=True, null=True, verbose_name='Ocupacion')
    cobertura_medica = models.CharField(max_length=150, blank=True, null=True, verbose_name='Cobertura Medica')
    numero_socio = models.CharField(max_length=100, blank=True, null=True, verbose_name='Numero de socio')
    domicilio = models.CharField(max_length=200, blank=True, null=True, verbose_name='Domicilio')
    localidad = models.CharField(max_length=150, blank=True, null=True, verbose_name='Localidad')
    celular = models.CharField(max_length=50, blank=True, null=True, verbose_name='Celular')
    email = models.EmailField(blank=True, null=True, verbose_name='Email')
    antecedentes_masculinos = models.TextField(blank=True, null=True, verbose_name='Antecedentes pareja masculina')
    antecedentes_personales = models.TextField(blank=True, null=True, verbose_name='Antecedentes personales')
    antecedentes_familiares = models.TextField(blank=True, null=True, verbose_name='Antecedentes familiares')
    antecedentes_genitales = models.TextField(blank=True, null=True, verbose_name='Antecedentes genitales')
    examen_fisico = models.TextField(blank=True, null=True, verbose_name='Examen fisico')
    cantidad_hijos = models.IntegerField(blank=True, null=True, verbose_name='Cantidad de hijos')
    fenotipo = models.JSONField(blank=True, null=True, help_text="Fenotipo declarado (ojos, cabello, altura, etnia)")
    
    def __str__(self):
        return f"{self.apellido}, {self.nombre}"


class PrimeraConsulta(models.Model):
    OBJETIVOS = [
        ('propios', 'Embarazo con gametos propios'),
        ('donante', 'Embarazo con donante de esperma'),
        ('ropa', 'Método ROPA'),
        ('preservacion', 'Preservación de óvulos'),
    ]

    # Relación con paciente y médico
    paciente = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name='consultas')
    medico = models.ForeignKey(Persona, on_delete=models.SET_NULL, null=True, related_name='consultas_realizadas')

    # --- Objetivo general ---
    objetivo = models.CharField(max_length=30, choices=OBJETIVOS)
    observaciones_iniciales = models.TextField(blank=True, null=True)

    # --- Datos médicos de la paciente ---
    antecedentes_clinicos = models.TextField(blank=True, null=True)
    fuma = models.BooleanField(default=False)
    pack_por_dia = models.CharField(max_length=50, blank=True, null=True)
    bebe = models.BooleanField(default=False)
    frecuencia_bebida = models.CharField(max_length=100, blank=True, null=True)
    drogas_recreativas = models.BooleanField(default=False)
    observaciones_drogas = models.TextField(blank=True, null=True)
    antecedentes_familiares = models.TextField(blank=True, null=True)
    antecedentes_ginecologicos = models.TextField(blank=True, null=True)
    edad_primera_menstruacion = models.IntegerField(blank=True, null=True)
    ciclo_regular = models.BooleanField(default=False)
    dias_duracion = models.IntegerField(blank=True, null=True)
    G = models.IntegerField(blank=True, null=True, verbose_name="Embarazos (G)")
    P = models.IntegerField(blank=True, null=True, verbose_name="Partos (P)")
    AB = models.IntegerField(blank=True, null=True, verbose_name="Abortos (AB)")
    EP = models.IntegerField(blank=True, null=True, verbose_name="Embarazos ectópicos (EP)")
    examen_fisico = models.TextField(blank=True, null=True)
    fenotipo = models.JSONField(blank=True, null=True, help_text="Almacena color de ojos, color de cabello, altura y etnia")

    # --- Registro de  pareja (opcionales) ---
    
    pareja = models.OneToOneField(Pareja, on_delete=models.SET_NULL, null=True, blank=True, related_name='consulta')

    # --- Estudios solicitados ---
    estudios_prequirurgicos = models.TextField(blank=True, null=True)
    estudios_hormonales = models.TextField(blank=True, null=True)
    estudios_ginecologicos = models.TextField(blank=True, null=True)
    estudios_semen = models.TextField(blank=True, null=True)

    pago_api_id = models.IntegerField(null=True, blank=True)
    

# Mantener alias para compatibilidad con código existente
Paciente = Persona


class Tratamiento(models.Model):
    """Modelo para representar tratamientos asociados a pacientes"""
    
    ESTADO_CHOICES = [
        ('activo', 'Activo'),
        ('en_proceso', 'En Proceso'),
        ('completado', 'Completado'),
        ('pausado', 'Pausado'),
        ('finalizado', 'Finalizado'),
        ('cancelado', 'Cancelado'),
    ]
    
    id_tratamiento = models.AutoField(primary_key=True)
    paciente = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name='tratamientos')
    medico = models.ForeignKey(Persona, on_delete=models.SET_NULL, null=True, related_name='tratamientos_realizados')
    pareja = models.ForeignKey(Pareja, on_delete=models.SET_NULL, null=True, blank=True, related_name='tratamientos')
    estado = models.CharField(
        max_length=20, 
        choices=ESTADO_CHOICES, 
        default='activo',
        verbose_name='Estado del Tratamiento'
    )
    causa_fin = models.TextField(
        blank=True,
        null=True,
        verbose_name='Causa de Finalización',
        help_text='Motivo por el cual se finalizó o canceló el tratamiento'
    )
    fecha_finalizacion = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name='Fecha de Finalización'
    )
    firma_paciente = models.BooleanField(default=False, verbose_name='Firma del Paciente')
    fecha_inicio = models.DateField(auto_now_add=True, verbose_name='Fecha de Inicio')
    
    class Meta:
        verbose_name = 'Tratamiento'
        verbose_name_plural = 'Tratamientos'
        ordering = ['-fecha_inicio']

    def __str__(self):
        return f"Tratamiento {self.id_tratamiento} - Paciente: {self.paciente.get_nombre_completo()} - Estado: {self.get_estado_display()}"
    
    def get_estado_clase_css(self):
        """Retorna la clase CSS para el badge del estado"""
        clases = {
            'activo': 'estado-activo',
            'en_proceso': 'estado-en-proceso',
            'completado': 'estado-completado',
            'pausado': 'estado-pausado',
            'finalizado': 'estado-finalizado',
            'cancelado': 'estado-cancelado',
        }
        return clases.get(self.estado, 'estado-activo')
    

class OrdenMedica(models.Model):
    """Modelo para guardar las órdenes médicas generadas"""
    
    TIPO_ESTUDIO_CHOICES = [
        ('estudios_prequirurgicos', 'Estudios Prequirúrgicos'),
        ('estudios_hormonales', 'Estudios Hormonales'),
        ('estudios_ginecologicos', 'Estudios Ginecológicos'),
        ('estudios_semen', 'Estudios de Semen'),
    ]
    
    # Relaciones
    primera_consulta = models.ForeignKey(
        PrimeraConsulta, 
        on_delete=models.CASCADE, 
        related_name='ordenes_medicas',
        verbose_name='Primera Consulta'
    )
    paciente = models.ForeignKey(
        Persona, 
        on_delete=models.CASCADE, 
        related_name='ordenes_medicas',
        verbose_name='Paciente'
    )
    medico = models.ForeignKey(
        Persona, 
        on_delete=models.SET_NULL, 
        null=True,
        related_name='ordenes_emitidas',
        verbose_name='Médico'
    )
    
    # Información de la orden
    tipo_estudio = models.CharField(
        max_length=50, 
        choices=TIPO_ESTUDIO_CHOICES,
        verbose_name='Tipo de Estudio'
    )
    determinaciones = models.TextField(
        verbose_name='Determinaciones',
        help_text='Lista de estudios específicos solicitados'
    )
    
    # Archivos y metadatos
    url_documento = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        verbose_name='URL del Documento',
        help_text='URL del PDF generado por la API'
    )
    respuesta_api = models.JSONField(
        blank=True,
        null=True,
        verbose_name='Respuesta de la API',
        help_text='Respuesta completa de la API de generación'
    )
    
    # Control
    fecha_generacion = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de Generación')
    generada_exitosamente = models.BooleanField(default=True, verbose_name='Generada Exitosamente')
    error_mensaje = models.TextField(blank=True, null=True, verbose_name='Mensaje de Error')
    
    class Meta:
        verbose_name = 'Orden Médica'
        verbose_name_plural = 'Órdenes Médicas'
        ordering = ['-fecha_generacion']
        indexes = [
            models.Index(fields=['paciente', '-fecha_generacion']),
            models.Index(fields=['primera_consulta']),
        ]
    
    def __str__(self):
        return f"Orden {self.get_tipo_estudio_display()} - {self.paciente.get_nombre_completo()} ({self.fecha_generacion.strftime('%d/%m/%Y')})"
    
    def get_determinaciones_lista(self):
        """Retorna las determinaciones como lista"""
        import json
        try:
            return json.loads(self.determinaciones) if isinstance(self.determinaciones, str) else self.determinaciones
        except:
            return self.determinaciones.split(',') if self.determinaciones else []


class SegundaConsulta(models.Model):
    """Modelo para la segunda consulta - Resultados de estudios y plan de estimulación"""
    
    TIPO_MEDICACION_CHOICES = [
        ('oral', 'Oral'),
        ('inyectable', 'Inyectable'),
        ('mixta', 'Mixta'),
    ]
    
    # Relaciones
    paciente = models.ForeignKey(
        Persona, 
        on_delete=models.CASCADE, 
        related_name='segundas_consultas',
        verbose_name='Paciente'
    )
    medico = models.ForeignKey(
        Persona, 
        on_delete=models.SET_NULL, 
        null=True,
        related_name='segundas_consultas_realizadas',
        verbose_name='Médico'
    )
    primera_consulta = models.ForeignKey(
        PrimeraConsulta,
        on_delete=models.CASCADE,
        related_name='seguimiento',
        verbose_name='Primera Consulta',
        help_text='Primera consulta asociada'
    )
    tratamiento = models.ForeignKey(
        Tratamiento,
        on_delete=models.CASCADE,
        related_name='segundas_consultas',
        verbose_name='Tratamiento',
        null=True,
        blank=True
    )
    
    # Resultados de estudios
    resultados_prequirurgicos = models.TextField(
        blank=True,
        null=True,
        verbose_name='Resultados Estudios Prequirúrgicos'
    )
    resultados_hormonales = models.TextField(
        blank=True,
        null=True,
        verbose_name='Resultados Estudios Hormonales'
    )
    resultados_ginecologicos = models.TextField(
        blank=True,
        null=True,
        verbose_name='Resultados Estudios Ginecológicos'
    )
    resultados_semen = models.TextField(
        blank=True,
        null=True,
        verbose_name='Resultados Análisis de Semen'
    )
    
    # Viabilidad
    ovocitos_viables = models.BooleanField(
        default=False,
        verbose_name='Óvocitos Paciente Viables'
    )
    ovocitos_pareja_viables = models.BooleanField(
        default=False,
        verbose_name='Óvocitos Pareja Viables',
        null=True,
        blank=True
    )
    semen_viable = models.BooleanField(
        default=False,
        verbose_name='Semen Viable'
    )
    
    # Plan de medicación para estimulación
    tipo_medicacion = models.CharField(
        max_length=20,
        choices=TIPO_MEDICACION_CHOICES,
        verbose_name='Tipo de Medicación'
    )
    droga = models.CharField(
        max_length=200,
        verbose_name='Droga/Medicamento'
    )
    dosis = models.CharField(
        max_length=100,
        verbose_name='Dosis'
    )
    duracion_tratamiento = models.IntegerField(
        verbose_name='Duración del Tratamiento (días)',
        help_text='Número de días que durará el tratamiento'
    )
    
    # Consentimiento informado
    consentimiento_informado = models.FileField(
        upload_to='consentimientos/',
        verbose_name='Consentimiento Informado',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'doc', 'docx', 'jpg', 'jpeg'])],
        help_text='Formatos permitidos: PDF, DOC, DOCX, JPG, JPEG'
    )
    
    # Observaciones adicionales
    observaciones = models.TextField(
        blank=True,
        null=True,
        verbose_name='Observaciones Adicionales'
    )
    
    # Cantidad de revisiones programadas
    cant_revisiones = models.IntegerField(
        default=0,
        verbose_name='Cantidad de Revisiones Programadas',
        help_text='Número de revisiones de seguimiento programadas para este tratamiento'
    )
    
    # Metadata
    fecha = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Fecha de Registro'
    )

    pago_api_id = models.IntegerField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Segunda Consulta'
        verbose_name_plural = 'Segundas Consultas'
        ordering = ['-fecha']
    
    def __str__(self):
        return f"Segunda Consulta - {self.paciente.get_nombre_completo()} ({self.fecha.strftime('%d/%m/%Y')})"


class Revision(models.Model):
    """Modelo para las revisiones de seguimiento del tratamiento
    
    Las revisiones se crean cuando el médico programa las fechas sugeridas en la segunda consulta.
    Inicialmente están con completada=False y sin observaciones.
    Cuando el paciente asiste y el médico realiza la revisión, se marca como completada.
    """
    
    # Relaciones
    paciente = models.ForeignKey(
        Persona,
        on_delete=models.CASCADE,
        related_name='revisiones',
        verbose_name='Paciente'
    )
    medico = models.ForeignKey(
        Persona,
        on_delete=models.SET_NULL,
        null=True,
        related_name='revisiones_realizadas',
        verbose_name='Médico'
    )
    tratamiento = models.ForeignKey(
        Tratamiento,
        on_delete=models.CASCADE,
        related_name='revisiones',
        verbose_name='Tratamiento'
    )
    
    # Datos de la revisión
    fecha_revision = models.DateField(
        verbose_name='Fecha Sugerida para Revisión',
        help_text='Fecha recomendada por el médico para realizar la revisión'
    )
    completada = models.BooleanField(
        default=False,
        verbose_name='Revisión Completada',
        help_text='Indica si la revisión ya fue realizada'
    )
    fecha_realizacion = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Fecha de Realización',
        help_text='Fecha y hora en que se completó la revisión'
    )
    observaciones = models.TextField(
        blank=True,
        null=True,
        verbose_name='Observaciones',
        help_text='Observaciones y notas de la revisión (se completan cuando se realiza)'
    )

    pago_api_id = models.IntegerField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Revisión'
        verbose_name_plural = 'Revisiones'
        ordering = ['-fecha_revision']
    
    def __str__(self):
        return f"Revisión - {self.paciente.get_nombre_completo()} ({self.fecha_revision.strftime('%d/%m/%Y')})"

from uuid import uuid4

class Puncion(models.Model):
    """Punción ovárica asociada a un tratamiento"""

    tratamiento = models.ForeignKey(
        Tratamiento,
        on_delete=models.CASCADE,
        related_name="punciones",
        verbose_name="Tratamiento"
    )
    paciente = models.ForeignKey(
        Persona,
        on_delete=models.CASCADE,
        related_name="punciones",
        verbose_name="Paciente"
    )
    operador = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="punciones_realizadas",
        verbose_name="Operador de laboratorio"
    )

    fecha = models.DateField(verbose_name="Fecha de la punción")
    hora = models.TimeField(verbose_name="Hora de la punción")
    numero_quirofano = models.CharField(max_length=20, verbose_name="N° de quirófano")
    pago_api_id = models.IntegerField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Punción"
        verbose_name_plural = "Punciones"
        ordering = ["-fecha", "-hora"]

    def __str__(self):
        return f"Punción {self.id} - {self.paciente.get_nombre_completo()} ({self.fecha} {self.hora})"


def generar_identificador_ovocito(puncion, nro_en_puncion: int) -> str:
    """
    OVO_aaaa-mm-dd_APE_NOM_nroEnPuncion_randomGlobal
    """
    fecha_str = puncion.fecha.strftime("%Y-%m-%d")
    apellido = puncion.paciente.apellido.upper()[:3]
    nombre = puncion.paciente.nombre.upper()[:3]
    random_str = uuid4().hex[:6].upper()   # irrepetible a nivel sistema

    return f"OVO_{fecha_str}_{apellido}_{nombre}_{nro_en_puncion}_{random_str}"


class Ovocito(models.Model):
    ESTADO_CHOICES = [
        ("muy_inmaduro", "Muy inmaduro"),
        ("inmaduro", "Inmaduro"),
        ("maduro", "Maduro"),
        ("descartado", "Descartado"),
    ]

    puncion = models.ForeignKey(
        Puncion,
        on_delete=models.CASCADE,
        related_name="ovocitos",
        verbose_name="Punción"
    )

    identificador = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Identificador OVO"
    )

    estado_inicial = models.CharField(
        max_length=20,
        choices=ESTADO_CHOICES,
        verbose_name="Estado inicial"
    )
    estado_actual = models.CharField(
        max_length=20,
        choices=ESTADO_CHOICES,
        verbose_name="Estado actual"
    )

    observaciones = models.TextField(
        blank=True,
        null=True,
        verbose_name="Observaciones"
    )

    tiempo_maduracion_horas = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        blank=True,
        null=True,
        verbose_name="Tiempo de maduración (hs)"
    )

    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ovocito"
        verbose_name_plural = "Ovocitos"
        ordering = ["id"]

    def __str__(self):
        return self.identificador

    def save(self, *args, **kwargs):
        # Generar identificador si aún no lo tiene
        if not self.identificador and self.puncion_id:
            nro_en_puncion = (
                Ovocito.objects.filter(puncion=self.puncion).count() + 1
            )
            self.identificador = generar_identificador_ovocito(
                self.puncion, nro_en_puncion
            )

        # Si no hay estado_actual, arranca igual al inicial
        if not self.estado_actual:
            self.estado_actual = self.estado_inicial

        super().save(*args, **kwargs)

class OvocitoHistorial(models.Model):
    ovocito = models.ForeignKey(
        "Ovocito",
        on_delete=models.CASCADE,
        related_name="historial"
    )
    fecha = models.DateTimeField(auto_now_add=True)

    accion = models.CharField(max_length=50)  # ej: "TRATAR_COMO_INMADURO"
    estado_anterior = models.CharField(max_length=30, blank=True, null=True)
    estado_nuevo = models.CharField(max_length=30, blank=True, null=True)

    # opcional pero muy útil
    operador = models.ForeignKey(
        "Persona",  # o settings.AUTH_USER_MODEL si usan User
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    nota = models.TextField(blank=True)

    def __str__(self):
        return f"{self.ovocito_id} {self.accion} {self.estado_anterior}->{self.estado_nuevo}"

def generar_identificador_embrion(tratamiento, nro_consecutivo: int) -> str:
    '''
    EMB_aaaa-mm-dd_APE_NOM_nroConsecutivo_randomGlobal
    '''
    from datetime import date
    fecha_str = date.today().strftime('%Y-%m-%d')
    apellido = tratamiento.paciente.apellido.upper()[:3]
    nombre = tratamiento.paciente.nombre.upper()[:3]
    random_str = uuid4().hex[:6].upper()

    return f'EMB_{fecha_str}_{apellido}_{nombre}_{nro_consecutivo}_{random_str}'


class Embrion(models.Model):
    """Modelo para representar un embrión resultado de la fecundación"""
    
    TECNICA_CHOICES = [
        ('FIV', 'FIV - Fecundación In Vitro'),
        ('ICSI', 'ICSI - Inyección Intracitoplasmática de Espermatozoides'),
    ]
    
    ESTADO_CHOICES = [
        ('activo', 'Activo'),
        ('descartado', 'Descartado'),
        ('criopreservado', 'Criopreservado'),
        ('transferido', 'Transferido'),
    ]
    
    CALIDAD_CHOICES = [
        (1, 'Calidad 1 - Excelente'),
        (2, 'Calidad 2 - Buena'),
        (3, 'Calidad 3 - Regular'),
        (4, 'Calidad 4 - Mala'),
        (5, 'Calidad 5 - Muy Mala'),
    ]
    
    identificador = models.CharField(max_length=100, unique=True, verbose_name='Identificador EMB')
    tratamiento = models.ForeignKey(Tratamiento, on_delete=models.CASCADE, related_name='embriones', verbose_name='Tratamiento')
    paciente = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name='embriones', verbose_name='Paciente')
    ovocito = models.ForeignKey(Ovocito, on_delete=models.PROTECT, related_name='embriones', verbose_name='Ovocito utilizado')
    operador = models.ForeignKey(Persona, on_delete=models.PROTECT, related_name='embriones_registrados', verbose_name='Operador de laboratorio')
    semen_pareja = models.BooleanField(default=True, verbose_name='Semen de la pareja')
    info_semen = models.TextField(verbose_name='Información del semen')
    tecnica = models.CharField(max_length=10, choices=TECNICA_CHOICES, verbose_name='Técnica de fecundación')
    calidad = models.IntegerField(choices=CALIDAD_CHOICES, verbose_name='Calidad del embrión')
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='activo', verbose_name='Estado del embrión')
    fecha_fecundacion = models.DateField(verbose_name='Fecha de fecundación')
    fecha_cambio_estado = models.DateTimeField(null=True, blank=True, verbose_name='Fecha de cambio de estado')
    observaciones = models.TextField(blank=True, null=True, verbose_name='Observaciones')
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    PGT_CHOICES = [
        ('no_requerido', 'No requerido'),
        ('pendiente', 'Pendiente'),
        ('aprobado', 'Aprobado'),
        ('no_aprobado', 'No aprobado'),
    ]

    pgt_estado = models.CharField(
        max_length=20,
        choices=PGT_CHOICES,
        default='pendiente',
        verbose_name='Estado PGT'
    )
    pgt_fecha = models.DateField(null=True, blank=True, verbose_name='Fecha PGT')
    pgt_observaciones = models.TextField(null=True, blank=True, verbose_name='Observaciones PGT')
    
    class Meta:
        verbose_name = 'Embrión'
        verbose_name_plural = 'Embriones'
        ordering = ['-fecha_fecundacion', 'identificador']
    
    def __str__(self):
        return f"{self.identificador} - {self.get_tecnica_display()} - Calidad {self.calidad}"
    
    def save(self, *args, **kwargs):
        if not self.identificador and self.tratamiento_id:
            nro_consecutivo = Embrion.objects.filter(tratamiento=self.tratamiento).count() + 1
            self.identificador = generar_identificador_embrion(self.tratamiento, nro_consecutivo)
        super().save(*args, **kwargs)

from django.db import models
from django.utils import timezone

class SeguimientoEmbrion(models.Model):
    embrion = models.OneToOneField(
        "Embrion",
        on_delete=models.CASCADE,
        related_name="seguimiento"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    se_embarazo = models.BooleanField(default=False)
    se_ve_ecografia = models.BooleanField(default=False)

    nacio_vivo = models.BooleanField(null=True, blank=True)  # None = no informado todavía
    causa_no_nace_vivo = models.TextField(blank=True)

    operador = models.ForeignKey("Persona", on_delete=models.SET_NULL, null=True, blank=True)
    nota = models.TextField(blank=True)

    class Meta:
        ordering = ["-updated_at"]


class OrdenPagoRegistro(models.Model):
    """
    Snapshot local de una orden de pago generada en la API externa.
    Pensado para analítica (Power BI): no se recalcula, se guarda tal cual llega.
    """

    # IDs / relaciones internas
    paciente = models.ForeignKey(
        "Persona",
        on_delete=models.PROTECT,
        related_name="ordenes_pago_registradas",
        db_index=True,
    )
    medico = models.ForeignKey(
        "Persona",
        on_delete=models.PROTECT,
        related_name="ordenes_pago_emitidas",
        null=True,
        blank=True,
        db_index=True,
    )
    primera_consulta = models.ForeignKey(
        "PrimeraConsulta",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ordenes_pago_registro",
        db_index=True,
    )
    segunda_consulta = models.ForeignKey(
        "SegundaConsulta",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ordenes_pago_registro",
        db_index=True,
    )
    revision = models.ForeignKey(
        "Revision",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ordenes_pago_registro",
        db_index=True,
    )
    tratamiento = models.ForeignKey(
        "Tratamiento",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ordenes_pago_registro",
        db_index=True,
    )
    puncion = models.ForeignKey(
        "Puncion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ordenes_pago_registro",
        db_index=True,
    )

    tipo_evento = models.CharField(
        max_length=20,
        choices=[("primera", "Primera consulta"), ("segunda", "Segunda consulta"), ("revision", "Revisión"), ("puncion", "Punción")],
        db_index=True,
    )

    # Identificador externo (API)
    pago_api_id = models.PositiveIntegerField(unique=True, db_index=True)

    # Cobertura / Obra social (guardamos ambos: id y texto por si cambia el catálogo)
    cobertura_medica_id = models.IntegerField(null=True, blank=True, db_index=True)
    cobertura_medica_nombre = models.CharField(max_length=120, blank=True, default="")
    numero_socio = models.CharField(max_length=50, blank=True, default="")

    # Importes (lo más útil para BI)
    monto_total = models.DecimalField(max_digits=12, decimal_places=2)
    monto_obra_social = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    monto_paciente = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    moneda = models.CharField(max_length=10, default="ARS")

    # Estado local (si después querés actualizarlo desde la API)
    estado = models.CharField(max_length=30, default="generada", db_index=True)

    # Timestamps
    fecha_orden = models.DateTimeField(default=timezone.now, db_index=True)  # “cuándo se generó”
    creado_en = models.DateTimeField(auto_now_add=True)

    # Respuesta cruda para auditoría/depuración (útil si la API agrega campos)
    respuesta_api = models.JSONField(null=True, blank=True)

    class Meta:
        verbose_name = "Orden de pago (registro)"
        verbose_name_plural = "Órdenes de pago (registros)"
        ordering = ["-fecha_orden"]

class PagoEvento(models.Model):
    """
    Un evento de pago sobre una orden (API).
    Ej: paciente marca como pagado / obra social marca como pagado.
    """

    orden = models.ForeignKey(
        "OrdenPagoRegistro",
        on_delete=models.CASCADE,
        related_name="eventos_pago",
        db_index=True,
    )

    # Quién lo registró y quién pagó
    registrado_por = models.ForeignKey(
        "Persona",
        on_delete=models.PROTECT,
        related_name="pagos_registrados",
        null=True,
        blank=True,
        db_index=True,
    )

    pagador = models.CharField(
        max_length=20,
        choices=[("paciente", "Paciente"), ("obra_social", "Obra social")],
        db_index=True,
    )

    # Resultado y estado
    exito = models.BooleanField(default=False, db_index=True)
    status_api = models.IntegerField(null=True, blank=True)
    mensaje = models.CharField(max_length=200, blank=True, default="")

    # Snapshot de estados (si la API los devuelve)
    estado_paciente = models.CharField(max_length=20, blank=True, default="")
    estado_obra_social = models.CharField(max_length=20, blank=True, default="")

    # Auditoría
    fecha_evento = models.DateTimeField(default=timezone.now, db_index=True)
    respuesta_api = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-fecha_evento"]