import csv
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase

from portal.models import Batch, Period, SourceFile, SyncRun
from portal.services.files import RV_COLUMNS, TRAMA_COLUMNS
from portal.services.sync import synchronize
from portal.services.validation import validate_batch


class WorkflowTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.folder = self.root / "08_AGOSTO" / "AJ DEMO" / "2026.08.18 - SP01 - CASO DEMO"
        self.folder.mkdir(parents=True)
        self.user = get_user_model().objects.create_user("tester", password="x")
        self.period = Period.objects.create(year=2026, month=8, mode=Period.Mode.DEMO, source_root=str(self.root))

    def tearDown(self):
        self.temp.cleanup()

    def write_sources(self, blank_account=False):
        with (self.folder / "SAP_Registro_de_Ventas.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(RV_COLUMNS)
            writer.writerow(["SP01-1", "1", "CLIENTE DEMO", "20123456789", "18/08/2026", "17/09/2026", "REC1", "18/08/2026", "100.00", "0", "18.00", "118.00"])
        with (self.folder / "SAP_Trama_Carga_Asiento.csv").open("w", encoding="cp1252", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(TRAMA_COLUMNS)
            writer.writerow(["1", "180826", "I6", "PE02", "180826", "180826", "PEN", "SP01-AJUSTES VARIOS", "AjusteSP01", "14", "4250000", "/", "118.00", "/", "170926", "/", "DEMO", "SP01-AJUSTES VARIOS", "/", "/", "/", "/", "X", "/", "/", "/", "/", "/", "/", "/", "/", "/"])
            writer.writerow(["2", "/", "/", "/", "/", "/", "/", "SP01-AJUSTES VARIOS", "/", "40", "" if blank_account else "4209010111", "/", "118.00", "/", "/", "/", "/", "SP01-AJUSTES VARIOS", "/", "09H0A000", "/", "/", "/", "D1", "/", "/", "/", "/", "/", "/", "/", "/"])

    def test_sync_is_idempotent_and_marks_exact_duplicates(self):
        self.write_sources()
        duplicate = self.folder / "copia"
        duplicate.mkdir()
        (duplicate / "SAP_Registro_de_Ventas.csv").write_bytes((self.folder / "SAP_Registro_de_Ventas.csv").read_bytes())
        first = synchronize(self.period, self.user)
        second = synchronize(self.period, self.user)
        self.assertEqual(first.status, SyncRun.Status.COMPLETED)
        self.assertEqual(second.new, 0)
        self.assertEqual(SourceFile.objects.filter(period=self.period).count(), 3)
        self.assertGreaterEqual(first.duplicated, 1)

    def test_verified_rules_pass_but_external_controls_remain_pending(self):
        self.write_sources()
        synchronize(self.period, self.user)
        batch = Batch.objects.get(source_folder="08_AGOSTO/AJ DEMO/2026.08.18 - SP01 - CASO DEMO")
        results = validate_batch(batch)
        batch.refresh_from_db()
        self.assertFalse(any(item.status == "ERROR" for item in results))
        self.assertTrue(any(item.status == "PENDING" for item in results))
        self.assertEqual(batch.validation_state, Batch.ValidationState.PENDING)
        self.assertEqual(batch.amount_total, 118)

    def test_blank_in_trama_is_blocking(self):
        self.write_sources(blank_account=True)
        synchronize(self.period, self.user)
        batch = Batch.objects.get()
        validate_batch(batch)
        batch.refresh_from_db()
        self.assertEqual(batch.validation_state, Batch.ValidationState.ERROR)
        self.assertTrue(batch.validation_results.filter(rule__code="TRAMA_NO_BLANKS", status="ERROR").exists())
