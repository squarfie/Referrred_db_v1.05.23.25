import re

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, redirect, render

from apps.home.models import Organism_List, Org_Columns
from apps.home.permissions import ROLE_ADMIN, role_required
from apps.receiving.models import LaboratoryOrganismCount, LaboratoryAdditionalOrganismCount
from .inventory_columns import (
    CATALOG_GROUP_FIELDS, catalog_inventory_group, column_groups, column_headers,
    configured_columns, inventory_column_layout, inventory_header,
)


class CatalogOrganismSelect(forms.Select):
    def create_option(self, *args, **kwargs):
        option = super().create_option(*args, **kwargs)
        organism = getattr(option["value"], "instance", None)
        if organism is not None:
            code = organism.Whonet_Org_Code.upper()
            group_code = organism.Genus_Group or organism.Family_Code or organism.Genus_Code or ""
            group = catalog_inventory_group(organism)
            option["label"] = f"{code} — {organism.Organism} · {group}" + (
                f" ({group_code})" if group_code else ""
            )
            option["attrs"].update({
                "data-organism-code": code, "data-organism-name": organism.Organism,
                "data-inventory-group": group, "data-catalog-group-code": group_code,
                **{"data-catalog-" + field.lower().replace("_", "-"): (getattr(organism, field) or "") for field, _label in CATALOG_GROUP_FIELDS},
                "data-catalog-search": " ".join(
                    getattr(organism, field) or "" for field, _label in CATALOG_GROUP_FIELDS
                ),
            })
        return option


