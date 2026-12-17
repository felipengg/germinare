"""
Servicios para interactuar con APIs externas
"""
import requests
import json
from django.conf import settings


class TurnosAPIService:
    """Servicio para manejar la comunicación con la API de turnos"""
    
    # URL base de la API de Supabase
    BASE_URL = 'https://ahlnfxipnieoihruewaj.supabase.co/functions/v1'
    
    def __init__(self):
        # Obtener el token de autorización desde settings
        self.auth_token = getattr(settings, 'TURNOS_API_TOKEN', None)
        
        # Headers comunes para todas las peticiones
        self.headers = {
            'Content-Type': 'application/json',
        }
        
        if self.auth_token:
            self.headers['Authorization'] = self.auth_token
    
    def crear_grilla_turnos(self, id_medico: int, hora_inicio: str, hora_fin: str, dia_semana: int):
        """
        POST /post_turnos  -> Crea turnos disponibles entre hora_inicio y hora_fin
        para el 'dia_semana' (0=Dom, 1=Lun, ..., 6=Sáb) en las próximas 5 semanas.
        """
        url = f'{self.BASE_URL}/post_turnos'
        payload = {
            'id_medico': id_medico,
            'hora_inicio': hora_inicio,  # 'HH:MM'
            'hora_fin': hora_fin,        # 'HH:MM'
            'dia_semana': dia_semana     # 0..6
        }
        try:
            resp = requests.post(url, json=payload, headers=self.headers, timeout=15)
            resp.raise_for_status()
            return {'success': True, 'data': resp.json() if resp.content else {}, 'status_code': resp.status_code}
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': 'Error al crear la grilla de turnos', 'detail': str(e)}
    
    def reservar_turno(self, id_paciente, id_turno):
        """
        Reserva un turno para un paciente
        
        Args:
            id_paciente (int): ID de la persona/paciente
            id_turno (int): ID del turno a reservar
            
        Returns:
            dict: Respuesta de la API o información del error
        """
        url = f'{self.BASE_URL}/reservar_turno'
        
        payload = {
            'id_paciente': id_paciente,
            'id_turno': id_turno
        }
        
        try:
            response = requests.patch(
                url,
                json=payload,
                headers=self.headers,
                timeout=10
            )
            
            # Verificar si la respuesta fue exitosa
            response.raise_for_status()
            
            return {
                'success': True,
                'data': response.json() if response.content else {},
                'status_code': response.status_code
            }
            
        except requests.exceptions.HTTPError as e:
            # Error HTTP (4xx, 5xx)
            error_detail = None
            try:
                error_detail = e.response.json()
            except:
                error_detail = e.response.text
                
            return {
                'success': False,
                'error': 'Error HTTP al reservar el turno',
                'detail': error_detail,
                'status_code': e.response.status_code
            }
            
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': 'No se pudo conectar con el servidor de turnos',
                'detail': 'Verifique su conexión a internet'
            }
            
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'La solicitud tardó demasiado tiempo',
                'detail': 'Intente nuevamente más tarde'
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al procesar la solicitud',
                'detail': str(e)
            }
    
    def obtener_turnos_disponibles(self, id_medico=None, fecha=None):
        """
        Obtiene los turnos disponibles (placeholder para futura implementación)
        
        Args:
            id_medico (int, optional): Filtrar por médico
            fecha (str, optional): Filtrar por fecha
            
        Returns:
            dict: Lista de turnos disponibles
        """
        # Esta función se implementará cuando tengas el endpoint correspondiente
        url = f'{self.BASE_URL}/turnos_disponibles'
        
        params = {}
        if id_medico:
            params['id_medico'] = id_medico
        if fecha:
            params['fecha'] = fecha
        
        try:
            response = requests.get(
                url,
                params=params,
                headers=self.headers,
                timeout=10
            )
            
            response.raise_for_status()
            
            return {
                'success': True,
                'data': response.json() if response.content else [],
                'status_code': response.status_code
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al obtener turnos disponibles',
                'detail': str(e)
            }
    
    def obtener_turnos_paciente(self, id_paciente):
        """
        Obtiene los turnos de un paciente específico (placeholder para futura implementación)
        
        Args:
            id_paciente (int): ID del paciente
            
        Returns:
            dict: Lista de turnos del paciente
        """
        # Esta función se implementará cuando tengas el endpoint correspondiente
        url = f'{self.BASE_URL}/turnos_paciente/{id_paciente}'
        
        try:
            response = requests.get(
                url,
                headers=self.headers,
                timeout=10
            )
            
            response.raise_for_status()
            
            return {
                'success': True,
                'data': response.json() if response.content else [],
                'status_code': response.status_code
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al obtener los turnos del paciente',
                'detail': str(e)
            }
    
    def obtener_turnos_medico(self, id_medico):
        """
        Obtiene todos los turnos de un médico (disponibles y ocupados)
        
        Args:
            id_medico (int): ID del médico
            
        Returns:
            dict: Lista de turnos del médico con información de disponibilidad
                  - Si id_paciente es null: turno libre
                  - Si id_paciente tiene valor: turno ocupado
        """
        url = f'{self.BASE_URL}/get_turnos_medico'
        
        params = {
            'id_medico': id_medico
        }
        
        try:
            response = requests.get(
                url,
                params=params,
                headers=self.headers,
                timeout=10
            )
            
            response.raise_for_status()
            
            # Parsear la respuesta JSON
            data = response.json() if response.content else []
            
            # Asegurarse de que data es una lista
            if not isinstance(data, list):
                # Si la respuesta no es una lista, intentar obtenerla de alguna clave común
                if isinstance(data, dict):
                    data = data.get('data', data.get('turnos', []))
                else:
                    data = []
            
            # Procesar los turnos para separar disponibles y ocupados
            turnos_libres = []
            turnos_ocupados = []
            
            for turno in data:
                if isinstance(turno, dict):  # Asegurarse de que sea un diccionario
                    if turno.get('id_paciente') is None:
                        turnos_libres.append(turno)
                    else:
                        turnos_ocupados.append(turno)
            
            return {
                'success': True,
                'data': data,
                'turnos_libres': turnos_libres,
                'turnos_ocupados': turnos_ocupados,
                'total_libres': len(turnos_libres),
                'total_ocupados': len(turnos_ocupados),
                'status_code': response.status_code
            }
            
        except requests.exceptions.HTTPError as e:
            error_detail = None
            try:
                error_detail = e.response.json()
            except:
                error_detail = e.response.text
                
            return {
                'success': False,
                'error': 'Error HTTP al obtener turnos del médico',
                'detail': error_detail,
                'status_code': e.response.status_code
            }
            
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': 'No se pudo conectar con el servidor de turnos',
                'detail': 'Verifique su conexión a internet'
            }
            
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'La solicitud tardó demasiado tiempo',
                'detail': 'Intente nuevamente más tarde'
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al obtener los turnos del médico',
                'detail': str(e)
            }
    
    def cancelar_turno(self, id_paciente, id_turno):
        """
        Cancela un turno reservado (placeholder para futura implementación)
        
        Args:
            id_paciente (int): ID del paciente
            id_turno (int): ID del turno a cancelar
            
        Returns:
            dict: Respuesta de la API
        """
        url = f'{self.BASE_URL}/cancelar_turno'
        
        payload = {
            'id_paciente': id_paciente,
            'id_turno': id_turno
        }
        
        try:
            response = requests.delete(
                url,
                json=payload,
                headers=self.headers,
                timeout=10
            )
            
            response.raise_for_status()
            
            return {
                'success': True,
                'data': response.json() if response.content else {},
                'status_code': response.status_code
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al cancelar el turno',
                'detail': str(e)
            }
    
    def obtener_turnos_libres_por_medico(self, id_medico):
        """
        Obtiene todos los turnos libres de un médico específico
        
        Args:
            id_medico (int): ID del médico
            
        Returns:
            dict: Turnos libres del médico
        """
        try:
            resultado = self.obtener_turnos_medico(id_medico)
            
            if resultado['success']:
                return {
                    'success': True,
                    'turnos': resultado['turnos_libres'],
                    'total': resultado['total_libres']
                }
            else:
                return resultado
                
        except Exception as e:
            return {
                'success': False,
                'error': 'Error al obtener turnos libres del médico',
                'detail': str(e)
            }
    
    def obtener_turnos_medico_fecha(self, id_medico, fecha):
        """
        Obtiene los turnos libres de un médico en una fecha específica
        
        Args:
            id_medico (int): ID del médico
            fecha (str): Fecha en formato YYYY-MM-DD
            
        Returns:
            dict: Turnos libres del médico en esa fecha
        """
        url = f'{self.BASE_URL}/get_medico_fecha'
        
        try:
            params = {
                'id_medico': id_medico,
                'fecha': fecha
            }
            
            response = requests.get(
                url,
                params=params,
                headers=self.headers,
                timeout=10
            )
            
            response.raise_for_status()
            
            data = response.json() if response.content else []
            
            if not isinstance(data, list):
                if isinstance(data, dict):
                    data = data.get('data', data.get('turnos', []))
                else:
                    data = []
            
            # Filtrar solo turnos libres
            turnos_libres = []
            for turno in data:
                if isinstance(turno, dict) and turno.get('id_paciente') is None:
                    turnos_libres.append(turno)
            
            return {
                'success': True,
                'turnos': turnos_libres,
                'total': len(turnos_libres),
                'status_code': response.status_code
            }
            
        except requests.exceptions.HTTPError as e:
            error_detail = None
            try:
                error_detail = e.response.json()
            except:
                error_detail = e.response.text
                
            return {
                'success': False,
                'error': 'Error HTTP al obtener turnos del médico en la fecha',
                'detail': error_detail,
                'status_code': e.response.status_code
            }
            
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': 'No se pudo conectar con el servidor de turnos',
                'detail': 'Verifique su conexión a internet'
            }
            
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'La solicitud tardó demasiado tiempo',
                'detail': 'Intente nuevamente más tarde'
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al obtener turnos del médico en la fecha',
                'detail': str(e)
            }
    
    def buscar_medico_con_horario_disponible(self, fecha, hora, lista_medicos):
        """
        Busca el primer médico que tenga disponible un horario específico
        
        Args:
            fecha (str): Fecha en formato YYYY-MM-DD
            hora (str): Hora en formato HH:MM
            lista_medicos (list): Lista de IDs de médicos para buscar
            
        Returns:
            dict: Información del turno encontrado o None
        """
        # Construir la fecha_hora completa en formato ISO (con timezone UTC)
        fecha_hora_buscada = f"{fecha}T{hora}:00+00:00"
        
        for id_medico in lista_medicos:
            resultado = self.obtener_turnos_medico_fecha(id_medico, fecha)
            
            if resultado['success']:
                # Buscar si hay un turno libre en ese horario exacto
                for turno in resultado['turnos']:
                    if turno.get('fecha_hora') == fecha_hora_buscada:
                        # Encontramos un turno disponible en ese horario
                        return {
                            'success': True,
                            'turno': turno,
                            'medico_id': id_medico
                        }
        
        # No se encontró ningún médico disponible en ese horario
        return {
            'success': False,
            'error': 'No hay médicos disponibles en ese horario'
        }
    
    def obtener_turnos_paciente(self, id_paciente):
        """
        Obtiene todos los turnos de un paciente
        
        Args:
            id_paciente (int): ID del paciente
            
        Returns:
            dict: Lista de turnos del paciente
        """
        url = f'{self.BASE_URL}/get_turnos_paciente'
        
        try:
            params = {
                'id_paciente': id_paciente
            }
            
            response = requests.get(
                url,
                params=params,
                headers=self.headers,
                timeout=10
            )
            
            response.raise_for_status()
            
            data = response.json() if response.content else []
            
            if not isinstance(data, list):
                if isinstance(data, dict):
                    data = data.get('data', data.get('turnos', []))
                else:
                    data = []
            
            return {
                'success': True,
                'data': data,
                'total': len(data),
                'status_code': response.status_code
            }
            
        except requests.exceptions.HTTPError as e:
            error_detail = None
            try:
                error_detail = e.response.json()
            except:
                error_detail = e.response.text
                
            return {
                'success': False,
                'error': 'Error HTTP al obtener turnos del paciente',
                'detail': error_detail,
                'status_code': e.response.status_code
            }
            
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': 'No se pudo conectar con el servidor de turnos',
                'detail': 'Verifique su conexión a internet'
            }
            
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'La solicitud tardó demasiado tiempo',
                'detail': 'Intente nuevamente más tarde'
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al obtener turnos del paciente',
                'detail': str(e)
            }
    
    def obtener_pacientes_medico(self, id_medico):
        """
        Obtiene todos los pacientes que tienen o tuvieron turnos con un médico específico
        
        Args:
            id_medico (int): ID del médico
            
        Returns:
            dict: Lista de pacientes únicos con información de sus turnos
        """
        # Primero obtenemos todos los turnos del médico
        resultado_turnos = self.obtener_turnos_medico(id_medico)
        
        if not resultado_turnos.get('success'):
            return resultado_turnos
        
        # Extraer turnos ocupados (los que tienen id_paciente)
        turnos_ocupados = resultado_turnos.get('turnos_ocupados', [])
        
        # Diccionario para agrupar turnos por paciente
        pacientes_dict = {}
        
        for turno in turnos_ocupados:
            id_paciente = turno.get('id_paciente')
            
            if id_paciente:
                if id_paciente not in pacientes_dict:
                    pacientes_dict[id_paciente] = {
                        'id_paciente': id_paciente,
                        'turnos': [],
                        'total_turnos': 0,
                        'ultimo_turno': None,
                        'proximo_turno': None
                    }
                
                pacientes_dict[id_paciente]['turnos'].append(turno)
                pacientes_dict[id_paciente]['total_turnos'] += 1
        
        # Convertir diccionario a lista
        pacientes = list(pacientes_dict.values())
        
        # Ordenar turnos de cada paciente por fecha y hora
        from datetime import datetime
        
        for paciente in pacientes:
            # Ordenar turnos por fecha_hora
            paciente['turnos'].sort(key=lambda t: t.get('fecha_hora', ''))
            
            # Identificar último turno y próximo turno
            now = datetime.now()
            turnos_pasados = []
            turnos_futuros = []
            
            for turno in paciente['turnos']:
                try:
                    fecha_hora_str = turno.get('fecha_hora', '')
                    
                    if fecha_hora_str:
                        # Parsear formato ISO 8601: '2025-11-10T09:20:00+00:00'
                        try:
                            # Intentar parsear con timezone
                            fecha_hora_turno = datetime.fromisoformat(fecha_hora_str.replace('+00:00', ''))
                        except:
                            # Si falla, intentar otros formatos
                            fecha_hora_turno = datetime.strptime(fecha_hora_str.split('T')[0], '%Y-%m-%d')
                        
                        if fecha_hora_turno < now:
                            turnos_pasados.append(turno)
                        else:
                            turnos_futuros.append(turno)
                except Exception:
                    # Si hay error parseando, agregar a futuros por defecto
                    turnos_futuros.append(turno)
            
            if turnos_pasados:
                paciente['ultimo_turno'] = turnos_pasados[-1]
            
            if turnos_futuros:
                paciente['proximo_turno'] = turnos_futuros[0]
        
        return {
            'success': True,
            'pacientes': pacientes,
            'total_pacientes': len(pacientes)
        }

