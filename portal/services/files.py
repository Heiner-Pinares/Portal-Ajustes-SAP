from __future__ import annotations

import csv
import hashlib
import re
import zipfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path, PurePosixPath

from django.conf import settings


TRAMA_COLUMNS = (
    "Tipoderegistro", "FechaDocumento", "Clasedocumento", "Sociedad",
    "FechaContabilización", "FechadeConversión", "Moneda", "Referencia",
    "CabeceraDocumento", "Clavecontabilización", "Cuenta", "CME",
    "Montoenmonedadocumento", "Condicionesdepago", "Fechabasecálculovencimiento",
    "Clavebloqueodepago", "Asignación", "Texto", "CentroCosto", "CentroBeneficio",
    "NroOrden", "Tipodecambio", "CalcularIVA", "IndicadordeIVA",
    "Indicadorderetención", "Posiciónfinanciera", "PeriodoContable", "ViadePago",
    "Centrogestor", "División", "Montoenmonedalocal", "Montoenmonedaengrupo",
)
RV_COLUMNS = (
    "DOCUMENTO_AUT", "CUSTOMER_ID", "CLIENTE", "RUC", "FECHA_EMI", "FECHA_VENC",
    "RECIBO", "EMISION_RECIBO", "MONTO_IGV", "MONTO_NO_IGV", "IGV", "TOTAL",
)


class SourceReadError(Exception):
    pass


@dataclass(frozen=True)
class DelimitedFile:
    path: Path
    encoding: str
    delimiter: str
    headers: tuple[str, ...]
    rows: tuple[dict[str, str], ...]
    row_widths: tuple[int, ...]


def hash_file_stable(path: Path) -> tuple[str, int, int]:
    before = path.stat()
    if before.st_size > settings.SYNC_MAX_FILE_BYTES:
        raise SourceReadError(f"Archivo supera el límite configurado: {before.st_size} bytes")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise SourceReadError("El archivo cambió durante la lectura")
    return digest.hexdigest(), after.st_size, after.st_mtime_ns


def decode_source(raw: bytes) -> tuple[str, str]:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise SourceReadError("No se pudo identificar la codificación")


def read_delimited(path: Path) -> DelimitedFile:
    text, encoding = decode_source(path.read_bytes())
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise SourceReadError("Archivo vacío")
    sample = "\n".join(lines[:30])
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;|\t").delimiter
    except csv.Error:
        counts = {item: sample.count(item) for item in [",", ";", "|", "\t"]}
        delimiter = max(counts, key=counts.get)
        if counts[delimiter] == 0:
            raise SourceReadError("No se pudo identificar el delimitador")
    parsed = list(csv.reader(lines, delimiter=delimiter))
    headers = tuple(item.strip() for item in parsed[0])
    rows = []
    for values in parsed[1:]:
        padded = values + [""] * max(0, len(headers) - len(values))
        rows.append({header: padded[index].strip() for index, header in enumerate(headers)})
    return DelimitedFile(path, encoding, delimiter, headers, tuple(rows), tuple(len(row) for row in parsed))


def decimal_value(value: str) -> Decimal:
    normalized = value.strip().replace(" ", "")
    if not normalized:
        return Decimal("0")
    if normalized.count(",") == 1 and normalized.count(".") == 0:
        normalized = normalized.replace(",", ".")
    elif normalized.count(",") and normalized.count("."):
        normalized = normalized.replace(",", "")
    try:
        return Decimal(normalized)
    except InvalidOperation as exc:
        raise SourceReadError(f"Importe no válido: {value!r}") from exc


def infer_file_kind(name: str) -> str:
    value = re.sub(r"\s+", " ", name.casefold())
    if "registro" in value and "venta" in value:
        return "SALES_REGISTER"
    if "trama" in value and ("asiento" in value or "carga" in value):
        return "SAP_JOURNAL"
    if "reporte" in value and "ingreso" in value:
        return "INCOME_REPORT"
    if "spool" in value:
        return "SPOOL"
    suffix = Path(name).suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        return "WORKBOOK"
    if suffix in {".zip", ".7z"}:
        return "ARCHIVE"
    return "OTHER"


def archive_manifest(path: Path) -> dict:
    suffix = path.suffix.lower()
    if suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > settings.ARCHIVE_MAX_ENTRIES:
                raise SourceReadError("Comprimido supera el límite de entradas")
            total = sum(item.file_size for item in infos)
            if total > settings.ARCHIVE_MAX_UNCOMPRESSED_BYTES:
                raise SourceReadError("Comprimido supera el límite descomprimido")
            unsafe = [item.filename for item in infos if not is_safe_member(item.filename)]
            if unsafe:
                raise SourceReadError(f"Rutas inseguras dentro del ZIP: {unsafe[:3]}")
            return {"entries": len(infos), "uncompressed_bytes": total, "names": [item.filename for item in infos[:200]]}
    if suffix == ".7z":
        import py7zr

        with py7zr.SevenZipFile(path, "r") as archive:
            infos = archive.list()
            if len(infos) > settings.ARCHIVE_MAX_ENTRIES:
                raise SourceReadError("Comprimido supera el límite de entradas")
            total = sum((item.uncompressed or 0) for item in infos)
            if total > settings.ARCHIVE_MAX_UNCOMPRESSED_BYTES:
                raise SourceReadError("Comprimido supera el límite descomprimido")
            unsafe = [item.filename for item in infos if not is_safe_member(item.filename)]
            if unsafe:
                raise SourceReadError(f"Rutas inseguras dentro del 7z: {unsafe[:3]}")
            return {"entries": len(infos), "uncompressed_bytes": total, "names": [item.filename for item in infos[:200]]}
    return {}


def is_safe_member(name: str) -> bool:
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:/", normalized):
        return False
    return ".." not in PurePosixPath(normalized).parts

