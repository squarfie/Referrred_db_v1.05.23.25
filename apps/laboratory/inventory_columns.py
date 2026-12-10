"""Shared column definitions for count entry and reporting."""
from itertools import groupby

from apps.home.models import Org_Columns


CATALOG_GROUP_FIELDS = (
    ("Family_Code", "Family code"),
    ("Genus_Group", "Genus group"),
    ("Genus_Code", "Genus code"),
    ("Species_Group", "Species group"),
    ("Serovar_Group", "Serovar group"),
)


def catalog_inventory_group(organism):
    """Map catalog classifications to the register's reporting headings."""
    code = (organism.Whonet_Org_Code or "").strip().lower()
    genus = (organism.Genus_Code or "").strip().upper()
    genus_group = (organism.Genus_Group or "").strip().upper()
    family = (organism.Family_Code or "").strip().upper()
    kind = (organism.Organism_Type or "").strip()
    # These existing register categories take precedence over Gram reaction
    # and family. In particular, SAL and SHI are displayed with the enterics.
    if code in {"hin", "ngo", "spn"} or genus == "HA-":
        return "Fastidious Organisms"
    if genus in {"SAL", "SHI", "VIB"} or code in {"sal", "shi", "vib"}:
        return "Enterics / Gram-negative"
    if genus_group == "NFR":
        return "NFO"
    if family == "EBC":
        return "Enterobacterales"
    if kind == "+":
        return "Gram-positive Organisms"
    if kind == "-":
        return "Enterics / Gram-negative"
    return "Unclassified organisms"


def inventory_header(column):
    if column.Org_Col_ID_id:
        return catalog_inventory_group(column.Org_Col_ID)
    return column.Org_Col_Group or "Organisms"


def configured_columns():
    return Org_Columns.objects.exclude(inventory_key__isnull=True).order_by("inventory_order", "pk")


def entry_column_codes():
    return tuple(configured_columns().filter(Org_Col_include=True).values_list("inventory_key", flat=True))


def entry_column_choices():
    return configured_columns().filter(Org_Col_include=True).values_list("inventory_key", "Org_Col_Name")


def inventory_column_layout(accessions):
    """Include retired columns where these records still carry a saved count."""
    used_codes = set()
    for accession in accessions:
        used_codes.update(item.organism_code for item in accession.organism_counts.all())
        for item in accession.additional_organism_counts.all():
            used_codes.update(code for code, count in item.inventory_values.items() if count)
    grouped = {}
    for column in configured_columns().select_related("Org_Col_ID"):
        if column.Org_Col_include or column.inventory_key in used_codes:
            grouped.setdefault(inventory_header(column), []).append(column)
    return [column for group in grouped.values() for column in group]


def column_groups(columns):
    return [
        (label or "Organisms", len(list(group)))
        for label, group in groupby(columns, key=inventory_header)
    ]


def column_headers(columns):
    return [
        (column.inventory_key, column.Org_Col_Code or column.inventory_key, column.Org_Col_Name or column.inventory_key)
        for column in columns
    ]
