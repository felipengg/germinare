# Germinare

Sistema web para gestionar pacientes, turnos y tratamientos de una clínica de fertilidad. Trabajo grupal de Taller de Tecnologías de Producción de Software (TTPS), Facultad de Informática, UNLP, 2025.

## Tecnologías y funcionalidades

- Python, Django, SQLite, HTML y CSS.
- Gestión de pacientes, turnos, tratamientos y órdenes médicas.
- Vistas y permisos diferenciados para los roles del sistema.

## Ejecutar localmente

1. Creá un entorno virtual: `python -m venv .venv`.
2. Activalo: `.venv\Scripts\Activate.ps1` en PowerShell o `source .venv/bin/activate` en macOS/Linux.
3. Instalá las dependencias: `python -m pip install -r requirements.txt`.
4. Creá la base local: `python manage.py migrate`.
5. Si querés ingresar al panel de administración, creá un usuario con `python manage.py createsuperuser`.
6. Verificá la configuración con `python manage.py check`.
7. Levantá el servidor con `python manage.py runserver` y abrí http://127.0.0.1:8000/.

## Alcance de esta copia

Esta copia de portfolio no incluye el historial del repositorio original, credenciales, una base de datos existente ni documentos cargados. Usá únicamente datos ficticios para la demo. La configuración de desarrollo no es apta para exponer el servidor a Internet. Las integraciones externas requieren la configuración indicada en `.env.example` y acceso autorizado a los servicios. Para configurarlas, copiá `.env.example` como `.env`; mantené ese archivo fuera de Git. Si querés reemplazar la clave de desarrollo, definí `DJANGO_SECRET_KEY` en `.env` o en el entorno del proceso.

La autoría del código corresponde al equipo de TTPS 2025, Grupo 8. Esta copia no se presenta como un trabajo individual.
