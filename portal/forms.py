from django import forms

from portal.models import Period, SAPConfirmation


class PeriodForm(forms.ModelForm):
    class Meta:
        model = Period
        fields = ["year", "month", "source_root", "mode"]
        widgets = {
            "year": forms.NumberInput(attrs={"min": 2020, "max": 2100}),
            "month": forms.NumberInput(attrs={"min": 1, "max": 12}),
            "source_root": forms.TextInput(attrs={"placeholder": r"Z:\... o \\servidor\recurso\..."}),
        }


class SAPConfirmationForm(forms.ModelForm):
    class Meta:
        model = SAPConfirmation
        fields = ["sap_document", "posting_date", "result", "evidence_reference", "notes"]
        widgets = {"posting_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}

