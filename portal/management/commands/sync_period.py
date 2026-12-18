from django.core.management.base import BaseCommand, CommandError

from portal.models import Period
from portal.services.sync import synchronize
from portal.services.validation import validate_batch


class Command(BaseCommand):
    help = "Sincroniza y valida un periodo; apto para el Programador de tareas de Windows."

    def add_arguments(self, parser):
        parser.add_argument("period_id", type=int)
        parser.add_argument("--validate", action="store_true")

    def handle(self, *args, **options):
        try:
            period = Period.objects.get(pk=options["period_id"])
        except Period.DoesNotExist as exc:
            raise CommandError("Periodo no encontrado") from exc
        run = synchronize(period)
        if options["validate"] and run.status != run.Status.FAILED:
            for batch in period.batches.all():
                validate_batch(batch)
        self.stdout.write(f"{run.status}: detectados={run.detected} nuevos={run.new} actualizados={run.updated} errores={run.errors}")
