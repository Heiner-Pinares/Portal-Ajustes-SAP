from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from portal.models import Batch, BatchFile, Observation, ValidationResult, ValidationRule
from portal.services.files import RV_COLUMNS, TRAMA_COLUMNS, SourceReadError, decimal_value, read_delimited


RULES = (
    ("FILES_REQUIRED", "Archivos operativos obligatorios", "STRUCTURE", "Debe existir Registro de Ventas y trama de asiento.", "MAN-390 v2 3.1.5.2", True),
    ("RV_SCHEMA_12", "Estructura del Registro de Ventas", "STRUCTURE", "El archivo debe tener las 12 columnas históricas verificadas.", "Histórico agosto 2026 y macro Carga_SAP", True),
    ("TRAMA_SCHEMA_32", "Estructura de trama SAP", "STRUCTURE", "La trama debe contener las 32 columnas verificadas.", "MAN-390 v2 3.1.6 e histórico agosto 2026", True),
    ("TRAMA_NO_BLANKS", "Campos vacíos en trama", "STRUCTURE", "Las posiciones deben usar valor o palote; los vacíos pueden causar rechazo.", "MAN-390 v2 3.1.6.49 y 3.1.7.11", True),
    ("RV_ROW_TOTAL", "Cuadre por registro de ventas", "ACCOUNTING", "MONTO_IGV + MONTO_NO_IGV + IGV debe coincidir con TOTAL.", "MAN-390 v2 3.1.6.9", True),
    ("TRAMA_KEY_BALANCE", "Cuadre de claves contables", "ACCOUNTING", "14/04 debe cuadrar con 40/50 según la combinación presente.", "MAN-390 v2 3.1.6.12-13", True),
    ("TRAMA_DOCUMENT_CLASS", "Clase de documento permitida", "BUSINESS", "Las clases verificadas son I6, I7 e I8.", "MAN-390 v2 3.1.6.38", True),
    ("RV_RECEIPT_PREFIX", "Prefijo de recibo no permitido", "BUSINESS", "RV no debe contener recibos TP02 o SP02.", "MAN-390 v2 3.1.10.18", True),
    ("RV_DATES", "Fechas del Registro de Ventas", "BUSINESS", "La emisión corresponde al mes y el vencimiento no es anterior.", "MAN-390 v2 3.1.10.18", True),
    ("AUTHORIZED_DOCUMENTS", "Conciliación Documentos Autorizados", "EXTERNAL", "Requiere última versión y monto OAC autorizado.", "MAN-390 v2 3.1.4", True),
    ("ORACLE_VALIDATIONS", "Consultas Oracle", "EXTERNAL", "Consultas y esquemas aún no proporcionados.", "PENDIENTES.md", True),
    ("SAP_JOB_VERIFICATION", "Resultado de carga SAP", "SAP", "Requiere revisión autorizada de Z02RTPTR_0520 y SM35.", "MAN-390 v2 3.1.7", True),
)


def ensure_rules() -> dict[str, ValidationRule]:
    output = {}
    for code, title, category, description, reference, blocking in RULES:
        rule, _ = ValidationRule.objects.update_or_create(
            code=code,
            version=1,
            defaults={
                "title": title,
                "category": category,
                "description": description,
                "source_reference": reference,
                "blocking": blocking,
                "active": True,
            },
        )
        output[code] = rule
    return output


