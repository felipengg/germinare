from django.contrib import admin
from .models import Rol, Persona


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    """Configuración del admin para el modelo Rol"""
    
    list_display = ['id', 'nombre', 'descripcion']
    search_fields = ['nombre']
    ordering = ['nombre']


@admin.register(Persona)
class PersonaAdmin(admin.ModelAdmin):
    """Configuración del admin para el modelo Persona"""
    
    list_display = [
        'dni', 'apellido', 'nombre', 'rol', 'sexo', 
        'mail', 'telefono', 'fecha_nacimiento', 
        'activo', 'fecha_registro'
    ]
    
    list_filter = ['rol', 'sexo', 'activo', 'fecha_registro']
    
    search_fields = ['dni', 'apellido', 'nombre', 'mail']
    
    readonly_fields = ['fecha_registro', 'fecha_actualizacion']
    
    fieldsets = (
        ('Rol', {
            'fields': ('rol',)
        }),
        ('Información Personal', {
            'fields': ('nombre', 'apellido', 'sexo', 'fecha_nacimiento', 'ocupacion')
        }),
        ('Identificación', {
            'fields': ('dni',)
        }),
        ('Contacto', {
            'fields': ('telefono', 'mail')
        }),
        ('Cobertura Médica (solo pacientes)', {
            'fields': ('cobertura_medica', 'nro_socio'),
            'classes': ('collapse',)
        }),
        ('Seguridad', {
            'fields': ('password',),
            'classes': ('collapse',),
            'description': 'La contraseña está hasheada por seguridad.'
        }),
        ('Estado y Metadatos', {
            'fields': ('activo', 'fecha_registro', 'fecha_actualizacion'),
            'classes': ('collapse',)
        }),
    )
    
    ordering = ['apellido', 'nombre']
    
    def get_readonly_fields(self, request, obj=None):
        """Hace el DNI y mail de solo lectura después de la creación"""
        if obj:  # Si es edición
            return self.readonly_fields + ['dni', 'mail']
        return self.readonly_fields
