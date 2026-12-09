import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone

from .models import Estudiante, RegistroAsistencia


class SupabaseSyncError(Exception):
    """Raised when the local data cannot be synchronized with Supabase."""


def _batches(queryset, batch_size=500):
    batch = []
    for row in queryset.iterator(chunk_size=batch_size):
        batch.append(row)
        if len(batch) == batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


def _upsert(table, conflict_field, rows):
    query = urlencode({'on_conflict': conflict_field})
    request = Request(
        f'{settings.SUPABASE_URL}/rest/v1/{table}?{query}',
        data=json.dumps(rows).encode('utf-8'),
        headers={
            'apikey': settings.SUPABASE_SECRET_KEY,
            'Authorization': f'Bearer {settings.SUPABASE_SECRET_KEY}',
            'Content-Type': 'application/json',
            'Prefer': 'resolution=merge-duplicates,return=minimal',
        },
        method='POST',
    )
    try:
        with urlopen(request, timeout=15):
            pass
    except HTTPError as error:
        raise SupabaseSyncError(
            f'Supabase rechazó la sincronización (HTTP {error.code}). Revisa el esquema y los permisos.'
        ) from None
    except (URLError, TimeoutError, OSError):
        raise SupabaseSyncError(
            'No se pudo conectar con Supabase. Los datos siguen guardados localmente; vuelve a intentar cuando haya conexión.'
        ) from None


def sync_to_supabase():
    if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
        raise SupabaseSyncError(
            'Falta configurar SUPABASE_URL y SUPABASE_SECRET_KEY en el entorno del servidor.'
        )
    supabase_url = urlsplit(settings.SUPABASE_URL)
    if (
        supabase_url.scheme != 'https'
        or not supabase_url.hostname
        or supabase_url.username
        or supabase_url.password
        or supabase_url.query
        or supabase_url.fragment
    ):
        raise SupabaseSyncError('SUPABASE_URL debe ser una dirección HTTPS válida del proyecto.')

    estudiantes = Estudiante.objects.order_by('dni').values(
        'dni', 'nombres', 'apellidos', 'grado', 'seccion', 'activo'
    )
    cantidad_estudiantes = 0
    for batch in _batches(estudiantes):
        _upsert('asistencia_estudiantes', 'dni', batch)
        cantidad_estudiantes += len(batch)

    registros = RegistroAsistencia.objects.order_by('id').values(
        'id', 'estudiante_id', 'fecha_hora', 'metodo', 'estado', 'supervisor_id'
    )
    cantidad_registros = 0
    for batch in _batches(registros):
        payload = [
            {
                'id': row['id'],
                'estudiante_dni': row['estudiante_id'],
                'fecha_hora': timezone.localtime(row['fecha_hora']).isoformat(),
                'metodo': row['metodo'],
                'estado': row['estado'],
                'supervisor_id': row['supervisor_id'],
            }
            for row in batch
        ]
        _upsert('asistencia_registros', 'id', payload)
        cantidad_registros += len(batch)

    return cantidad_estudiantes, cantidad_registros