class EstudiosAPIService:
    def __init__(self):
        # Base URL de la API
        self.API_BASE = "https://srlgceodssgoifgosyoh.supabase.co/functions/v1"

        # Endpoints para cada tipo de estudio
        self.ESTUDIOS_ENDPOINTS = {
            "estudios_prequirurgicos": f"{self.API_BASE}/get-orden-estudio-prequirurgico",
            "estudios_hormonales": f"{self.API_BASE}/estudio_hormonales",
            "estudios_ginecologicos": f"{self.API_BASE}/estudio_ginecologico",
            "estudios_semen": f"{self.API_BASE}/estudio_semen",
        }

    def fetch_estudios(self, tipo_key: str) -> list[dict]:
        """
        Devuelve una lista de estudios disponibles desde Supabase.
        Ejemplo de respuesta:
        [
            {"id": 1, "nombre": "LH"},
            {"id": 2, "nombre": "FSH"}
        ]
        """
        try:
            url = self.ESTUDIOS_ENDPOINTS.get(tipo_key)
            if not url:
                print(f"[ERROR] Tipo de estudio '{tipo_key}' no encontrado en ESTUDIOS_ENDPOINTS")
                return []
            
            print(f"[DEBUG] Obteniendo estudios de: {url}")
            r = requests.get(url, timeout=15)
            print(f"[DEBUG] Status code: {r.status_code}")
            r.raise_for_status()
            
            data = r.json()
            print(f"[DEBUG] Respuesta de {tipo_key}: {data}")
            
            # Verificar que sea una lista
            if not isinstance(data, list):
                print(f"[WARNING] La respuesta no es una lista: {type(data)}")
                # Intentar extraer de alguna clave común
                if isinstance(data, dict):
                    data = data.get('data', data.get('estudios', []))
            
            return data
        except requests.exceptions.HTTPError as e:
            print(f"[ERROR] HTTP Error al obtener estudios {tipo_key}: {e.response.status_code} - {e.response.text}")
            return []
        except requests.exceptions.RequestException as e:
            print(f"[ERROR] Request Error al obtener estudios {tipo_key}: {e}")
            return []
        except Exception as e:
            print(f"[ERROR] Error inesperado al obtener estudios {tipo_key}: {e}")
            return []

    def generar_orden_medica(self, tipo_key: str, medico: dict, paciente: dict,
                             determinaciones: list[str], firma_png_file) -> dict:
        """
        Envía un POST multipart/form-data a la API /generar_orden_medica.

        payload = {
            "medico": {"nombre": "...", "dni": "..."},
            "paciente": {"nombre": "...", "dni": "..."},
            "tipo_estudio": "estudios_hormonales",
            "determinaciones": [{"nombre": "LH"}, {"nombre": "FSH"}]
        }
        """
        url = f"{self.API_BASE}/generar_orden_medica"

        payload = {
            "medico": {"nombre": medico["nombre"], "dni": medico["dni"]},
            "paciente": {"nombre": paciente["nombre"], "dni": paciente["dni"]},
            "tipo_estudio": tipo_key,
            "determinaciones": [{"nombre": n} for n in determinaciones],
        }

        files = {
            "payload": (None, json.dumps(payload), "application/json"),
            "firma_medico": (
                getattr(firma_png_file, "name", "firma.png"),
                firma_png_file,
                "image/png"
            ),
        }

        try:
            print(f"[DEBUG] Generando orden médica para: {tipo_key}")
            print(f"[DEBUG] URL: {url}")
            print(f"[DEBUG] Payload: {json.dumps(payload, indent=2)}")
            
            r = requests.post(url, files=files, timeout=30)
            print(f"[DEBUG] Status code: {r.status_code}")
            print(f"[DEBUG] Content-Type: {r.headers.get('Content-Type', 'N/A')}")
            print(f"[DEBUG] Response text preview: {r.text[:100]}")
            
            r.raise_for_status()
            
            # Verificar que la respuesta no esté vacía
            if not r.text or r.text.strip() == '':
                raise ValueError("La API devolvió una respuesta vacía")
            
            # Verificar si la respuesta es un PDF directamente
            content_type = r.headers.get('Content-Type', '')
            if 'application/pdf' in content_type or r.text.startswith('%PDF'):
                print(f"[INFO] La API devolvió un PDF directamente")
                # La API devuelve el PDF directamente, no hay URL
                # Guardamos el contenido del PDF y retornamos un dict simulado
                return {
                    'success': True,
                    'url': None,  # No hay URL externa
                    'pdf_content': r.content,  # Contenido binario del PDF
                    'message': 'PDF generado directamente por la API'
                }
            
            # Intentar parsear como JSON
            try:
                response_data = r.json()
                print(f"[DEBUG] Response JSON: {response_data}")
                return response_data
            except json.JSONDecodeError as e:
                print(f"[ERROR] No se pudo parsear JSON. Respuesta: {r.text[:500]}")
                raise ValueError(f"Respuesta inválida de la API (no es JSON ni PDF): {r.text[:200]}")
                
        except requests.exceptions.HTTPError as e:
            error_msg = f"Error HTTP {e.response.status_code} al generar orden {tipo_key}"
            try:
                error_detail = e.response.json()
                error_msg += f": {error_detail}"
            except:
                error_msg += f": {e.response.text[:200]}"
            print(f"[ERROR] {error_msg}")
            raise Exception(error_msg)
        except requests.exceptions.Timeout:
            error_msg = f"Timeout al generar orden {tipo_key} (>30s)"
            print(f"[ERROR] {error_msg}")
            raise Exception(error_msg)
        except requests.exceptions.RequestException as e:
            error_msg = f"Error de red al generar orden {tipo_key}: {str(e)}"
            print(f"[ERROR] {error_msg}")
            raise Exception(error_msg)
        except Exception as e:
            print(f"[ERROR] Error inesperado al generar orden médica {tipo_key}: {e}")
            raise