def parse_date(value: str):
    clean = value.strip()
    if not clean or clean == "/":
        return None
    for fmt in ("%d%m%y", "%d%m%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(clean, fmt).date()
        except ValueError:
            continue
    raise ValueError(clean)


def result(batch, rules, code, status, expected="", actual="", evidence="", source_file=None, row_number=None, difference=None):
    return ValidationResult.objects.create(
        batch=batch,
        rule=rules[code],
        status=status,
        expected=str(expected),
        actual=str(actual),
        evidence=evidence,
        source_file=source_file,
        row_number=row_number,
        difference=difference,
    )


@transaction.atomic
def validate_batch(batch: Batch) -> list[ValidationResult]:
    rules = ensure_rules()
    batch.validation_results.all().delete()
    links = list(batch.batch_files.select_related("source_file"))
    rv_links = [item for item in links if item.kind == BatchFile.Kind.SALES_REGISTER and item.source_file.state == "ACTIVE"]
    trama_links = [item for item in links if item.kind == BatchFile.Kind.SAP_JOURNAL and item.source_file.state == "ACTIVE"]
    outputs = []
    missing = []
    if not rv_links:
        missing.append("SAP_Registro_de_Ventas.csv")
    if not trama_links:
        missing.append("SAP_Trama_Carga_Asiento.csv")
    outputs.append(result(batch, rules, "FILES_REQUIRED", "ERROR" if missing else "PASS", "RV y trama", ", ".join(missing) if missing else "Ambos presentes"))

    root = Path(batch.period.source_root)
    total = Decimal("0")
    records = 0
    for link in rv_links:
        path = root / link.source_file.relative_path
        try:
            data = read_delimited(path)
            schema_ok = data.headers == RV_COLUMNS and all(width == 12 for width in data.row_widths)
            outputs.append(result(batch, rules, "RV_SCHEMA_12", "PASS" if schema_ok else "ERROR", "12 columnas: " + ", ".join(RV_COLUMNS), f"{len(data.headers)} columnas", source_file=link.source_file))
            bad_total = []
            bad_prefix = []
            bad_dates = []
            for index, row in enumerate(data.rows, 2):
                records += 1
                try:
                    computed = decimal_value(row.get("MONTO_IGV", "")) + decimal_value(row.get("MONTO_NO_IGV", "")) + decimal_value(row.get("IGV", ""))
                    reported = decimal_value(row.get("TOTAL", ""))
                    total += reported
                    if abs(computed - reported) > Decimal("0.02"):
                        bad_total.append((index, computed, reported))
                except SourceReadError as exc:
                    bad_total.append((index, "importe inválido", str(exc)))
                receipt = row.get("RECIBO", "").upper()
                if receipt.startswith(("TP02", "SP02")):
                    bad_prefix.append((index, receipt))
                try:
                    issue = parse_date(row.get("FECHA_EMI", ""))
                    due = parse_date(row.get("FECHA_VENC", ""))
                    if not issue or issue.year != batch.period.year or issue.month != batch.period.month or (due and due < issue):
                        bad_dates.append((index, issue, due))
                except ValueError:
                    bad_dates.append((index, row.get("FECHA_EMI"), row.get("FECHA_VENC")))
            outputs.append(result(batch, rules, "RV_ROW_TOTAL", "ERROR" if bad_total else "PASS", "Diferencia <= 0.02", f"{len(bad_total)} filas observadas", evidence=str(bad_total[:10]), source_file=link.source_file))
            outputs.append(result(batch, rules, "RV_RECEIPT_PREFIX", "ERROR" if bad_prefix else "PASS", "Sin TP02/SP02", f"{len(bad_prefix)} recibos observados", evidence=str(bad_prefix[:10]), source_file=link.source_file))
            outputs.append(result(batch, rules, "RV_DATES", "ERROR" if bad_dates else "PASS", f"Emisión {batch.period.month:02d}/{batch.period.year}; vencimiento >= emisión", f"{len(bad_dates)} filas observadas", evidence=str(bad_dates[:10]), source_file=link.source_file))
        except Exception as exc:
            outputs.append(result(batch, rules, "RV_SCHEMA_12", "ERROR", "Archivo legible", f"{type(exc).__name__}: {exc}", source_file=link.source_file))

    for link in trama_links:
        path = root / link.source_file.relative_path
        try:
            data = read_delimited(path)
            schema_ok = data.headers == TRAMA_COLUMNS and all(width == 32 for width in data.row_widths)
            outputs.append(result(batch, rules, "TRAMA_SCHEMA_32", "PASS" if schema_ok else "ERROR", "32 columnas verificadas", f"{len(data.headers)} columnas", source_file=link.source_file))
            blanks = []
            classes = []
            by_key = defaultdict(lambda: Decimal("0"))
            for index, row in enumerate(data.rows, 2):
                for field, value in row.items():
                    if value == "":
                        blanks.append((index, field))
                key = row.get("Clavecontabilización", "").strip()
                if key and key != "/":
                    key = key.zfill(2)
                    by_key[key] += decimal_value(row.get("Montoenmonedadocumento", ""))
                document_class = row.get("Clasedocumento", "").strip()
                if document_class and document_class != "/" and document_class not in {"I6", "I7", "I8"}:
                    classes.append((index, document_class))
            outputs.append(result(batch, rules, "TRAMA_NO_BLANKS", "ERROR" if blanks else "PASS", "Valor o / en las 32 posiciones", f"{len(blanks)} campos vacíos", evidence=str(blanks[:20]), source_file=link.source_file))
            outputs.append(result(batch, rules, "TRAMA_DOCUMENT_CLASS", "ERROR" if classes else "PASS", "I6, I7 o I8", f"{len(classes)} valores no permitidos", evidence=str(classes[:10]), source_file=link.source_file))
            expected = None
            header = by_key["14"] if "14" in by_key else by_key["04"] if "04" in by_key else None
            if "14" in by_key and "40" in by_key and "50" in by_key:
                expected = by_key["40"] - by_key["50"]
            elif "14" in by_key and "40" in by_key:
                expected = by_key["40"]
            elif "04" in by_key and "50" in by_key:
                expected = by_key["50"]
            difference = abs(header - expected) if header is not None and expected is not None else None
            balance_status = "PASS" if difference is not None and difference <= Decimal("0.02") else "ERROR"
            outputs.append(result(batch, rules, "TRAMA_KEY_BALANCE", balance_status, expected if expected is not None else "Combinación 14/40, 04/50 o 14/40/50", header if header is not None else dict(by_key), difference=difference, source_file=link.source_file))
        except Exception as exc:
            outputs.append(result(batch, rules, "TRAMA_SCHEMA_32", "ERROR", "Archivo legible", f"{type(exc).__name__}: {exc}", source_file=link.source_file))

    for code in ("AUTHORIZED_DOCUMENTS", "ORACLE_VALIDATIONS", "SAP_JOB_VERIFICATION"):
        outputs.append(result(batch, rules, code, "PENDING", "Fuente autorizada disponible", "No configurada/no ejecutada"))

    batch.amount_total = total if rv_links else None
    batch.record_count = records
    batch.document_count = records
    batch.last_validated_at = timezone.now()
    statuses = {item.status for item in outputs}
    if "ERROR" in statuses:
        batch.validation_state = Batch.ValidationState.ERROR
        batch.state = Batch.State.OBSERVED
    elif "WARNING" in statuses:
        batch.validation_state = Batch.ValidationState.WARNING
        batch.state = Batch.State.OBSERVED
    elif "PENDING" in statuses:
        batch.validation_state = Batch.ValidationState.PENDING
        batch.state = Batch.State.TO_VALIDATE
    else:
        batch.validation_state = Batch.ValidationState.PASS
        batch.state = Batch.State.AVAILABLE
    batch.save()
    Observation.objects.filter(batch=batch, status=Observation.Status.OPEN).delete()
    for item in outputs:
        if item.status in {ValidationResult.Status.ERROR, ValidationResult.Status.WARNING}:
            Observation.objects.create(batch=batch, result=item, title=item.rule.title, detail=item.evidence or item.actual, severity=item.status)
    return outputs

