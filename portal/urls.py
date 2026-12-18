from django.urls import path

from portal import views


urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("periodos/nuevo/", views.period_create, name="period_create"),
    path("periodos/<int:pk>/sincronizar/", views.sync_period, name="sync_period"),
    path("periodos/<int:pk>/consolidado.csv", views.consolidated_export, name="consolidated_export"),
    path("lotes/", views.batch_list, name="batch_list"),
    path("lotes/<int:pk>/", views.batch_detail, name="batch_detail"),
    path("lotes/<int:pk>/validar/", views.batch_validate, name="batch_validate"),
    path("observaciones/", views.observation_list, name="observation_list"),
    path("observaciones/<int:pk>/resolver/", views.observation_resolve, name="observation_resolve"),
    path("cargas/", views.load_list, name="load_list"),
    path("cargas/preparar/", views.load_create, name="load_create"),
    path("cargas/<int:pk>/", views.load_detail, name="load_detail"),
    path("cargas/<int:pk>/confirmar/", views.load_confirm, name="load_confirm"),
    path("auditoria/", views.audit_list, name="audit_list"),
]