class TerminosMedicosAPIService:
    """Servicio para manejar la comunicación con la API de términos médicos CIE-10"""
    
    # URL base de la API de Supabase
    BASE_URL = 'https://stqzgokdxgpqjinrmpfu.supabase.co/functions/v1'
    
    def __init__(self):
        # Headers comunes para todas las peticiones
        self.headers = {
            'Content-Type': 'application/json',
        }
    
    def buscar_terminos(self, query: str, page: int = 1, limit: int = 10):
        """
        Busca términos médicos en la base de datos CIE-10
        
        Args:
            query (str): Texto a buscar (mínimo 3 caracteres)
            page (int): Número de página (por defecto 1)
            limit (int): Cantidad de resultados por página (por defecto 10, máximo 100)
        
        Returns:
            dict: Diccionario con 'success', 'data' (rows y total_count) o 'error'
        """
        # Validar longitud mínima de búsqueda
        if not query or len(query.strip()) < 3:
            return {
                'success': True,
                'data': {
                    'rows': [],
                    'total_count': 0
                }
            }
        
        # Validar y limitar parámetros
        page = max(1, page)
        limit = min(100, max(1, limit))
        
        url = f'{self.BASE_URL}/search_terminos'
        params = {
            'q': query.strip(),
            'page': page,
            'limit': limit
        }
        
        try:
            resp = requests.get(url, params=params, headers=self.headers, timeout=10)
            resp.raise_for_status()
            
            data = resp.json()
            
            # Transformar el array de strings a objetos con 'descripcion'
            # La API devuelve: {"rows": ["Cardiomiopatia", ...], "total_count": 15}
            # Necesitamos: {"rows": [{"descripcion": "Cardiomiopatia"}, ...], "total_count": 15}
            if isinstance(data.get('rows'), list):
                data['rows'] = [{'descripcion': termino} for termino in data['rows']]
            
            return {
                'success': True,
                'data': data,
                'status_code': resp.status_code
            }
        except requests.exceptions.HTTPError as e:
            if resp.status_code == 400:
                return {
                    'success': False,
                    'error': 'Parámetros de búsqueda inválidos',
                    'detail': str(e),
                    'status_code': 400
                }
            elif resp.status_code == 405:
                return {
                    'success': False,
                    'error': 'Método no permitido',
                    'detail': str(e),
                    'status_code': 405
                }
            else:
                return {
                    'success': False,
                    'error': 'Error en la búsqueda de términos médicos',
                    'detail': str(e),
                    'status_code': resp.status_code
                }
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'Timeout al buscar términos médicos (>10s)',
                'status_code': 504
            }
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error de red al buscar términos médicos',
                'detail': str(e),
                'status_code': 500
            }
        except Exception as e:
            return {
                'success': False,
                'error': 'Error inesperado al buscar términos médicos',
                'detail': str(e),
                'status_code': 500
            }
    
    def buscar_terminos_simple(self, query: str, limit: int = 10):
        """
        Versión simplificada de búsqueda para autocompletado
        
        Args:
            query (str): Texto a buscar
            limit (int): Cantidad máxima de resultados
        
        Returns:
            list: Lista de términos médicos (strings) o lista vacía en caso de error
        """
        result = self.buscar_terminos(query, page=1, limit=limit)
        
        if result.get('success') and 'data' in result:
            rows = result['data'].get('rows', [])
            # Ya vienen como objetos con 'descripcion' gracias a la transformación anterior
            return [row.get('descripcion', '') for row in rows if isinstance(row, dict)]
        
        return []

