from __future__ import annotations

import hashlib
import re
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from portal.models import Analyst, Batch, BatchFile, SourceFile, SourceFileVersion, SyncRun
from portal.services.files import SourceReadError, archive_manifest, hash_file_stable, infer_file_kind


MONTH_PATTERN = re.compile(r"^(?P<number>0?[1-9]|1[0-2])[_ -]", re.IGNORECASE)


def derive_series(value: str) -> str:
    found = {series for series in ("SP01", "SP02", "SB99") if series in value.upper()}
    if len(found) == 1:
        return found.pop()
    if len(found) > 1:
        return Batch.Series.MIXED
    return Batch.Series.UNKNOWN


def analyst_name(relative: Path) -> str:
    parts = relative.parts
    if not parts:
        return "POR IDENTIFICAR"
    if MONTH_PATTERN.match(parts[0]) and len(parts) > 1:
        return parts[1]
    return parts[0]


def batch_folder(relative: Path) -> Path:
    parent = relative.parent
    if parent == Path("."):
        return parent
    return parent


def batch_code(period, grouping_key: str) -> str:
    return f"L-{period.year}{period.month:02d}-{grouping_key[:8].upper()}"


@transaction.atomic
def synchronize(period, actor=None) -> SyncRun:
    root = Path(period.source_root).expanduser()
    run = SyncRun.objects.create(period=period, source_root=str(root), started_by=actor)
    try:
        configured_root = root.resolve(strict=True)
        if not configured_root.is_dir():
            raise SourceReadError("La ruta configurada no es una carpeta")
        month_prefix = f"{period.month:02d}_"
        month_candidates = [item for item in configured_root.iterdir() if item.is_dir() and item.name.upper().startswith(month_prefix)]
        scan_root = configured_root
        if len(month_candidates) == 1:
            scan_root = month_candidates[0]
            run.source_root = str(scan_root)
        files = [path for path in scan_root.rglob("*") if path.is_file()]
        if len(files) > 25000:
            raise SourceReadError("La cantidad de archivos supera el límite configurado")
        seen_ids = []
        for path in files:
            relative = path.relative_to(configured_root)
            if any(part.startswith(".") for part in relative.parts):
                run.omitted += 1
                continue
            run.detected += 1
            defaults = {
                "original_name": path.name,
                "extension": path.suffix.lower(),
                "last_seen_in": run,
                "state": SourceFile.State.ACTIVE,
            }
            source, created = SourceFile.objects.get_or_create(period=period, relative_path=relative.as_posix(), defaults=defaults)
            try:
                current_stat = path.stat()
                if not created and source.size == current_stat.st_size and source.modified_ns == current_stat.st_mtime_ns and source.sha256:
                    source.state = SourceFile.State.ACTIVE
                    source.last_seen_in = run
                    source.save(update_fields=["state", "last_seen_in", "updated_at"])
                    seen_ids.append(source.pk)
                    if source.duplicate_of_id:
                        run.duplicated += 1
                    link_to_batch(period, source, relative)
                    continue
                digest, size, modified_ns = hash_file_stable(path)
                changed = source.sha256 and source.sha256 != digest
                source.original_name = path.name
                source.extension = path.suffix.lower()
                source.sha256 = digest
                source.size = size
                source.modified_ns = modified_ns
                source.state = SourceFile.State.ACTIVE
                source.last_seen_in = run
                if created:
                    source.first_seen_in = run
                    run.new += 1
                elif changed:
                    run.updated += 1
                duplicate = SourceFile.objects.filter(period=period, sha256=digest, state=SourceFile.State.ACTIVE).exclude(pk=source.pk).order_by("pk").first()
                source.duplicate_of = duplicate
                if duplicate:
                    run.duplicated += 1
                if source.extension in {".zip", ".7z"}:
                    source.metadata = {**source.metadata, "archive": archive_manifest(path)}
                source.save()
                SourceFileVersion.objects.get_or_create(
                    source_file=source,
                    sha256=digest,
                    defaults={"sync_run": run, "size": size, "modified_ns": modified_ns, "metadata": source.metadata},
                )
                seen_ids.append(source.pk)
                link_to_batch(period, source, relative)
            except Exception as exc:
                source.state = SourceFile.State.ERROR
                source.metadata = {**source.metadata, "read_error": f"{type(exc).__name__}: {exc}"}
                source.last_seen_in = run
                source.save()
                run.errors += 1
        SourceFile.objects.filter(period=period, state=SourceFile.State.ACTIVE).exclude(pk__in=seen_ids).update(state=SourceFile.State.DELETED)
        run.batches = Batch.objects.filter(period=period).count()
        run.status = SyncRun.Status.PARTIAL if run.errors else SyncRun.Status.COMPLETED
    except Exception as exc:
        run.status = SyncRun.Status.FAILED
        run.error_message = f"{type(exc).__name__}: {exc}"
    run.finished_at = timezone.now()
    run.save()
    return run


def link_to_batch(period, source: SourceFile, relative: Path) -> Batch:
    folder = batch_folder(relative)
    key = hashlib.sha256(folder.as_posix().casefold().encode("utf-8")).hexdigest()
    analyst_value = analyst_name(relative)
    analyst, _ = Analyst.objects.get_or_create(display_name=analyst_value)
    title = folder.name if folder.name else source.original_name
    series = derive_series(relative.as_posix())
    confidence = "0.950" if series != Batch.Series.UNKNOWN else "0.650"
    batch, _ = Batch.objects.get_or_create(
        period=period,
        grouping_key=key,
        defaults={
            "code": batch_code(period, key),
            "analyst": analyst,
            "series": series,
            "title": title,
            "source_folder": folder.as_posix(),
            "grouping_confidence": confidence,
            "state": Batch.State.TO_VALIDATE,
            "is_cycle": bool(re.search(r"\bciclo\b|\bC\d{2}[.\-_]\d{2}", title, re.IGNORECASE)),
        },
    )
    kind = infer_file_kind(source.original_name)
    BatchFile.objects.update_or_create(batch=batch, source_file=source, defaults={"kind": kind, "confidence": confidence})
    return batch

