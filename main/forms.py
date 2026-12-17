from django import forms
from .models import Persona, Rol, PrimeraConsulta, Pareja, SegundaConsulta, Revision, Puncion, Ovocito, Embrion
from .services import EstudiosAPIService, PagosAPIService

class LoginForm(forms.Form):
    """Formulario para el login de usuarios (pacientes y médicos)"""
    
    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese su email'
        })
    )
    
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese su contraseña'
        })
    )


class RegistroPacienteForm(forms.ModelForm):
    """Formulario para el registro de nuevos pacientes"""
    
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        min_length=8,
        help_text='Mínimo 8 caracteres'
    )   
    
    password_confirmacion = forms.CharField(
        label='Confirmar Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        help_text='Ingrese la misma contraseña para verificación'
    )

    cobertura_medica = forms.ChoiceField(
        label="Obra social",
        required=False,
    )
    
    class Meta:
        model = Persona
        fields = [
            'nombre', 'apellido', 'sexo', 'fecha_nacimiento',
            'ocupacion', 'telefono', 'mail', 'dni',
            'cobertura_medica', 'nro_socio', 'password'
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control'}),
            'sexo': forms.Select(attrs={'class': 'form-control'}),
            'fecha_nacimiento': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'ocupacion': forms.TextInput(attrs={'class': 'form-control'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'mail': forms.EmailInput(attrs={'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control'}),
            'cobertura_medica': forms.TextInput(attrs={'class': 'form-control'}),
            'nro_socio': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Cargar obras sociales desde la API
        service = PagosAPIService()
        try:
            obras = service.get_obras_sociales()
            choices = [("", "Sin obra social")]
            for o in obras:
                choices.append(
                    (str(o["id"]), f"{o['nombre']} ({o['sigla']})")
                )
        except Exception:
            # Si falla la API, al menos no rompemos el form
            choices = [("", "No disponible (error al cargar obras sociales)")]

        self.fields["cobertura_medica"].choices = choices
    
    def clean_dni(self):
        """Valida que el DNI no esté ya registrado"""
        dni = self.cleaned_data.get('dni')
        if dni and Persona.objects.filter(dni=dni).exists():
            raise forms.ValidationError('Ya existe una persona registrada con este DNI.')
        return dni
    
    def clean_mail(self):
        """Valida que el email no esté ya registrado"""
        mail = self.cleaned_data.get('mail')
        if mail and Persona.objects.filter(mail=mail).exists():
            raise forms.ValidationError('Ya existe una persona registrada con este email.')
        return mail
    
    def clean(self):
        """Valida que las contraseñas coincidan"""
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        password_confirmacion = cleaned_data.get('password_confirmacion')
        
        if password and password_confirmacion and password != password_confirmacion:
            raise forms.ValidationError('Las contraseñas no coinciden.')
        
        return cleaned_data
    
    def save(self, commit=True):
        """Guarda la persona con rol de paciente y contraseña hasheada"""
        persona = super().save(commit=False)
        
        # Asignar rol de paciente automáticamente
        rol_paciente, created = Rol.objects.get_or_create(
            nombre='Paciente',
            defaults={'descripcion': 'Paciente de la clínica de fertilidad'}
        )
        persona.rol = rol_paciente

        obra_id = self.cleaned_data.get("cobertura_medica") or None
        if obra_id:
            # Guardamos el ID numérico real de la API
            persona.cobertura_medica = int(obra_id)

            # Opcional: guardar nombre/sigla para mostrar sin volver a llamar
            # (si querés ser finito, podés cachear las obras o volver a llamarlas acá)
        else:
            persona.cobertura_medica = None
        
        # El método save del modelo se encargará de hashear la contraseña
        if commit:
            persona.save()
        return persona
    
class PrimeraConsultaForm(forms.ModelForm):
    # Campos adicionales para fenotipo estructurado
    COLOR_OJOS_CHOICES = [
        ('', '---Seleccione---'),
        ('brown', 'Marrón'),
        ('blue', 'Azul'),
        ('green', 'Verde'),
        ('hazel', 'Avellana'),
        ('gray', 'Gris'),
        ('amber', 'Ámbar'),
    ]
    
    COLOR_CABELLO_CHOICES = [
        ('', '---Seleccione---'),
        ('black', 'Negro'),
        ('brown', 'Castaño'),
        ('blonde', 'Rubio'),
        ('red', 'Pelirrojo'),
        ('gray', 'Gris'),
        ('white', 'Blanco'),
    ]
    
    ETNIA_CHOICES = [
        ('', '---Seleccione---'),
        ('caucasian', 'Caucásico'),
        ('african', 'Africano'),
        ('asian', 'Asiático'),
        ('hispanic', 'Hispano'),
        ('middle_eastern', 'Medio Oriente'),
        ('indigenous', 'Indígena'),
        ('mixed', 'Mixto'),
    ]
    
    color_ojos = forms.ChoiceField(
        choices=COLOR_OJOS_CHOICES,
        required=True,
        label='Color de Ojos',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    color_cabello = forms.ChoiceField(
        choices=COLOR_CABELLO_CHOICES,
        required=True,
        label='Color de Cabello',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    altura = forms.IntegerField(
        required=True,
        label='Altura (cm)',
        min_value=50,
        max_value=250,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'ej: 170'})
    )
    
    etnia = forms.ChoiceField(
        choices=ETNIA_CHOICES,
        required=True,
        label='Etnia',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = PrimeraConsulta
        exclude = ['paciente', 'medico', 'fecha', 'pareja', 'fenotipo']
        
    def __init__(self, *args, **kwargs):    
        super().__init__(*args, **kwargs)
        
        # Si estamos editando, cargar datos de fenotipo
        if self.instance and self.instance.pk and self.instance.fenotipo:
            fenotipo_data = self.instance.fenotipo
            if isinstance(fenotipo_data, dict):
                self.fields['color_ojos'].initial = fenotipo_data.get('eye_color', '')
                self.fields['color_cabello'].initial = fenotipo_data.get('hair_color', '')
                self.fields['altura'].initial = fenotipo_data.get('height', '')
                self.fields['etnia'].initial = fenotipo_data.get('ethnicity', '')
    
        obligatorios = [
            'objetivo',
            'observaciones_iniciales',
            'antecedentes_clinicos',
            'antecedentes_familiares',
            'antecedentes_ginecologicos',
            'edad_primera_menstruacion',
            'G', 'P', 'AB', 'EP',
            'examen_fisico',
            'estudios_prequirurgicos',
            'estudios_hormonales',
            'estudios_ginecologicos',
        ]

        for campo in obligatorios:
            if campo in self.fields:
                self.fields[campo].required = True
        
        for campo in self.fields:
            if campo not in obligatorios and campo not in ['color_ojos', 'color_cabello', 'altura', 'etnia']:
                self.fields[campo].required = False

        if 'estudios_semen' in self.fields:
                self.fields['estudios_semen'].required = False
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        
        # Construir el objeto JSON de fenotipo a partir de los campos individuales
        instance.fenotipo = {
            'eye_color': self.cleaned_data.get('color_ojos'),
            'hair_color': self.cleaned_data.get('color_cabello'),
            'height': self.cleaned_data.get('altura'),
            'ethnicity': self.cleaned_data.get('etnia'),
        }
        
        if commit:
            instance.save()
        return instance


class ParejaForm(forms.ModelForm):
    COLOR_OJOS_CHOICES = [
        ('', '---Seleccione---'),
        ('brown', 'Marron'),
        ('blue', 'Azul'),
        ('green', 'Verde'),
        ('hazel', 'Avellana'),
        ('gray', 'Gris'),
        ('amber', 'Ambar'),
    ]

    COLOR_CABELLO_CHOICES = [
        ('', '---Seleccione---'),
        ('black', 'Negro'),
        ('brown', 'Castano'),
        ('blonde', 'Rubio'),
        ('red', 'Pelirrojo'),
        ('gray', 'Gris'),
        ('white', 'Blanco'),
    ]

    ETNIA_CHOICES = [
        ('', '---Seleccione---'),
        ('caucasian', 'Caucasico'),
        ('african', 'Africano'),
        ('asian', 'Asiatico'),
        ('hispanic', 'Hispano'),
        ('middle_eastern', 'Medio Oriente'),
        ('indigenous', 'Indigena'),
        ('mixed', 'Mixto'),
    ]

    color_ojos_pareja = forms.ChoiceField(
        choices=COLOR_OJOS_CHOICES,
        required=False,
        label='Color de Ojos (pareja)',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    color_cabello_pareja = forms.ChoiceField(
        choices=COLOR_CABELLO_CHOICES,
        required=False,
        label='Color de Cabello (pareja)',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    altura_pareja = forms.IntegerField(
        required=False,
        label='Altura (cm) pareja',
        min_value=50,
        max_value=250,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'ej: 170'})
    )
    etnia_pareja = forms.ChoiceField(
        choices=ETNIA_CHOICES,
        required=False,
        label='Etnia (pareja)',
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Pareja
        fields = [
            'nombre', 'apellido', 'sexo', 'fecha_nacimiento', 'dni', 'ocupacion',
            'cobertura_medica', 'numero_socio', 'domicilio', 'localidad', 'celular',
            'email', 'antecedentes_masculinos', 'antecedentes_personales',
            'antecedentes_familiares', 'antecedentes_genitales', 'examen_fisico',
            'cantidad_hijos'
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control'}),
            'sexo': forms.Select(
                choices=[('', '---Seleccione---'),
                    ('F', 'Femenino'),
                    ('M', 'Masculino'),
                    ('O', 'Otro'),
                ],
                attrs={'class': 'form-control'}
            ),
            'fecha_nacimiento': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control'}),
            'ocupacion': forms.TextInput(attrs={'class': 'form-control'}),
            'cobertura_medica': forms.TextInput(attrs={'class': 'form-control'}),
            'numero_socio': forms.TextInput(attrs={'class': 'form-control'}),
            'domicilio': forms.TextInput(attrs={'class': 'form-control'}),
            'localidad': forms.TextInput(attrs={'class': 'form-control'}),
            'celular': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'antecedentes_masculinos': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'antecedentes_personales': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'antecedentes_familiares': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'antecedentes_genitales': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'examen_fisico': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'cantidad_hijos': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Todos los campos de pareja son OPCIONALES por defecto
        for field in self.fields.values():
            field.required = False
            # Marcar para poder ocultarlos/limpiarlos desde JS
            css_class = field.widget.attrs.get('class', 'form-control')
            field.widget.attrs['class'] = css_class
            field.widget.attrs['data-pareja-field'] = '1'

        # Cargar fenotipo previo si existe
        if self.instance and getattr(self.instance, "fenotipo", None):
            fenotipo = self.instance.fenotipo or {}
            self.fields['color_ojos_pareja'].initial = fenotipo.get('eye_color', '')
            self.fields['color_cabello_pareja'].initial = fenotipo.get('hair_color', '')
            self.fields['altura_pareja'].initial = fenotipo.get('height', '')
            self.fields['etnia_pareja'].initial = fenotipo.get('ethnicity', '')

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.fenotipo = {
            'eye_color': self.cleaned_data.get('color_ojos_pareja'),
            'hair_color': self.cleaned_data.get('color_cabello_pareja'),
            'height': self.cleaned_data.get('altura_pareja'),
            'ethnicity': self.cleaned_data.get('etnia_pareja'),
        }
        if commit:
            instance.save()
        return instance

class EstudiosOrdenForm(forms.Form):
    # MultipleChoice por cada tipo (opcionales)
    estudios_prequirurgicos = forms.MultipleChoiceField(
        required=False, widget=forms.SelectMultiple(attrs={"class": "form-control", "size": "6"})
    )
    estudios_hormonales = forms.MultipleChoiceField(
        required=False, widget=forms.SelectMultiple(attrs={"class": "form-control", "size": "6"})
    )
    estudios_ginecologicos = forms.MultipleChoiceField(
        required=False, widget=forms.SelectMultiple(attrs={"class": "form-control", "size": "6"})
    )
    estudios_semen = forms.MultipleChoiceField(
        required=False, widget=forms.SelectMultiple(attrs={"class": "form-control", "size": "6"})
    )

    # Firma (PNG). Será obligatoria si se selecciona al menos un estudio.
    firma_medico = forms.FileField(required=False, widget=forms.FileInput(attrs={"accept": "image/png"}))
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Importar el servicio de estudios
        from .services import EstudiosAPIService
        estudios_service = EstudiosAPIService()
        
        # Cargar opciones desde la API para cada tipo de estudio
        try:
            # Estudios prequirúrgicos
            pre = estudios_service.fetch_estudios("estudios_prequirurgicos")
            self.fields["estudios_prequirurgicos"].choices = [
                (e.get("nombre", ""), e.get("nombre", "")) for e in pre
            ]
        except Exception as e:
            print(f"[ERROR] No se pudieron cargar estudios prequirúrgicos: {e}")
            self.fields["estudios_prequirurgicos"].choices = []
        
        try:
            # Estudios hormonales
            hor = estudios_service.fetch_estudios("estudios_hormonales")
            self.fields["estudios_hormonales"].choices = [
                (e.get("nombre", ""), e.get("nombre", "")) for e in hor
            ]
        except Exception as e:
            print(f"[ERROR] No se pudieron cargar estudios hormonales: {e}")
            self.fields["estudios_hormonales"].choices = []
        
        try:
            # Estudios ginecológicos
            gin = estudios_service.fetch_estudios("estudios_ginecologicos")
            self.fields["estudios_ginecologicos"].choices = [
                (e.get("nombre", ""), e.get("nombre", "")) for e in gin
            ]
        except Exception as e:
            print(f"[ERROR] No se pudieron cargar estudios ginecológicos: {e}")
            self.fields["estudios_ginecologicos"].choices = []
        
        try:
            # Estudios de semen
            sem = estudios_service.fetch_estudios("estudios_semen")
            self.fields["estudios_semen"].choices = [
                (e.get("nombre", ""), e.get("nombre", "")) for e in sem
            ]
        except Exception as e:
            print(f"[ERROR] No se pudieron cargar estudios de semen: {e}")
            self.fields["estudios_semen"].choices = []

class CrearGrillaTurnosForm(forms.Form):
    DIA_SEMANA_CHOICES = [
        (0, 'Domingo'),
        (1, 'Lunes'),
        (2, 'Martes'),
        (3, 'Miércoles'),
        (4, 'Jueves'),
        (5, 'Viernes'),
        (6, 'Sábado'),
    ]

    dia_semana = forms.ChoiceField(choices=DIA_SEMANA_CHOICES, label='Día de la semana')
    hora_inicio = forms.TimeField(label='Hora inicio (HH:MM)', input_formats=['%H:%M'])
    hora_fin = forms.TimeField(label='Hora fin (HH:MM)', input_formats=['%H:%M'])

    def clean(self):
        cleaned = super().clean()
        hi = cleaned.get('hora_inicio')
        hf = cleaned.get('hora_fin')
        if hi and hf and hi >= hf:
            self.add_error('hora_fin', 'La hora fin debe ser mayor a la hora inicio.')
        return cleaned
    
# --- Administración de usuarios (para Admin) ---

class UsuarioCreateForm(forms.ModelForm):
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        min_length=8
    )
    cobertura_medica = forms.ChoiceField(
        label="Obra social",
        required=False,
    )

    class Meta:
        model = Persona
        fields = [
            "nombre","apellido","sexo","fecha_nacimiento","ocupacion",
            "telefono","mail","dni","cobertura_medica","nro_socio",
            "password","rol","activo"
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control'}),
            'sexo': forms.Select(attrs={'class': 'form-control'}),
            'fecha_nacimiento': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'ocupacion': forms.TextInput(attrs={'class': 'form-control'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'mail': forms.EmailInput(attrs={'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control'}),
            'cobertura_medica': forms.TextInput(attrs={'class': 'form-control'}),
            'nro_socio': forms.TextInput(attrs={'class': 'form-control'}),
            'rol': forms.Select(attrs={'class': 'form-control'}),
            'activo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rol"].queryset = Rol.objects.all().order_by("nombre")
        service = PagosAPIService()
        try:
            obras = service.get_obras_sociales()
            choices = [("", "Sin obra social")]
            for o in obras:
                choices.append(
                    (str(o["id"]), f"{o['nombre']} ({o['sigla']})")
                )
        except Exception:
            choices = [("", "No disponible (error al cargar obras sociales)")]

        self.fields["cobertura_medica"].choices = choices

    def save(self, commit=True):
        instance = super().save(commit=False)

        obra_id = self.cleaned_data.get("cobertura_medica") or None
        if obra_id:
            instance.cobertura_medica = int(obra_id)
        else:
            instance.cobertura_medica = None

        # si tu modelo Persona hace hash de password en save(), lo mantenés
        if commit:
            instance.save()
        return instance

    # Validaciones amigables (antes de que salte el unique de la DB)
    def clean_dni(self):
        dni = self.cleaned_data.get('dni')
        if dni and Persona.objects.filter(dni=dni).exists():
            raise forms.ValidationError('Ya existe una persona registrada con este DNI.')
        return dni

    def clean_mail(self):
        mail = self.cleaned_data.get('mail')
        if mail and Persona.objects.filter(mail=mail).exists():
            raise forms.ValidationError('Ya existe una persona registrada con este email.')
        return mail


class UsuarioUpdateForm(forms.ModelForm):
    class Meta:
        model = Persona
        fields = [
            "nombre","apellido","sexo","fecha_nacimiento","ocupacion",
            "telefono","mail","dni","cobertura_medica","nro_socio",
            "rol","activo"
        ]
        widgets = {
            "nombre":            forms.TextInput(attrs={"class": "form-control"}),
            "apellido":          forms.TextInput(attrs={"class": "form-control"}),
            "sexo":              forms.Select(attrs={"class": "form-control"}),
            "fecha_nacimiento":  forms.DateInput(format="%Y-%m-%d", attrs={"class": "form-control", "type": "date"}),
            "ocupacion":         forms.TextInput(attrs={"class": "form-control"}),
            "telefono":          forms.TextInput(attrs={"class": "form-control"}),
            "mail":              forms.EmailInput(attrs={"class": "form-control"}),
            "dni":               forms.TextInput(attrs={"class": "form-control"}),
            "cobertura_medica":  forms.TextInput(attrs={"class": "form-control"}),
            "nro_socio":         forms.TextInput(attrs={"class": "form-control"}),
            "rol":               forms.Select(attrs={"class": "form-control"}),
            "activo":            forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        service = EstudiosAPIService()

        # Cargar opciones desde la API G1
        for key in ("estudios_prequirurgicos", "estudios_hormonales", "estudios_ginecologicos", "estudios_semen"):
            opciones = service.fetch_estudios(key)  # ✅ ahora sí, llamamos al método
            self.fields[key].choices = [(o["nombre"], o["nombre"]) for o in opciones]

        # Ordenar roles como en Create
        self.fields["rol"].queryset = Rol.objects.all().order_by("nombre")

        # Refuerzo: aseguro 'form-control' en TODOS menos checkbox
        for name, field in self.fields.items():
            w = field.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = (w.attrs.get("class", "") + " form-check-input").strip()
            else:
                w.attrs["class"] = (w.attrs.get("class", "") + " form-control").strip()
            if name == "fecha_nacimiento":
                w.attrs.setdefault("type", "date")

    def clean(self):
        data = super().clean()

        # --- 1️⃣ Verificar si se seleccionó algún estudio ---
        hay_alguno = any(len(data.get(k) or []) > 0 for k in (
            "estudios_prequirurgicos",
            "estudios_hormonales",
            "estudios_ginecologicos",
            "estudios_semen",
        ))

        # ⚠️ Si seleccionó estudios → firma obligatoria
        if hay_alguno and not data.get("firma_medico"):
            self.add_error("firma_medico", "⚠️ Falta la firma del médico para generar la orden.")
            raise forms.ValidationError("Falta la firma del médico para generar la orden médica.")

        # --- 2️⃣ Verificar si la pareja es masculina y no hay estudios de semen ---
        request = getattr(self, "request", None)
        if request:
            sexo_pareja = request.POST.get("sexo", "").strip()
            if sexo_pareja == "M" and not data.get("estudios_semen"):
                self.add_error("estudios_semen", "⚠️ Debe seleccionar al menos un estudio de semen para parejas masculinas.")
                raise forms.ValidationError("Debe seleccionar al menos un estudio de semen para parejas masculinas.")

        return data
        

    # Validaciones que excluyen el propio registro
    def clean_dni(self):
        dni = self.cleaned_data.get('dni')
        if dni and Persona.objects.filter(dni=dni).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ya existe una persona registrada con este DNI.')
        return dni

    def clean_mail(self):
        mail = self.cleaned_data.get('mail')
        if mail and Persona.objects.filter(mail=mail).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ya existe una persona registrada con este email.')
        return mail


class SegundaConsultaForm(forms.ModelForm):
    """Formulario para registrar la segunda consulta"""
    
    class Meta:
        model = SegundaConsulta
        fields = [
            'resultados_prequirurgicos',
            'resultados_hormonales', 
            'resultados_ginecologicos',
            'resultados_semen',
            'ovocitos_viables',
            'ovocitos_pareja_viables',
            'semen_viable',
            'tipo_medicacion',
            'droga',
            'dosis',
            'duracion_tratamiento',
            'consentimiento_informado',
            'observaciones'
        ]
        widgets = {
            'resultados_prequirurgicos': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Ingrese los resultados de los estudios prequirúrgicos...'
            }),
            'resultados_hormonales': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Ingrese los resultados de los estudios hormonales...'
            }),
            'resultados_ginecologicos': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Ingrese los resultados de los estudios ginecológicos...'
            }),
            'resultados_semen': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Ingrese los resultados del análisis de semen...'
            }),
            'ovocitos_viables': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'ovocitos_pareja_viables': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'semen_viable': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'tipo_medicacion': forms.Select(attrs={
                'class': 'form-control'
            }),
            'droga': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Letrozol, Gonadotropinas, etc.'
            }),
            'dosis': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: 2.5mg diarios, 150 UI, etc.'
            }),
            'duracion_tratamiento': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: 5 días, 10-12 días, etc.'
            }),
            'consentimiento_informado': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.doc,.docx'
            }),
            'observaciones': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Observaciones adicionales...'
            })
        }
        labels = {
            'resultados_prequirurgicos': 'Resultados Estudios Prequirúrgicos',
            'resultados_hormonales': 'Resultados Estudios Hormonales',
            'resultados_ginecologicos': 'Resultados Estudios Ginecológicos',
            'resultados_semen': 'Resultados Análisis de Semen',
            'ovocitos_viables': 'Óvocitos de la Paciente Viables',
            'ovocitos_pareja_viables': 'Óvocitos de la Pareja Viables',
            'semen_viable': 'Semen Viable',
            'tipo_medicacion': 'Tipo de Medicación',
            'droga': 'Droga/Medicamento',
            'dosis': 'Dosis',
            'duracion_tratamiento': 'Duración del Tratamiento',
            'consentimiento_informado': 'Consentimiento Informado',
            'observaciones': 'Observaciones Adicionales'
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El consentimiento es obligatorio
        self.fields['consentimiento_informado'].required = True
        # Los demás campos de resultados son opcionales
        for field in ['resultados_prequirurgicos', 'resultados_hormonales', 
                      'resultados_ginecologicos', 'resultados_semen', 'observaciones']:
            self.fields[field].required = False
        # Los campos de viabilidad NO son obligatorios
        self.fields['ovocitos_viables'].required = False
        self.fields['ovocitos_pareja_viables'].required = False
        self.fields['semen_viable'].required = False
    
    def clean_consentimiento_informado(self):
        archivo = self.cleaned_data.get('consentimiento_informado')
        if not archivo:
            raise forms.ValidationError('Debe cargar el consentimiento informado del paciente.')
        return archivo


class RevisionForm(forms.ModelForm):
    """Formulario para registrar revisiones"""
    
    class Meta:
        model = Revision
        fields = ['observaciones']
        widgets = {
            'observaciones': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Ingrese las observaciones de la revisión...'
            })
        }
        labels = {
            'observaciones': 'Observaciones de la Revisión'
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['observaciones'].required = True


class RevisionForm(forms.ModelForm):
    """Formulario para registrar revisiones de seguimiento"""
    
    class Meta:
        model = Revision
        fields = ['observaciones']
        widgets = {
            'observaciones': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Ingrese las observaciones de la revisión...'
            })
        }
        labels = {
            'observaciones': 'Observaciones de la Revisión'
        }

