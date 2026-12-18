import csv
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from portal.models import Period
from portal.services.sync import synchronize
from portal.services.validation import validate_batch


class Command(BaseCommand):
    help = "Crea un usuario y fuentes sintéticas para demostrar el flujo sin datos corporativos."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="admin")
        parser.add_argument("--password", default="Cambiar123!")

    def handle(self, *args, **options):
        base = Path(__file__).resolve().parents[3] / "sample_data" / "demo" / "08_AGOSTO" / "AJ ANALISTA DEMO" / "2026.08.18 - SP01 - AJUSTE DEMO"
        base.mkdir(parents=True, exist_ok=True)
        rv = base / "SAP_Registro_de_Ventas.csv"
        with rv.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["DOCUMENTO_AUT", "CUSTOMER_ID", "CLIENTE", "RUC", "FECHA_EMI", "FECHA_VENC", "RECIBO", "EMISION_RECIBO", "MONTO_IGV", "MONTO_NO_IGV", "IGV", "TOTAL"])
            writer.writerow(["SP01-0000000001", "100001", "CLIENTE DEMO", "20123456789", "18/08/2026", "17/09/2026", "REC-0001", "18/08/2026", "100.00", "0.00", "18.00", "118.00"])
        columns = [
            "Tipoderegistro", "FechaDocumento", "Clasedocumento", "Sociedad", "FechaContabilización", "FechadeConversión", "Moneda", "Referencia", "CabeceraDocumento", "Clavecontabilización", "Cuenta", "CME", "Montoenmonedadocumento", "Condicionesdepago", "Fechabasecálculovencimiento", "Clavebloqueodepago", "Asignación", "Texto", "CentroCosto", "CentroBeneficio", "NroOrden", "Tipodecambio", "CalcularIVA", "IndicadordeIVA", "Indicadorderetención", "Posiciónfinanciera", "PeriodoContable", "ViadePago", "Centrogestor", "División", "Montoenmonedalocal", "Montoenmonedaengrupo",
        ]
        trama = base / "SAP_Trama_Carga_Asiento.csv"
        with trama.open("w", encoding="cp1252", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            writer.writerow(["1", "180826", "I6", "PE02", "180826", "180826", "PEN", "SP01-AJUSTES VARIOS", "AjusteSP01", "14", "4250000", "/", "118.00", "/", "170926", "/", "DEMO", "SP01-AJUSTES VARIOS", "/", "/", "/", "/", "X", "/", "/", "/", "/", "/", "/", "/", "/", "/"])
            writer.writerow(["2", "/", "/", "/", "/", "/", "/", "SP01-AJUSTES VARIOS", "/", "40", "4209010111", "/", "118.00", "/", "/", "/", "/", "SP01-AJUSTES VARIOS", "/", "09H0A000", "/", "/", "/", "D1", "/", "/", "/", "/", "/", "/", "/", "/"])

        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(username=options["username"], defaults={"is_staff": True, "is_superuser": True})
        if created:
            user.set_password(options["password"])
            user.save()
        period, _ = Period.objects.update_or_create(year=2026, month=8, mode=Period.Mode.DEMO, defaults={"source_root": str(base.parents[2]), "active": True})
        run = synchronize(period, user)
        for batch in period.batches.all():
            validate_batch(batch)
        self.stdout.write(self.style.SUCCESS(f"Demo lista: {run.detected} archivos, {run.batches} lote(s). Usuario: {user.username}"))
