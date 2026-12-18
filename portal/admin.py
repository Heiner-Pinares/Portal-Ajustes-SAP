from django.contrib import admin

from portal import models


@admin.register(models.Period)
class PeriodAdmin(admin.ModelAdmin):
    list_display = ("year", "month", "mode", "active", "source_root")
    list_filter = ("mode", "active", "year")


@admin.register(models.Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ("code", "period", "analyst", "series", "state", "validation_state", "amount_total")
    list_filter = ("series", "state", "validation_state", "period")
    search_fields = ("code", "title", "source_folder")


@admin.register(models.ValidationRule)
class ValidationRuleAdmin(admin.ModelAdmin):
    list_display = ("code", "version", "category", "blocking", "active")
    list_filter = ("category", "blocking", "active")


for model in (models.Analyst, models.SyncRun, models.SourceFile, models.SourceFileVersion, models.BatchFile, models.ValidationResult, models.Observation, models.SAPLoad, models.SAPLoadItem, models.SAPConfirmation, models.AuditEvent):
    admin.site.register(model)