import requests


class OvocitosAPIService:
    """
    Servicio para manejar la comunicación con la API de criopreservación de ovocitos
    Supabase Edge Functions.
    """

    BASE_URL = "https://ssewaxrnlmnyizqsbzxe.supabase.co/functions/v1"

    def __init__(self):
        # Headers comunes
        self.headers = {
            "Content-Type": "application/json",
        }

    # -------------------------------------------------------
    # ASIGNAR OVOCITO (Guardar en primera posición libre)
    # -------------------------------------------------------
    def assign_ovocyte(self, nro_grupo: str, ovocito_id: str):
        payload = {
            "nro_grupo": str(nro_grupo),
            "ovocito_id": str(ovocito_id),
        }

        url = f"{self.BASE_URL}/assign-ovocyte"
        response = requests.post(url, json=payload, headers=self.headers)

        return response.json()

    # -------------------------------------------------------
    # CONSULTAR LA UBICACIÓN DEL OVOCITO
    # -------------------------------------------------------
    def get_posicion(self, nro_grupo: str, ovocito_id: str):
        payload = {
            "nro_grupo": str(nro_grupo),
            "ovocito_id": str(ovocito_id),
        }

        url = f"{self.BASE_URL}/get-ovocito-posicion"
        response = requests.post(url, json=payload, headers=self.headers)

        return response.json()

    # -------------------------------------------------------
    # LIBERAR POSICIÓN DEL OVOCITO
    # -------------------------------------------------------
    def deallocate(self, nro_grupo: str, ovocito_id: str, tanque_id: int, rack_id: int):
        payload = {
            "nro_grupo": str(nro_grupo),
            "ovocito_id": str(ovocito_id),
            "id_tanque": int(tanque_id),
            "id_rack": int(rack_id),
        }

        url = f"{self.BASE_URL}/deallocate-ovocyte"
        response = requests.post(url, json=payload, headers=self.headers)

        return response.json()

