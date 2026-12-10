from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("home", "0049_seed_inventory_columns"),
        ("receiving", "0020_audited_endorsement_recall"),
    ]
    operations = [
        migrations.AlterField("laboratoryorganismcount", "organism_code", models.CharField(max_length=20)),
        migrations.AlterField(
            "laboratoryadditionalorganismcount", "register_category",
            models.CharField(blank=True, default="", max_length=20),
        ),
    ]
