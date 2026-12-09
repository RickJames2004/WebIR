from django.core.management.base import BaseCommand, CommandError

from asistencia.supabase_sync import SupabaseSyncError, sync_to_supabase


class Command(BaseCommand):
    help = 'Sincroniza estudiantes y registros locales con Supabase.'

    def handle(self, *args, **options):
        try:
            estudiantes, registros = sync_to_supabase()
        except SupabaseSyncError as error:
            raise CommandError(str(error)) from error

        self.stdout.write(
            self.style.SUCCESS(
                f'Sincronización completada: {estudiantes} estudiantes y {registros} registros.'
            )
        )