import requests
from django.conf import settings

class PagosAPIService:
    BASE_URL = "https://ueozxvwsckonkqypfasa.supabase.co/functions/v1"
    GRUPO = 8

    # Ya lo tenías o similar:
    def registrar_orden_pago(self, id_paciente: int, monto: float, id_obra: int):
        url = f"{self.BASE_URL}/registrar-orden-pago"
        payload = {
            "grupo": self.GRUPO,
            "id_paciente": id_paciente,
            "monto": monto,
            "id_obra": id_obra,
        }
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        pago = data.get("pago")
        if not pago:
            # sólo consideramos error si NO viene el objeto pago
            raise ValueError(f"Respuesta inesperada de la API de pagos: {data}")

        return pago

    # 🔹 Deuda total del paciente
    def deuda_paciente(self, id_paciente: int):
        url = f"{self.BASE_URL}/deuda-paciente"
        payload = {
            "id_paciente": id_paciente,
            "numero_grupo": self.GRUPO,
        }
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code == 404:
            # Para la facu, podés decidir tratarlo como deuda = 0
            return 0
        resp.raise_for_status()
        data = resp.json()
        return data.get("deuda_total", 0)

    # 🔹 Todos los pagos del grupo
    def get_pagos_grupo(self):
        url = f"{self.BASE_URL}/get-pagos-grupo"
        payload = {"group": self.GRUPO}
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return data.get("pagos", [])

    # 🔹 Un pago particular
    def get_pago(self, pago_id: int):
        url = f"{self.BASE_URL}/get-pago-grupo"
        payload = {"group": self.GRUPO, "pago_id": pago_id}
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        return resp.json()

    # 🔹 Marcar pago como pagado (por paciente, por obra o ambos)
    def actualizar_estado_pago(self, pago_id: int, paciente_pagado: bool = False, obra_social_pagada: bool = False):
        url = f"{self.BASE_URL}/registrar-pago-obra-social"
        payload = {
            "id_grupo": self.GRUPO,
            "id_pago": pago_id,
            "obra_social_pagada": obra_social_pagada,
            "paciente_pagado": paciente_pagado,
        }
        resp = requests.post(url, json=payload, timeout=10)
        print(f"[DEBUG] actualizar_estado_pago response status: {resp.status_code}")
        print(f"[DEBUG] actualizar_estado_pago response text: {resp.text}")
        resp.raise_for_status()
        return resp.json()
    
    def get_obras_sociales(self):
        url = f"{self.BASE_URL}/getObrasSociales"
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        # según ejemplo de doc: {"data": [{id, nombre, sigla}, ...]}
        return data.get("data", [])