class InventoryColumnForm(forms.ModelForm):
    column_type = forms.ChoiceField(
        label="What kind of column are you creating?",
        choices=(
            ("organism", "Individual organism"),
            ("group", "Catalog group"),
            ("manual", "Manual / Other category"),
        ),
        required=False,  # Older forms remain compatible; infer when omitted.
        widget=forms.RadioSelect,
    )
    Org_Col_Code = forms.CharField(label="Short heading", max_length=20, required=False)
    inventory_group_field = forms.ChoiceField(
        label="Catalog group field", choices=(("", "Select a group field"), *CATALOG_GROUP_FIELDS),
        required=False,
    )

    class Meta:
        model = Org_Columns
        fields = (
            "inventory_key", "Org_Col_Code", "Org_Col_Name", "Org_Col_Group",
            "inventory_order", "Org_Col_include", "Org_Col_ID",
            "inventory_group_field", "inventory_group_value",
        )
        labels = {
            "inventory_key": "Permanent column code",
            "Org_Col_Code": "Short heading",
            "Org_Col_Name": "Full label",
            "Org_Col_Group": "Header for grouped or legacy columns",
            "inventory_order": "Display order",
            "Org_Col_include": "Available for data entry",
            "Org_Col_ID": "Single organism",
            "inventory_group_value": "Catalog group code",
        }
        widgets = {
            "Org_Col_Name": forms.TextInput(),
            "Org_Col_ID": CatalogOrganismSelect(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "column_type":
                # RadioSelect forwards widget classes to each input; form-control
                # would make every radio a full-width text field and overlap labels.
                field.widget.attrs.pop("class", None)
            else:
                field.widget.attrs["class"] = "form-check-input" if name == "Org_Col_include" else "form-control"
        self.fields["Org_Col_ID"].queryset = Organism_List.objects.order_by("Organism", "Whonet_Org_Code")
        self.fields["Org_Col_ID"].label = "Choose an organism"
        if self.instance.pk:
            self.fields["inventory_key"].disabled = True
        initial_type = (
            "organism" if self.instance.Org_Col_ID_id
            else "group" if self.instance.inventory_group_field
            else "manual" if self.instance.pk
            else "organism"
        )
        self.fields["column_type"].initial = initial_type

    def clean_inventory_key(self):
        key = (self.cleaned_data.get("inventory_key") or "").strip().upper()
        if key and not re.fullmatch(r"[A-Z0-9_-]+", key):
            raise forms.ValidationError("Use letters, digits, hyphens and underscores.")
        return key

    def clean(self):
        data = super().clean()
        organism = data.get("Org_Col_ID")
        field = data.get("inventory_group_field") or ""
        value = (data.get("inventory_group_value") or "").strip().upper()
        data["inventory_group_value"] = value

        # Support older forms and callers which do not yet submit column_type.
        kind = data.get("column_type") or (
            "organism" if organism else "group" if (field or value) else "manual"
        )
        data["column_type"] = kind

        if kind == "organism":
            if not organism:
                self.add_error("Org_Col_ID", "Select an organism or search for one above.")
            if field or value:
                raise forms.ValidationError("An individual organism cannot also be a catalog group.")
            if organism:
                code = organism.Whonet_Org_Code.upper()
                data["inventory_key"] = data.get("inventory_key") or code
                data["Org_Col_Code"] = data.get("Org_Col_Code") or code
                data["Org_Col_Name"] = data.get("Org_Col_Name") or organism.Organism
                data["Org_Col_Group"] = catalog_inventory_group(organism)

        elif kind == "group":
            if organism:
                self.add_error("Org_Col_ID", "Leave the individual organism blank for a catalog group.")
            if not field:
                self.add_error("inventory_group_field", "Choose the catalog field.")
            if not value:
                self.add_error("inventory_group_value", "Enter or search for a catalog group code.")
            if field and value and not Organism_List.objects.filter(**{f"{field}__iexact": value}).exists():
                self.add_error("inventory_group_value", "No catalog organisms match this group code.")

        elif kind == "manual":
            if organism or field or value:
                raise forms.ValidationError(
                    "A Manual / Other column must not have an organism or catalog group mapping."
                )

        if kind in ("group", "manual"):
            for name in ("inventory_key", "Org_Col_Code", "Org_Col_Name", "Org_Col_Group"):
                if not data.get(name) and name not in self.errors:
                    self.add_error(name, "This field is required for a group or manual column.")
        return data


@login_required
@role_required(ROLE_ADMIN)
def inventory_column_settings(request, column_id=None):
    columns = configured_columns().select_related("Org_Col_ID")
    column = get_object_or_404(columns, pk=column_id) if column_id is not None else None
    form = InventoryColumnForm(
        request.POST if request.method == "POST" else None, instance=column,
        initial={
            "Org_Col_include": True,
            "inventory_order": (columns.order_by("-inventory_order").values_list("inventory_order", flat=True).first() or 0) + 10,
        } if column is None else None,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Organism inventory column saved.")
        return redirect("inventory_column_settings")
    group_codes = [
        (field, label, list(Organism_List.objects.exclude(**{f"{field}__isnull": True})
                     .exclude(**{field: ""}).order_by(field).values_list(field, flat=True).distinct()))
        for field, label in CATALOG_GROUP_FIELDS
    ]
    members = Organism_List.objects.none()
    if column and column.inventory_group_field in dict(CATALOG_GROUP_FIELDS):
        members = Organism_List.objects.filter(**{
            f"{column.inventory_group_field}__iexact": column.inventory_group_value,
        }).order_by("Organism", "Whonet_Org_Code")
    preview_columns = inventory_column_layout(())
    return render(request, "settings/organism_inventory_columns.html", {
        "columns": [(item, inventory_header(item)) for item in columns],
        "form": form, "editing": column, "group_codes": group_codes,
        "group_members": members[:20], "group_member_count": members.count(),
        "preview_columns": column_headers(preview_columns),
        "preview_groups": column_groups(preview_columns),
    })


@login_required
@role_required(ROLE_ADMIN)
@require_POST
@transaction.atomic
def inventory_column_delete(request, column_id):
    """Delete only unused columns; historical inventory counts must remain readable."""
    column = get_object_or_404(
        Org_Columns.objects.select_for_update().exclude(inventory_key__isnull=True),
        pk=column_id,
    )
    key = column.inventory_key
    if request.POST.get("confirm_key") != key:
        messages.error(request, "Deletion was not confirmed for the selected column.")
        return redirect("inventory_column_settings")

    # Both storage formats retain column keys rather than ForeignKeys.
    used_in_counts = LaboratoryOrganismCount.objects.filter(organism_code=key).exists()
    used_in_additional = LaboratoryAdditionalOrganismCount.objects.filter(
        Q(register_category=key) | Q(inventory_counts__has_key=key)
    ).exists()
    if used_in_counts or used_in_additional:
        messages.error(
            request,
            f"Column {key} has saved laboratory inventory records and cannot be deleted. "
            "Edit it and uncheck 'Available for data entry' instead.",
        )
        return redirect("inventory_column_settings")

    column.delete()
    messages.success(request, f"Unused inventory column {key} deleted.")
    return redirect("inventory_column_settings")
