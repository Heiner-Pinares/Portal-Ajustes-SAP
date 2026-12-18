from __future__ import annotations

import csv
import hashlib
import io
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from portal.forms import PeriodForm, SAPConfirmationForm
from portal.models import AuditEvent, Batch, Observation, Period, SAPLoad, SAPLoadItem, SyncRun, ValidationResult
from portal.services.audit import record_event
from portal.services.sync import synchronize
from portal.services.validation import validate_batch


def _selected_period(request):
    value = request.GET.get("period") or request.POST.get("period") or request.session.get("period_id")
    period = Period.objects.filter(pk=value).first() if value else Period.objects.first()
    if period:
        request.session["period_id"] = period.pk
    return period


@login_required
def dashboard(request):
    period = _selected_period(request)
    batches = Batch.objects.filter(period=period) if period else Batch.objects.none()
    context = {
        "period": period,
        "periods": Period.objects.all(),
        "stats": {
            "batches": batches.count(),
            "available": batches.filter(validation_state=Batch.ValidationState.PASS).count(),
            "observed": batches.filter(validation_state=Batch.ValidationState.ERROR).count(),
            "pending": batches.filter(validation_state=Batch.ValidationState.PENDING).count(),
            "amount": batches.aggregate(value=Sum("amount_total"))["value"] or Decimal("0"),
        },
        "recent_batches": batches.select_related("analyst")[:12],
        "last_sync": SyncRun.objects.filter(period=period).first() if period else None,
        "open_observations": Observation.objects.filter(batch__period=period, status=Observation.Status.OPEN).select_related("batch", "result__rule")[:10] if period else [],
    }
    return render(request, "portal/dashboard.html", context)


@login_required
@permission_required("portal.add_period", raise_exception=True)
def period_create(request):
    form = PeriodForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        period = form.save()
        record_event("period.created", period, request.user, {"mode": period.mode})
        messages.success(request, "Periodo registrado.")
        return redirect(f"/?period={period.pk}")
    return render(request, "portal/period_form.html", {"form": form})


@login_required
@permission_required("portal.add_syncrun", raise_exception=True)
def sync_period(request, pk):
    if request.method != "POST":
        return redirect("dashboard")
    period = get_object_or_404(Period, pk=pk)
    run = synchronize(period, request.user)
    record_event("sync.completed", run, request.user, {"status": run.status, "detected": run.detected, "errors": run.errors})
    if run.status == SyncRun.Status.FAILED:
        messages.error(request, f"Sincronización fallida: {run.error_message}")
    else:
        messages.success(request, f"Sincronización {run.get_status_display().lower()}: {run.detected} archivos, {run.batches} lotes.")
    return redirect(f"/?period={period.pk}")


@login_required
def batch_list(request):
    period = _selected_period(request)
    batches = Batch.objects.filter(period=period).select_related("analyst") if period else Batch.objects.none()
    for field in ("series", "validation_state", "state"):
        value = request.GET.get(field)
        if value:
            batches = batches.filter(**{field: value})
    query = request.GET.get("q", "").strip()
    if query:
        batches = batches.filter(Q(code__icontains=query) | Q(title__icontains=query) | Q(analyst__display_name__icontains=query))
    return render(request, "portal/batch_list.html", {"period": period, "periods": Period.objects.all(), "batches": batches, "series_choices": Batch.Series.choices, "validation_choices": Batch.ValidationState.choices})


@login_required
def batch_detail(request, pk):
    batch = get_object_or_404(Batch.objects.select_related("period", "analyst"), pk=pk)
    return render(request, "portal/batch_detail.html", {"batch": batch, "files": batch.batch_files.select_related("source_file"), "results": batch.validation_results.select_related("rule", "source_file"), "observations": batch.observations.all()})


@login_required
@permission_required("portal.add_validationresult", raise_exception=True)
def batch_validate(request, pk):
    batch = get_object_or_404(Batch, pk=pk)
    if request.method == "POST":
        outputs = validate_batch(batch)
        record_event("batch.validated", batch, request.user, {"results": len(outputs), "state": batch.validation_state})
        messages.success(request, f"Validación completada con {len(outputs)} controles.")
    return redirect("batch_detail", pk=batch.pk)


@login_required
def observation_list(request):
    period = _selected_period(request)
    observations = Observation.objects.filter(batch__period=period).select_related("batch", "result__rule", "assigned_to") if period else Observation.objects.none()
    status = request.GET.get("status")
    if status:
        observations = observations.filter(status=status)
    return render(request, "portal/observation_list.html", {"period": period, "periods": Period.objects.all(), "observations": observations, "status_choices": Observation.Status.choices})


@login_required
@permission_required("portal.change_observation", raise_exception=True)
def observation_resolve(request, pk):
    observation = get_object_or_404(Observation, pk=pk)
    if request.method == "POST":
        resolution = request.POST.get("resolution", "").strip()
        if not resolution:
            messages.error(request, "La resolución es obligatoria.")
        else:
            observation.status = Observation.Status.RESOLVED
            observation.resolution = resolution
            observation.assigned_to = request.user
            observation.save()
            record_event("observation.resolved", observation, request.user, {"batch": observation.batch.code})
            messages.success(request, "Observación atendida; revalide el lote cuando exista una nueva versión.")
    return redirect("observation_list")