class GametosCompatibilidadAPIService:
    """Servicio para obtener gametos compatibles del banco"""
    
    BASE_URL = 'https://omtalaimckjolwtkgqjw.supabase.co/functions/v1'
    GROUP_NUMBER = 8
    
    def __init__(self):
        self.headers = {
            'accept': 'application/json',
            'Content-Type': 'application/json',
        }
    
    def buscar_esperma_compatible(self, eye_color, hair_color, height, ethnicity):
        """
        Busca esperma compatible basado en el fenotipo del paciente
        
        Args:
            eye_color (str): Color de ojos del fenotipo
            hair_color (str): Color de cabello del fenotipo
            height (int): Altura del fenotipo
            ethnicity (str): Etnia del fenotipo
            
        Returns:
            dict: Respuesta de la API con el gameto compatible o error
        """
        url = f'{self.BASE_URL}/gametos-compatibilidad'
        
        payload = {
            'group_number': self.GROUP_NUMBER,
            'type': 'esperma',
            'phenotype': {
                'eye_color': eye_color,
                'hair_color': hair_color,
                'height': height,
                'ethnicity': ethnicity
            }
        }
        
        try:
            response = requests.post(
                url,
                json=payload,
                headers=self.headers,
                timeout=15
            )
            
            response.raise_for_status()
            
            data = response.json()
            
            return {
                'success': True,
                'data': data,
                'status_code': response.status_code
            }
            
        except requests.exceptions.HTTPError as e:
            error_detail = 'Error en la solicitud'
            try:
                error_data = e.response.json()
                error_detail = error_data.get('message', error_detail)
            except:
                pass
                
            return {
                'success': False,
                'error': 'Error al buscar gameto compatible',
                'detail': error_detail,
                'status_code': e.response.status_code if e.response else None
            }
            
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': 'No se pudo conectar con el servidor',
                'detail': 'Verifique su conexión a internet'
            }
            
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'La solicitud tardó demasiado tiempo',
                'detail': 'Intente nuevamente más tarde'
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': 'Error al procesar la solicitud',
                'detail': str(e)
            }
    
class AvisosAPIService:
    """Servicio para enviar avisos usando la API del Grupo 8"""

    BASE_URL = "https://mvvuegssraetbyzeifov.supabase.co/functions/v1/send_email_v2"

    def enviar_email(self, destinatarios, asunto, cuerpo_html):
        payload = {
            "group": 8,  # nuestro grupo
            "toEmails": destinatarios,
            "subject": asunto,
            "htmlBody": cuerpo_html
        }

        try:
            resp = requests.post(
                self.BASE_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=15
            )
            resp.raise_for_status()
            return {"success": True, "data": resp.json()}
        except requests.exceptions.RequestException as e:
            return {"success": False, "error": str(e)}
