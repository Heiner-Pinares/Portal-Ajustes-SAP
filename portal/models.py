from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Period(TimestampedModel):
    class Mode(models.TextChoices):
        DEMO = "DEMO", "Demo"
        REAL = "REAL", "Operación real"

    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    source_root = models.CharField(max_length=1000, blank=True)
    mode = models.CharField(max_length=8, choices=Mode.choices, default=Mode.DEMO)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["year", "month", "mode"], name="unique_period_mode")]
        ordering = ["-year", "-month"]

    def __str__(self):
        return f"{self.month:02d}/{self.year} ({self.mode})"


class Analyst(TimestampedModel):
    display_name = models.CharField(max_length=180, unique=True)
    folder_aliases = models.JSONField(default=list, blank=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.display_name


class SyncRun(TimestampedModel):
    class Status(models.TextChoices):
        RUNNING = "RUNNING", "En ejecución"
        COMPLETED = "COMPLETED", "Completada"
        PARTIAL = "PARTIAL", "Parcial"
        FAILED = "FAILED", "Fallida"

    period = models.ForeignKey(Period, on_delete=models.PROTECT, related_name="sync_runs")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RUNNING)
    started_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    source_root = models.CharField(max_length=1000)
    detected = models.PositiveIntegerField(default=0)
    new = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    duplicated = models.PositiveIntegerField(default=0)
    omitted = models.PositiveIntegerField(default=0)
    errors = models.PositiveIntegerField(default=0)
    batches = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]


class SourceFile(TimestampedModel):
    class State(models.TextChoices):
        ACTIVE = "ACTIVE", "Activo"
        DELETED = "DELETED", "Ya no está en origen"
        UNSTABLE = "UNSTABLE", "Posiblemente en escritura"
        ERROR = "ERROR", "Error de lectura"

    period = models.ForeignKey(Period, on_delete=models.PROTECT, related_name="files")
    relative_path = models.CharField(max_length=1500)
    original_name = models.CharField(max_length=500)
    extension = models.CharField(max_length=24, blank=True)
    size = models.BigIntegerField(default=0)
    modified_ns = models.BigIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    state = models.CharField(max_length=10, choices=State.choices, default=State.ACTIVE)
    duplicate_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="duplicate_files")
    metadata = models.JSONField(default=dict, blank=True)
    first_seen_in = models.ForeignKey(SyncRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="new_files")
    last_seen_in = models.ForeignKey(SyncRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="seen_files")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["period", "relative_path"], name="unique_file_path_period")]
        indexes = [models.Index(fields=["period", "state"]), models.Index(fields=["period", "extension"])]

    def __str__(self):
        return self.relative_path


class SourceFileVersion(models.Model):
    source_file = models.ForeignKey(SourceFile, on_delete=models.CASCADE, related_name="versions")
    sync_run = models.ForeignKey(SyncRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="file_versions")
    observed_at = models.DateTimeField(auto_now_add=True)
    sha256 = models.CharField(max_length=64, db_index=True)
    size = models.BigIntegerField()
    modified_ns = models.BigIntegerField()
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source_file", "sha256"], name="unique_file_content_version")]
        ordering = ["-observed_at"]


class Batch(TimestampedModel):
    class Series(models.TextChoices):
        SP01 = "SP01", "SP01"
        SP02 = "SP02", "SP02"
        SB99 = "SB99", "SB99"
        MIXED = "MIXED", "Mixto"
        UNKNOWN = "UNKNOWN", "Por identificar"

    class State(models.TextChoices):
        DETECTED = "DETECTED", "Detectado"
        TO_VALIDATE = "TO_VALIDATE", "Por validar"
        OBSERVED = "OBSERVED", "Observado"
        AVAILABLE = "AVAILABLE", "Disponible"
        GROUPED = "GROUPED", "Agrupado"
        GENERATED = "GENERATED", "Carga generada"
        PENDING_SAP = "PENDING_SAP", "Pendiente de confirmación"
        CONFIRMED = "CONFIRMED", "Confirmado"
        CONSOLIDATED = "CONSOLIDATED", "Consolidado"
        PARTIAL = "PARTIAL", "Confirmación parcial"
        CANCELLED = "CANCELLED", "Anulado"

    class ValidationState(models.TextChoices):
        PENDING = "PENDING", "Pendiente"
        PASS = "PASS", "Conforme"
        WARNING = "WARNING", "Con advertencias"
        ERROR = "ERROR", "Error bloqueante"

    code = models.CharField(max_length=40, unique=True)
    period = models.ForeignKey(Period, on_delete=models.PROTECT, related_name="batches")
    analyst = models.ForeignKey(Analyst, null=True, blank=True, on_delete=models.SET_NULL, related_name="batches")
    series = models.CharField(max_length=10, choices=Series.choices, default=Series.UNKNOWN)
    title = models.CharField(max_length=500)
    source_folder = models.CharField(max_length=1500)
    grouping_key = models.CharField(max_length=64, db_index=True)
    grouping_confidence = models.DecimalField(max_digits=4, decimal_places=3, default=0)
    version = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=20, choices=State.choices, default=State.DETECTED)
    validation_state = models.CharField(max_length=12, choices=ValidationState.choices, default=ValidationState.PENDING)
    document_count = models.PositiveIntegerField(default=0)
    record_count = models.PositiveIntegerField(default=0)
    amount_total = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    is_cycle = models.BooleanField(default=False)
    last_validated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-period__year", "-period__month", "code"]
        indexes = [models.Index(fields=["period", "validation_state"]), models.Index(fields=["period", "series", "state"])]

    def __str__(self):
        return f"{self.code} - {self.title}"


