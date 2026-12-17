from .models import Persona

class SessionUserMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        # ⛔ NO SOBREESCRIBIR request.user dentro del admin
        if request.path.startswith("/admin"):
            return self.get_response(request)

        persona_id = request.session.get('paciente_id')

        if persona_id:
            try:
                request.user = Persona.objects.get(id=persona_id)
            except Persona.DoesNotExist:
                request.user = None

        return self.get_response(request)
