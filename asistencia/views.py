import csv
import json
import mimetypes
from datetime import time
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.http import FileResponse, Http404, JsonResponse, HttpResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone
from django.db.models import Count, Q
from .models import ControlAsistenciaDiaria, Estudiante, RegistroAsistencia
from .supabase_sync import SupabaseSyncError, sync_to_supabase

# --- Módulo de Registro en Puerta ---

@login_required
def pantalla_registro(request):
    return render(request, 'asistencia/registro.html')

@login_required
@require_GET
def buscar_estudiante(request):
    dni_recibido = request.GET.get('dni', '').strip()
    if len(dni_recibido) != 8 or not dni_recibido.isdigit():
        return JsonResponse(
            {'encontrado': False, 'mensaje': 'Ingrese un DNI de 8 dígitos.'},
            status=400,
        )

    try:
        estudiante = Estudiante.objects.get(dni=dni_recibido, activo=True)
        hoy = timezone.localdate()
        ya_ingreso = RegistroAsistencia.objects.filter(
            estudiante=estudiante,
            fecha_hora__date=hoy,
            estado__in=['PUNTUAL', 'TARDANZA', 'FALTA'],
        ).exists()

        datos = {
            'encontrado': True,
            'dni': estudiante.dni,
            'nombre_completo': f"{estudiante.nombres} {estudiante.apellidos}",
            'grado_seccion': f"{estudiante.grado} '{estudiante.seccion}'",
            'foto_url': reverse('foto_estudiante', args=[estudiante.dni]) if estudiante.foto else '',
            'ya_ingreso': ya_ingreso,
        }
    except Estudiante.DoesNotExist:
        datos = {'encontrado': False, 'mensaje': 'Estudiante no encontrado en la base de datos.'}

    return JsonResponse(datos)

@login_required
def foto_estudiante(request, dni):
    estudiante = get_object_or_404(Estudiante, dni=dni, activo=True)
    if not estudiante.foto:
        raise Http404('El estudiante no tiene una foto disponible.')
    try:
        foto = estudiante.foto.open('rb')
    except FileNotFoundError:
        raise Http404('La foto del estudiante no está disponible.') from None

    content_type = mimetypes.guess_type(estudiante.foto.name)[0] or 'application/octet-stream'
    response = FileResponse(foto, content_type=content_type)
    response['Cache-Control'] = 'private, no-store'
    return response

@login_required
@require_POST
def confirmar_ingreso(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'mensaje': 'La solicitud no contiene JSON válido.'}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({'success': False, 'mensaje': 'La solicitud debe ser un objeto JSON.'}, status=400)

    dni = data.get('dni')
    accion = data.get('accion')
    metodo = data.get('metodo', 'BARRAS')
    if not isinstance(dni, str) or len(dni) != 8 or not dni.isdigit():
        return JsonResponse({'success': False, 'mensaje': 'Ingrese un DNI de 8 dígitos.'}, status=400)
    if accion not in ('confirmar', 'falta'):
        return JsonResponse({'success': False, 'mensaje': 'La acción solicitada no es válida.'}, status=400)
    if metodo not in ('BARRAS', 'DNI'):
        return JsonResponse({'success': False, 'mensaje': 'El método de ingreso no es válido.'}, status=400)

    with transaction.atomic():
        try:
            estudiante = Estudiante.objects.select_for_update().get(dni=dni, activo=True)
        except Estudiante.DoesNotExist:
            return JsonResponse({'success': False, 'mensaje': 'Estudiante no encontrado o inactivo.'}, status=404)

        hoy = timezone.localdate()
        ya_registrado = RegistroAsistencia.objects.filter(
            estudiante=estudiante,
            fecha_hora__date=hoy,
            estado__in=['PUNTUAL', 'TARDANZA', 'FALTA'],
        ).exists()
        if ya_registrado:
            return JsonResponse(
                {'success': False, 'mensaje': 'El estudiante ya tiene un registro válido hoy.'},
                status=409,
            )

        control_existente = ControlAsistenciaDiaria.objects.select_related('registro').filter(
            estudiante=estudiante,
            fecha=hoy,
        ).first()
        if control_existente:
            if control_existente.registro_id and control_existente.registro.estado != 'ANULADO':
                return JsonResponse(
                    {'success': False, 'mensaje': 'El estudiante ya tiene un registro válido hoy.'},
                    status=409,
                )
            control_existente.delete()

        try:
            with transaction.atomic():
                control = ControlAsistenciaDiaria.objects.create(
                    estudiante=estudiante,
                    fecha=hoy,
                )
        except IntegrityError:
            return JsonResponse(
                {'success': False, 'mensaje': 'El estudiante ya tiene un registro válido hoy.'},
                status=409,
            )

        if accion == 'falta':
            estado = 'FALTA'
        else:
            hora_actual = timezone.localtime().time()
            estado = 'PUNTUAL' if hora_actual <= time(8, 0, 0) else 'TARDANZA'

        registro = RegistroAsistencia.objects.create(
            estudiante=estudiante,
            metodo=metodo,
            estado=estado,
            supervisor=request.user,
        )
        control.registro = registro
        control.save(update_fields=['registro'])
    return JsonResponse({'success': True, 'estado': estado})

