from django.db import migrations


DEFAULT_GROUPS = (
    ("Fastidious Organisms", (("HA", "Haemophilus"), ("NGO", "Neisseria gonorrhoeae"), ("SPN", "Streptococcus pneumoniae"), ("FAST_OTHER", "Other fastidious"))),
    ("Enterobacterales", (("ECO", "Escherichia coli"), ("KLE", "Klebsiella"), ("ENTERO_OTHER", "Other Enterobacterales"))),
    ("Enterics / Gram-negative", (("SAL", "Salmonella"), ("SHI", "Shigella"), ("VIB", "Vibrio"), ("GNR_OTHER", "Other Gram-negative"))),
    ("NFO", (("PAE", "Pseudomonas aeruginosa"), ("ACI", "Acinetobacter"), ("NFO_OTHER", "Other non-fermenting"))),
    ("Gram-positive Organisms", (("SAU", "Staphylococcus aureus"), ("ENT", "Enterococcus"), ("STR", "Streptococcus"), ("GP_OTHER", "Other Gram-positive"))),
)


def seed_columns(apps, schema_editor):
    columns = apps.get_model("home", "Org_Columns").objects.using(schema_editor.connection.alias)
    order = 0
    for header, group in DEFAULT_GROUPS:
        for code, name in group:
            order += 10
            columns.get_or_create(
                inventory_key=code,
                defaults={
                    "inventory_order": order,
                    "Org_Col_Code": "Other" if code.endswith("_OTHER") else code,
                    "Org_Col_Name": name,
                    "Org_Col_Group": header,
                    "Org_Col_include": True,
                },
            )


class Migration(migrations.Migration):
    dependencies = [("home", "0048_inventory_column_settings")]
    operations = [migrations.RunPython(seed_columns, migrations.RunPython.noop)]
