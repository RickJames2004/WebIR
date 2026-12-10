from datetime import datetime, time, timedelta
import random

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from asistencia.models import ControlAsistenciaDiaria, Estudiante, RegistroAsistencia


class Command(BaseCommand):
    help = (
        'Completa las secciones de primero a quinto con estudiantes peruanos ficticios '
        'y opcionalmente genera un historial realista de asistencias.'
    )

    grados = ('1ero', '2do', '3ero', '4to', '5to')
    secciones = ('A', 'B', 'C')

    nombres_femeninos = (
        'Valeria', 'Camila', 'Luciana', 'Antonella', 'Mía', 'Sofía', 'Daniela',
        'Alessia', 'Mariana', 'Ariana', 'Isabella', 'Ximena', 'Lucía', 'Julieta',
        'Renata', 'Fernanda', 'Paula', 'Victoria', 'Carolina', 'Alejandra',
        'Gabriela', 'Andrea', 'Natalia', 'Melissa', 'Claudia', 'fiorella'.title(),
        'Kiara', 'Nayeli', 'Milagros', 'Brenda', 'Génesis', 'Samantha', 'Abigail',
        'Estefanía', 'Jimena', 'Fátima', 'Romina', 'Cielo', 'Alondra', 'Paloma',
        'María Fernanda', 'Ana Lucía', 'Rosa María', 'Valeria Sofía', 'Camila Andrea',
        'Lucía Belén', 'Karla Patricia', 'Diana Carolina', 'Danna Paola', 'Aitana',
        'Belén', 'Rafaela', 'Zoe', 'Micaela', 'Bianca', 'Nicole', 'Alison',
    )
    nombres_masculinos = (
        'Mateo', 'Thiago', 'Santiago', 'Sebastián', 'Gabriel', 'Diego', 'Joaquín',
        'Adrián', 'Nicolás', 'Emiliano', 'Benjamín', 'Samuel', 'Andrés', 'Martín',
        'Leonardo', 'Ángel', 'Ian', 'Maximiliano', 'Bruno', 'Dylan', 'Rodrigo',
        'Alejandro', 'Matías', 'Fabrizio', 'Renzo', 'Piero', 'Gael', 'Cristopher',
        'Kevin', 'Brayan', 'Jhonatan', 'Erick', 'Anthony', 'Jesús', 'Miguel',
        'Carlos Eduardo', 'Juan Carlos', 'José Luis', 'Luis Ángel', 'Diego Alonso',
        'Ángel Gabriel', 'Marco Antonio', 'Pedro Pablo', 'Fernando José', 'César Augusto',
        'Jorge Luis', 'Óscar Daniel', 'Esteban', 'Mauricio', 'Patricio', 'Rafael',
        'Iker', 'Liam', 'Álvaro', 'Gonzalo', 'Sergio', 'Fabián', 'Alexander',
    )

    apellidos_paternos = (
        'Quispe', 'Flores', 'Sánchez', 'García', 'Rodríguez', 'Rojas', 'Huamán',
        'Mamani', 'Vásquez', 'Ramos', 'López', 'Torres', 'Díaz', 'Gonzales',
        'Ramírez', 'Mendoza', 'Chávez', 'Espinoza', 'Castillo', 'Salazar',
        'Castro', 'Vargas', 'Gutiérrez', 'Cruz', 'Reyes', 'Morales', 'Paredes',
        'Pérez', 'Silva', 'Medina', 'Romero', 'Herrera', 'Navarro', 'Aguilar',
        'Fernández', 'Martínez', 'Gómez', 'Ruiz', 'Alvarez', 'Ortiz', 'Delgado',
        'Núñez', 'Cabrera', 'Campos', 'Vega', 'Ríos', 'León', 'Carrasco',
        'Cárdenas', 'Palomino', 'Pacheco', 'Valdez', 'Lozano', 'Vera', 'Cáceres',
        'Ponce', 'Soto', 'Tapia', 'Cornejo', 'Arias', 'Bustamante', 'Fuentes',
        'Zegarra', 'Rivas', 'Ochoa', 'Benavides', 'Acosta', 'Bravo', 'Vilca',
        'Choque', 'Condori', 'Apaza', 'Ticona', 'Ccopa', 'Huanca', 'Yupanqui',
        'Paucar', 'Cárdenas', 'Alarcón', 'Ayala', 'Bautista', 'Becerra', 'Calderón',
        'Camacho', 'Cano', 'Céspedes', 'Cisneros', 'Collazos', 'Córdova', 'Cuenca',
        'Dávila', 'Escobar', 'Estrada', 'Falcón', 'Figueroa', 'Galindo', 'Gamarra',
        'Guevara', 'Hidalgo', 'Ibarra', 'Jiménez', 'Lázaro', 'Luján', 'Maldonado',
        'Manrique', 'Mejía', 'Miranda', 'Molina', 'Montes', 'Muñoz', 'Nolasco',
        'Olivares', 'Ortega', 'Osorio', 'Palacios', 'Peña', 'Peralta', 'Pineda',
        'Portocarrero', 'Prado', 'Quintana', 'Quiroz', 'Reátegui', 'Rengifo',
        'Rivera', 'Robles', 'Rosales', 'Saavedra', 'Salas', 'Sandoval', 'Santamaría',
        'Segura', 'Serrano', 'Solís', 'Suárez', 'Talledo', 'Tejada', 'Toledo',
        'Trujillo', 'Ugarte', 'Urbina', 'Valdivia', 'Valencia', 'Valverde',
        'Velásquez', 'Vidal', 'Villanueva', 'Villar', 'Zambrano', 'Zapata', 'Zúñiga',
    )

    apellidos_maternos = (
        'Mendoza', 'Castillo', 'Salazar', 'Paredes', 'Navarro', 'Medina', 'Romero',
        'Cabrera', 'Cárdenas', 'Aguilar', 'Herrera', 'Campos', 'Lozano', 'Espinoza',
        'Valdivia', 'Palomino', 'Zegarra', 'Vera', 'Benavides', 'Rivas', 'Carrasco',
        'Soto', 'León', 'Núñez', 'Ponce', 'Vilca', 'Bravo', 'Acosta', 'Tapia',
        'Ríos', 'Cornejo', 'Delgado', 'Arias', 'Bustamante', 'Fuentes', 'Flores',
        'Pacheco', 'Ochoa', 'Quispe', 'Huamán', 'Rojas', 'Torres', 'Vargas',
        'Ramírez', 'Chávez', 'Díaz', 'Sánchez', 'Ramos', 'Cruz', 'Reyes', 'Morales',
        'Gutiérrez', 'Ortiz', 'Silva', 'Cáceres', 'García', 'Rodríguez', 'López',
        'Gonzales', 'Vásquez', 'Castro', 'Pérez', 'Fernández', 'Martínez', 'Gómez',
        'Ruiz', 'Alarcón', 'Ayala', 'Bautista', 'Becerra', 'Calderón', 'Camacho',
        'Cano', 'Céspedes', 'Cisneros', 'Córdova', 'Dávila', 'Escobar', 'Estrada',
        'Figueroa', 'Galindo', 'Gamarra', 'Guevara', 'Hidalgo', 'Ibarra', 'Jiménez',
        'Maldonado', 'Manrique', 'Mejía', 'Miranda', 'Molina', 'Montes', 'Muñoz',
        'Olivares', 'Ortega', 'Osorio', 'Palacios', 'Peña', 'Peralta', 'Pineda',
        'Prado', 'Quintana', 'Quiroz', 'Rivera', 'Robles', 'Rosales', 'Saavedra',
        'Salas', 'Sandoval', 'Segura', 'Serrano', 'Solís', 'Suárez', 'Tejada',
        'Toledo', 'Trujillo', 'Urbina', 'Valencia', 'Valverde', 'Velásquez',
        'Vidal', 'Villanueva', 'Zambrano', 'Zapata', 'Zúñiga', 'Condori', 'Apaza',
        'Choque', 'Huanca', 'Paucar', 'Yupanqui', 'Mamani', 'Ticona', 'Luján',
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--con-asistencias',
            action='store_true',
            help='Genera además un historial realista de asistencias de los últimos 14 días hábiles.',
        )
        parser.add_argument(
            '--dias',
            type=int,
            default=14,
            help='Cantidad de días calendario hacia atrás para generar asistencias (por defecto 14).',
        )

    def _construir_catalogo(self, total_necesario):
        rng = random.Random(20261210)
        nombres = list(self.nombres_femeninos) + list(self.nombres_masculinos)
        paternos = list(dict.fromkeys(self.apellidos_paternos))
        maternos = list(dict.fromkeys(self.apellidos_maternos))

        pares_apellidos = [
            f'{paterno} {materno}'
            for paterno in paternos
            for materno in maternos
            if paterno != materno
        ]
        rng.shuffle(pares_apellidos)

        catalogo = []
        for idx in range(max(total_necesario, 500)):
            nombre = nombres[rng.randrange(len(nombres))]
            apellidos = pares_apellidos[idx % len(pares_apellidos)]
            catalogo.append((nombre, apellidos))
        return catalogo

    def _generar_dni(self, rng, dnis_existentes):
        for _ in range(5000):
            prefijo = rng.choice((60, 61, 62, 63, 70, 71, 72, 73, 74, 75, 76, 77))
            numero = rng.randint(100000, 999999)
            dni = f'{prefijo}{numero}'
            if dni not in dnis_existentes:
                dnis_existentes.add(dni)
                return dni
        raise CommandError('No quedan DNI de demostración disponibles.')

    def _generar_asistencias(self, dias):
        hoy = timezone.localdate()
        inicio = hoy - timedelta(days=max(dias - 1, 0))
        estudiantes = list(Estudiante.objects.filter(activo=True).order_by('dni'))
        if not estudiantes:
            return 0

        supervisor = (
            User.objects.filter(is_superuser=True).first()
            or User.objects.filter(is_active=True).first()
        )
        rng = random.Random(20261210)

        # Seleccionar un pequeño grupo de estudiantes con mayor propensión a faltas/tardanzas
        # para que el panel de "Estudiantes en alerta" muestre casos realistas.
        dnis_alerta = set(rng.sample([e.dni for e in estudiantes], k=min(18, len(estudiantes))))

        fechas_habiles = []
        cursor = inicio
        while cursor <= hoy:
            if cursor.weekday() < 5:  # Lunes a viernes
                fechas_habiles.append(cursor)
            cursor += timedelta(days=1)

        creados = 0
        for fecha in fechas_habiles:
            inicio_dia = timezone.make_aware(datetime.combine(fecha, time.min))
            fin_dia = inicio_dia + timedelta(days=1)
            existentes_dia = set(
                RegistroAsistencia.objects.filter(
                    fecha_hora__gte=inicio_dia,
                    fecha_hora__lt=fin_dia,
                ).values_list('estudiante_id', flat=True)
            )

            registros_dia = []
            fechas_objetivo = []
            for estudiante in estudiantes:
                if estudiante.dni in existentes_dia:
                    continue

                # Para hoy, dejar ~2% sin registro aún para simular el cierre en curso
                if fecha == hoy and rng.random() < 0.02:
                    continue

                es_alerta = estudiante.dni in dnis_alerta
                sorteo = rng.random()
                if es_alerta:
                    if sorteo < 0.35:
                        estado = 'FALTA'
                    elif sorteo < 0.65:
                        estado = 'TARDANZA'
                    else:
                        estado = 'PUNTUAL'
                else:
                    if sorteo < 0.025:
                        estado = 'FALTA'
                    elif sorteo < 0.085:
                        estado = 'TARDANZA'
                    elif sorteo < 0.088:
                        estado = 'ANULADO'
                    else:
                        estado = 'PUNTUAL'

                if estado == 'PUNTUAL':
                    minutos = rng.randint(7 * 60 + 25, 7 * 60 + 59)
                elif estado == 'TARDANZA':
                    minutos = rng.randint(8 * 60 + 1, 8 * 60 + 28)
                elif estado == 'ANULADO':
                    minutos = rng.randint(7 * 60 + 40, 8 * 60 + 5)
                else:
                    minutos = 8 * 60

                segundos = rng.randint(0, 59)
                marca_tiempo = inicio_dia + timedelta(minutes=minutos, seconds=segundos)

                registros_dia.append(
                    RegistroAsistencia(
                        estudiante=estudiante,
                        metodo='DNI',
                        estado=estado,
                        supervisor=supervisor,
                    )
                )
                fechas_objetivo.append(marca_tiempo)

            if not registros_dia:
                continue

            insertados = RegistroAsistencia.objects.bulk_create(registros_dia)
            for registro, marca in zip(insertados, fechas_objetivo):
                registro.fecha_hora = marca
            RegistroAsistencia.objects.bulk_update(insertados, ['fecha_hora'])
            creados += len(insertados)

            if fecha == hoy:
                controles_existentes = set(
                    ControlAsistenciaDiaria.objects.filter(fecha=hoy)
                    .values_list('estudiante_id', flat=True)
                )
                controles = [
                    ControlAsistenciaDiaria(
                        estudiante_id=registro.estudiante_id,
                        fecha=hoy,
                        registro=registro,
                    )
                    for registro in insertados
                    if registro.estudiante_id not in controles_existentes
                ]
                ControlAsistenciaDiaria.objects.bulk_create(controles, ignore_conflicts=True)

        return creados

    @transaction.atomic
    def handle(self, *args, **options):
        conteos = {
            (item['grado'], item['seccion']): item['total']
            for item in Estudiante.objects.values('grado', 'seccion')
            .order_by()
            .annotate(total=Count('dni'))
        }
        dnis_existentes = set(
            Estudiante.objects.values_list('dni', flat=True)
        )
        catalogo = self._construir_catalogo(600)
        rng_dni = random.Random(20261211)
        nuevos = []
        actualizados = 0
        cursor_catalogo = 0

        for indice_grado, grado in enumerate(self.grados):
            for indice_seccion, seccion in enumerate(self.secciones):
                grupo = (grado, seccion)
                objetivo = 28 + ((indice_grado * len(self.secciones) + indice_seccion) % 4)
                estudiantes_demo = Estudiante.objects.filter(
                    grado=grado,
                    seccion=seccion,
                    nombres__startswith='Estudiante demo ',
                    apellidos=f'Prueba {grado} {seccion}',
                )
                for estudiante in estudiantes_demo:
                    try:
                        int(estudiante.nombres.rsplit(' ', 1)[1])
                    except (IndexError, ValueError) as error:
                        raise CommandError(
                            f'No se pudo identificar el registro de demostración {estudiante.dni}.'
                        ) from error
                    estudiante.nombres, estudiante.apellidos = catalogo[cursor_catalogo]
                    cursor_catalogo += 1
                    estudiante.save(update_fields=['nombres', 'apellidos'])
                    actualizados += 1

                total_grupo = conteos.get(grupo, 0)
                for _ in range(total_grupo + 1, objetivo + 1):
                    nombres, apellidos = catalogo[cursor_catalogo]
                    cursor_catalogo += 1
                    dni = self._generar_dni(rng_dni, dnis_existentes)
                    nuevos.append(Estudiante(
                        dni=dni,
                        nombres=nombres,
                        apellidos=apellidos,
                        grado=grado,
                        seccion=seccion,
                    ))

        Estudiante.objects.bulk_create(nuevos)

        registros_creados = 0
        if options.get('con_asistencias'):
            registros_creados = self._generar_asistencias(options.get('dias', 14))

        mensaje = (
            f'Se crearon {len(nuevos)} estudiantes ficticios y se actualizaron '
            f'{actualizados} registros de demostración existentes.'
        )
        if registros_creados:
            mensaje += f' Se generaron {registros_creados} registros de asistencia.'
        self.stdout.write(self.style.SUCCESS(mensaje))
