from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


ROLE_PERMISSIONS = {
    "Consulta Ajustes": ["view_period", "view_syncrun", "view_sourcefile", "view_batch", "view_validationresult", "view_observation", "view_sapload", "view_sapconfirmation", "view_auditevent"],
    "Consolidador Ajustes": ["view_period", "view_syncrun", "add_syncrun", "view_sourcefile", "view_batch", "change_batch", "view_validationresult", "add_validationresult", "view_observation", "change_observation", "view_sapload", "add_sapload", "view_auditevent"],
    "Confirmador SAP": ["view_period", "view_batch", "view_validationresult", "view_sapload", "change_sapload", "view_sapconfirmation", "add_sapconfirmation", "view_auditevent"],
}


class Command(BaseCommand):
    help = "Crea grupos base de segregación de funciones."

    def handle(self, *args, **options):
        for name, codenames in ROLE_PERMISSIONS.items():
            group, _ = Group.objects.get_or_create(name=name)
            permissions = Permission.objects.filter(content_type__app_label="portal", codename__in=codenames)
            group.permissions.set(permissions)
            self.stdout.write(f"{name}: {permissions.count()} permisos")
