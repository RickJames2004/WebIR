import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ControlAsistenciaDiaria, Estudiante, RegistroAsistencia
from .supabase_sync import SupabaseSyncError, sync_to_supabase


class AttendanceWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='supervisor', password='test-password')
        self.client.force_login(self.user)
        self.student = Estudiante.objects.create(
            dni='12345678',
            nombres='Ana',
            apellidos='Pérez',
            grado='3.º',
            seccion='B',
            foto='estudiantes/ana.jpg',
        )

    def test_search_returns_active_student(self):
        response = self.client.get(reverse('buscar_estudiante'), {'dni': self.student.dni})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['encontrado'])
        self.assertFalse(response.json()['ya_ingreso'])
        self.assertEqual(
            response.json()['foto_url'],
            reverse('foto_estudiante', args=[self.student.dni]),
        )

    def test_invalid_dni_is_rejected(self):
        response = self.client.get(reverse('buscar_estudiante'), {'dni': '123'})

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()['encontrado'])

    def test_attendance_is_saved_and_duplicate_is_rejected(self):
        url = reverse('confirmar_ingreso')
        payload = json.dumps({'dni': self.student.dni, 'accion': 'confirmar'})
        response = self.client.post(url, payload, content_type='application/json')
        duplicate = self.client.post(url, payload, content_type='application/json')

        self.assertEqual(response.status_code, 200)
        self.assertIn(response.json()['estado'], ('PUNTUAL', 'TARDANZA'))
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(RegistroAsistencia.objects.count(), 1)
        self.assertEqual(ControlAsistenciaDiaria.objects.count(), 1)

    def test_falta_is_a_valid_record_and_prevents_second_entry(self):
        url = reverse('confirmar_ingreso')
        payload = json.dumps({'dni': self.student.dni, 'accion': 'falta'})

        response = self.client.post(url, payload, content_type='application/json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['estado'], 'FALTA')
        self.assertEqual(
            self.client.get(reverse('buscar_estudiante'), {'dni': self.student.dni}).json()['ya_ingreso'],
            True,
        )

    def test_manual_dni_method_is_preserved_in_the_record(self):
        response = self.client.post(
            reverse('confirmar_ingreso'),
            json.dumps({'dni': self.student.dni, 'accion': 'confirmar', 'metodo': 'DNI'}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(RegistroAsistencia.objects.get().metodo, 'DNI')

    def test_annulled_record_can_be_replaced_without_weakening_daily_uniqueness(self):
        url = reverse('confirmar_ingreso')
        payload = json.dumps({'dni': self.student.dni, 'accion': 'confirmar'})
        self.client.post(url, payload, content_type='application/json')
        RegistroAsistencia.objects.update(estado='ANULADO')

        replacement = self.client.post(url, payload, content_type='application/json')

        self.assertEqual(replacement.status_code, 200)
        self.assertEqual(RegistroAsistencia.objects.count(), 2)
        self.assertEqual(ControlAsistenciaDiaria.objects.count(), 1)

    def test_malformed_and_unsupported_actions_are_rejected(self):
        url = reverse('confirmar_ingreso')
        malformed = self.client.post(url, '{', content_type='application/json')
        unsupported = self.client.post(
            url,
            json.dumps({'dni': self.student.dni, 'accion': 'anular'}),
            content_type='application/json',
        )

        self.assertEqual(malformed.status_code, 400)
        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(RegistroAsistencia.objects.count(), 0)

    def test_sensitive_pages_require_login(self):
        self.client.logout()

        response = self.client.get(reverse('dashboard'))
        export_response = self.client.get(reverse('exportar_reporte_csv'))
        search_response = self.client.get(reverse('buscar_estudiante'), {'dni': self.student.dni})
        photo_response = self.client.get(reverse('foto_estudiante', args=[self.student.dni]))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(export_response.status_code, 302)
        self.assertEqual(search_response.status_code, 302)
        self.assertEqual(photo_response.status_code, 302)

    def test_registration_and_dashboard_render_guidance_and_accessible_controls(self):
        registration = self.client.get(reverse('pantalla_registro'))
        dashboard = self.client.get(reverse('dashboard'))

        self.assertContains(registration, 'for="input-dni"')
        self.assertContains(registration, 'SEM 12')
        self.assertContains(registration, 'aria-live="polite"')
        self.assertContains(dashboard, 'Sincronizar con Supabase')
        self.assertContains(dashboard, 'SEM 14')
        self.assertContains(dashboard, 'MENÚ PRINCIPAL')

    def test_dashboard_explains_sync_failure_without_losing_local_data(self):
        with patch(
            'asistencia.views.sync_to_supabase',
            side_effect=SupabaseSyncError('Falta configurar SUPABASE_URL para este servidor.'),
        ):
            response = self.client.post(reverse('sincronizar_supabase'), follow=True)

        self.assertContains(response, 'Falta configurar SUPABASE_URL')
        self.assertTrue(Estudiante.objects.filter(dni=self.student.dni).exists())


class SupabaseSyncTests(TestCase):
    def test_sync_reports_missing_credentials(self):
        with override_settings(SUPABASE_URL='', SUPABASE_SECRET_KEY=''):
            with self.assertRaises(SupabaseSyncError):
                sync_to_supabase()

    def test_sync_rejects_non_https_endpoint(self):
        with override_settings(
            SUPABASE_URL='http://example.supabase.co',
            SUPABASE_SECRET_KEY='test-service-key',
        ):
            with self.assertRaises(SupabaseSyncError):
                sync_to_supabase()

    @override_settings(
        SUPABASE_URL='https://example.supabase.co',
        SUPABASE_SECRET_KEY='test-service-key',
    )
    @patch('asistencia.supabase_sync.urlopen')
    def test_sync_upserts_students_before_attendance_without_photos(self, mock_urlopen):
        mock_urlopen.return_value.__enter__.return_value = None
        student = Estudiante.objects.create(
            dni='87654321',
            nombres='Luis',
            apellidos='Rojas',
            grado='2.º',
            seccion='A',
            foto='estudiantes/luis.jpg',
        )
        RegistroAsistencia.objects.create(estudiante=student, estado='FALTA')

        counts = sync_to_supabase()

        self.assertEqual(counts, (1, 1))
        self.assertEqual(mock_urlopen.call_count, 2)
        student_payload = json.loads(mock_urlopen.call_args_list[0].args[0].data)
        attendance_payload = json.loads(mock_urlopen.call_args_list[1].args[0].data)
        self.assertNotIn('foto', student_payload[0])
        self.assertEqual(attendance_payload[0]['estado'], 'FALTA')