class BatchFile(TimestampedModel):
    class Kind(models.TextChoices):
        SALES_REGISTER = "SALES_REGISTER", "Registro de Ventas"
        SAP_JOURNAL = "SAP_JOURNAL", "Trama de asiento"
        INCOME_REPORT = "INCOME_REPORT", "Reporte de ingresos"
        SPOOL = "SPOOL", "Spool"
        WORKBOOK = "WORKBOOK", "Planilla"
        ARCHIVE = "ARCHIVE", "Comprimido"
        OTHER = "OTHER", "Otro"

    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name="batch_files")
    source_file = models.ForeignKey(SourceFile, on_delete=models.PROTECT, related_name="batch_links")
    kind = models.CharField(max_length=24, choices=Kind.choices, default=Kind.OTHER)
    confidence = models.DecimalField(max_digits=4, decimal_places=3, default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["batch", "source_file"], name="unique_batch_file")]


class ValidationRule(TimestampedModel):
    class Category(models.TextChoices):
        STRUCTURE = "STRUCTURE", "Estructura"
        BUSINESS = "BUSINESS", "Negocio"
        ACCOUNTING = "ACCOUNTING", "Contable"
        EXTERNAL = "EXTERNAL", "Fuente externa"
        SAP = "SAP", "SAP"

    code = models.CharField(max_length=80)
    version = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=240)
    category = models.CharField(max_length=16, choices=Category.choices)
    description = models.TextField()
    source_reference = models.CharField(max_length=500)
    blocking = models.BooleanField(default=True)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["code", "version"], name="unique_rule_version")]
        ordering = ["category", "code", "-version"]

    def __str__(self):
        return f"{self.code} v{self.version}"


class ValidationResult(TimestampedModel):
    class Status(models.TextChoices):
        PASS = "PASS", "Conforme"
        WARNING = "WARNING", "Advertencia"
        ERROR = "ERROR", "Error bloqueante"
        PENDING = "PENDING", "Pendiente de verificación"
        NA = "NA", "No aplica"

    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name="validation_results")
    rule = models.ForeignKey(ValidationRule, on_delete=models.PROTECT, related_name="results")
    status = models.CharField(max_length=10, choices=Status.choices)
    expected = models.TextField(blank=True)
    actual = models.TextField(blank=True)
    difference = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    evidence = models.TextField(blank=True)
    source_file = models.ForeignKey(SourceFile, null=True, blank=True, on_delete=models.PROTECT)
    row_number = models.PositiveIntegerField(null=True, blank=True)
    executed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["rule__category", "rule__code"]


class Observation(TimestampedModel):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Abierta"
        IN_REVIEW = "IN_REVIEW", "En revisión"
        RESOLVED = "RESOLVED", "Atendida"
        DISMISSED = "DISMISSED", "Descartada con sustento"

    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name="observations")
    result = models.ForeignKey(ValidationResult, null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=240)
    detail = models.TextField()
    severity = models.CharField(max_length=10, choices=ValidationResult.Status.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    resolution = models.TextField(blank=True)

    class Meta:
        ordering = ["status", "-created_at"]


class SAPLoad(TimestampedModel):
    class State(models.TextChoices):
        DRAFT = "DRAFT", "Borrador"
        PREPARED = "PREPARED", "Preparada"
        DOWNLOADED = "DOWNLOADED", "Descargada"
        PENDING = "PENDING", "Pendiente de SAP"
        CONFIRMED = "CONFIRMED", "Confirmada"
        PARTIAL = "PARTIAL", "Parcial"
        ERROR = "ERROR", "Con error"
        CANCELLED = "CANCELLED", "Anulada"

    code = models.CharField(max_length=60, unique=True)
    period = models.ForeignKey(Period, on_delete=models.PROTECT, related_name="sap_loads")
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT)
    demo_only = models.BooleanField(default=True)
    document_count = models.PositiveIntegerField(default=0)
    record_count = models.PositiveIntegerField(default=0)
    amount_total = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    output_name = models.CharField(max_length=300, blank=True)
    output_sha256 = models.CharField(max_length=64, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-created_at"]


class SAPLoadItem(TimestampedModel):
    load = models.ForeignKey(SAPLoad, on_delete=models.CASCADE, related_name="items")
    batch = models.OneToOneField(Batch, on_delete=models.PROTECT, related_name="sap_load_item")


class SAPConfirmation(TimestampedModel):
    class Result(models.TextChoices):
        VERIFIED = "VERIFIED", "Verificada"
        PARTIAL = "PARTIAL", "Parcial"
        ERROR = "ERROR", "Con error"
        CANCELLED = "CANCELLED", "Anulada"

    load = models.ForeignKey(SAPLoad, on_delete=models.PROTECT, related_name="confirmations")
    sap_document = models.CharField(max_length=30)
    posting_date = models.DateField()
    result = models.CharField(max_length=12, choices=Result.choices)
    evidence_reference = models.CharField(max_length=1000)
    notes = models.TextField(blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["sap_document", "posting_date"], name="unique_sap_document_date")]


class AuditEvent(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    entity_type = models.CharField(max_length=80)
    entity_id = models.CharField(max_length=80)
    detail = models.JSONField(default=dict, blank=True)
    request_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-created_at"]