@login_required
def load_list(request):
    period = _selected_period(request)
    loads = SAPLoad.objects.filter(period=period).annotate(batch_count=Count("items")) if period else SAPLoad.objects.none()
    eligible = Batch.objects.filter(period=period).exclude(validation_state=Batch.ValidationState.ERROR).filter(sap_load_item__isnull=True) if period else Batch.objects.none()
    return render(request, "portal/load_list.html", {"period": period, "periods": Period.objects.all(), "loads": loads, "eligible": eligible})


@login_required
@permission_required("portal.add_sapload", raise_exception=True)
@transaction.atomic
def load_create(request):
    if request.method != "POST":
        return redirect("load_list")
    period = get_object_or_404(Period, pk=request.POST.get("period"))
    selected = list(Batch.objects.select_for_update().filter(period=period, pk__in=request.POST.getlist("batches"), sap_load_item__isnull=True))
    if not selected:
        messages.error(request, "Seleccione al menos un lote disponible.")
        return redirect(f"/cargas/?period={period.pk}")
    if period.mode == Period.Mode.REAL and any(item.validation_state != Batch.ValidationState.PASS for item in selected):
        messages.error(request, "En operación real solo se admiten lotes conformes y sin verificaciones pendientes.")
        return redirect(f"/cargas/?period={period.pk}")
    today = timezone.localdate()
    sequence = SAPLoad.objects.filter(period=period).count() + 1
    code = f"CARGA-{period.year}{period.month:02d}-{sequence:03d}"
    load = SAPLoad.objects.create(
        code=code,
        period=period,
        state=SAPLoad.State.PREPARED,
        demo_only=period.mode == Period.Mode.DEMO,
        document_count=sum(item.document_count for item in selected),
        record_count=sum(item.record_count for item in selected),
        amount_total=sum((item.amount_total or Decimal("0")) for item in selected),
        output_name=f"NO_CARGAR_SAP_{code}_{today:%d%m%y}.txt" if period.mode == Period.Mode.DEMO else "",
        created_by=request.user,
    )
    for batch in selected:
        SAPLoadItem.objects.create(load=load, batch=batch)
        batch.state = Batch.State.GROUPED
        batch.save(update_fields=["state", "updated_at"])
    content = f"NO CARGAR SAP\nCarga: {load.code}\nLotes: {','.join(item.code for item in selected)}\nTotal: {load.amount_total}\n"
    load.output_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    load.save(update_fields=["output_sha256", "updated_at"])
    record_event("sap_load.prepared", load, request.user, {"demo_only": load.demo_only, "batches": [item.code for item in selected]})
    messages.success(request, f"{load.code} preparada. La salida demo está marcada NO CARGAR SAP.")
    return redirect("load_detail", pk=load.pk)


@login_required
def load_detail(request, pk):
    load = get_object_or_404(SAPLoad.objects.select_related("period", "created_by"), pk=pk)
    form = SAPConfirmationForm()
    return render(request, "portal/load_detail.html", {"load": load, "items": load.items.select_related("batch"), "confirmations": load.confirmations.all(), "form": form})


@login_required
@permission_required("portal.add_sapconfirmation", raise_exception=True)
@transaction.atomic
def load_confirm(request, pk):
    load = get_object_or_404(SAPLoad.objects.select_for_update(), pk=pk)
    if request.method != "POST":
        return redirect("load_detail", pk=pk)
    if load.demo_only:
        messages.error(request, "Una carga demo no puede confirmarse como ejecutada en SAP.")
        return redirect("load_detail", pk=pk)
    form = SAPConfirmationForm(request.POST)
    if form.is_valid():
        confirmation = form.save(commit=False)
        confirmation.load = load
        confirmation.confirmed_by = request.user
        confirmation.save()
        state_map = {"VERIFIED": SAPLoad.State.CONFIRMED, "PARTIAL": SAPLoad.State.PARTIAL, "ERROR": SAPLoad.State.ERROR, "CANCELLED": SAPLoad.State.CANCELLED}
        load.state = state_map[confirmation.result]
        load.save(update_fields=["state", "updated_at"])
        record_event("sap_load.confirmed", load, request.user, {"result": confirmation.result, "sap_document": confirmation.sap_document})
        messages.success(request, "Confirmación registrada con trazabilidad.")
    else:
        messages.error(request, "Revise los datos de confirmación.")
    return redirect("load_detail", pk=pk)


@login_required
def consolidated_export(request, pk):
    period = get_object_or_404(Period, pk=pk)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="consolidado_{period.year}_{period.month:02d}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["LOTE", "PERIODO", "ANALISTA", "SERIE", "ESTADO", "VALIDACION", "DOCUMENTOS", "REGISTROS", "IMPORTE", "CARPETA_ORIGEN"])
    for batch in Batch.objects.filter(period=period).select_related("analyst"):
        writer.writerow([batch.code, f"{period.month:02d}/{period.year}", batch.analyst.display_name if batch.analyst else "", batch.series, batch.state, batch.validation_state, batch.document_count, batch.record_count, batch.amount_total or "", batch.source_folder])
    record_event("consolidated.exported", period, request.user, {"date": date.today().isoformat()})
    return response


@login_required
def audit_list(request):
    return render(request, "portal/audit_list.html", {"events": AuditEvent.objects.select_related("actor")[:300]})