# --- Panel de Métricas y Reportes ---

@login_required
def dashboard(request):
    hoy = timezone.localdate()
    
    # 1. Capturar los filtros desde la URL (si existen)
    grado_filtro = request.GET.get('grado', '')
    seccion_filtro = request.GET.get('seccion', '')
    
    # 2. Filtrar los estudiantes base
    estudiantes = Estudiante.objects.filter(activo=True)
    if grado_filtro:
        estudiantes = estudiantes.filter(grado=grado_filtro)
    if seccion_filtro:
        estudiantes = estudiantes.filter(seccion=seccion_filtro)
        
    total_estudiantes = estudiantes.count()
    
    # 3. Filtrar las asistencias solo para los estudiantes seleccionados
    asistencias_hoy = RegistroAsistencia.objects.filter(
        estudiante__in=estudiantes,
        fecha_hora__date=hoy, 
        estado__in=['PUNTUAL', 'TARDANZA']
    ).count()
    
    tardanzas_hoy = RegistroAsistencia.objects.filter(
        estudiante__in=estudiantes,
        fecha_hora__date=hoy, 
        estado='TARDANZA'
    ).count()
    
    inasistencias_hoy = max(0, total_estudiantes - asistencias_hoy)
    porcentaje_asistencia = round((asistencias_hoy / total_estudiantes * 100), 1) if total_estudiantes > 0 else 0

    # 4. Obtener estudiantes con faltas registradas de esa selección
    estudiantes_con_faltas = estudiantes.annotate(
        total_faltas=Count('asistencias', filter=Q(asistencias__estado='FALTA'))
    ).order_by('-total_faltas')[:10]

    # 5. Obtener listas únicas de grados y secciones para llenar los <select>
    grados_disp = Estudiante.objects.filter(activo=True).values_list('grado', flat=True).distinct().order_by('grado')
    secciones_disp = Estudiante.objects.filter(activo=True).values_list('seccion', flat=True).distinct().order_by('seccion')

    contexto = {
        'total_estudiantes': total_estudiantes,
        'asistencias_hoy': asistencias_hoy,
        'tardanzas_hoy': tardanzas_hoy,
        'inasistencias_hoy': inasistencias_hoy,
        'porcentaje_asistencia': porcentaje_asistencia,
        'estudiantes_con_faltas': estudiantes_con_faltas,
        'grados_disponibles': grados_disp,
        'secciones_disponibles': secciones_disp,
        'grado_seleccionado': grado_filtro,
        'seccion_seleccionada': seccion_filtro,
    }
    return render(request, 'asistencia/dashboard.html', contexto)

@login_required
def exportar_reporte_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="reporte_asistencia.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['DNI', 'Apellidos', 'Nombres', 'Grado', 'Seccion', 'Fecha y Hora', 'Estado', 'Metodo'])
    
    registros = RegistroAsistencia.objects.select_related('estudiante').all().order_by('-fecha_hora')
    for reg in registros:
        writer.writerow([
            reg.estudiante.dni,
            reg.estudiante.apellidos,
            reg.estudiante.nombres,
            reg.estudiante.grado,
            reg.estudiante.seccion,
            reg.fecha_hora.strftime('%Y-%m-%d %H:%M:%S'),
            reg.estado,
            reg.metodo
        ])
        
    return response

@login_required
@require_POST
def sincronizar_supabase(request):
    try:
        estudiantes, registros = sync_to_supabase()
    except SupabaseSyncError as error:
        messages.error(request, str(error))
    else:
        messages.success(
            request,
            f'Sincronización completada: {estudiantes} estudiantes y {registros} registros enviados.',
        )
    return redirect('dashboard')