class PuncionForm(forms.ModelForm):
    class Meta:
        model = Puncion
        fields = ["fecha", "hora", "numero_quirofano"]
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "hora": forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "numero_quirofano": forms.TextInput(attrs={"class": "form-control"}),
        }


class OvocitoForm(forms.ModelForm):
    class Meta:
        model = Ovocito
        fields = ["estado_inicial", "observaciones"]
        widgets = {
            "estado_inicial": forms.Select(attrs={"class": "form-control"}),
            "observaciones": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Observaciones (opcional)...",
            }),
        }

class OvocitoEstadoForm(forms.ModelForm):
    class Meta:
        model = Ovocito
        fields = ["estado_actual", "tiempo_maduracion_horas", "observaciones"]
        widgets = {
            "estado_actual": forms.Select(attrs={"class": "form-control"}),
            "tiempo_maduracion_horas": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.25",
                "min": "0"
            }),
            "observaciones": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Notas sobre maduración, descarte, etc."
            }),
        }
        labels = {
            "estado_actual": "Nuevo estado",
            "tiempo_maduracion_horas": "Tiempo de maduración (hs)",
            "observaciones": "Observaciones",
        }

class EmbrionForm(forms.ModelForm):
    """Formulario para registrar un embrión"""
    
    class Meta:
        model = Embrion
        fields = [
            'ovocito', 'semen_pareja', 'info_semen', 'tecnica',
            'calidad', 'fecha_fecundacion', 'observaciones'
        ]
        widgets = {
            'ovocito': forms.Select(attrs={'class': 'form-control'}),
            'semen_pareja': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'info_semen': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Detalles sobre el semen utilizado (calidad, procedencia, etc.)'
            }),
            'tecnica': forms.Select(attrs={'class': 'form-control'}),
            'calidad': forms.Select(attrs={'class': 'form-control'}),
            'fecha_fecundacion': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'observaciones': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Observaciones adicionales (opcional)'
            })
        }
        labels = {
            'ovocito': 'Ovocito utilizado',
            'semen_pareja': 'Semen de la pareja',
            'info_semen': 'Información del semen',
            'tecnica': 'Técnica de fecundación',
            'calidad': 'Calidad del embrión',
            'fecha_fecundacion': 'Fecha de fecundación',
            'observaciones': 'Observaciones'
        }

from django import forms
from .models import SeguimientoEmbrion

class SeguimientoEmbrionForm(forms.ModelForm):
    class Meta:
        model = SeguimientoEmbrion
        fields = ["se_embarazo", "se_ve_ecografia", "nacio_vivo", "causa_no_nace_vivo", "nota"]

    def clean(self):
        cleaned = super().clean()
        nacio_vivo = cleaned.get("nacio_vivo")
        causa = (cleaned.get("causa_no_nace_vivo") or "").strip()

        if nacio_vivo is False and not causa:
            self.add_error("causa_no_nace_vivo", "Indique la causa si no nació vivo.")
        return cleaned