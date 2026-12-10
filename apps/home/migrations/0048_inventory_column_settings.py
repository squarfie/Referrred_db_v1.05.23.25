from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("home", "0047_upload_referral_criteria")]
    operations = [
        migrations.AddField("org_columns", "inventory_key", models.CharField(blank=True, max_length=20, null=True, unique=True)),
        migrations.AddField("org_columns", "inventory_order", models.PositiveIntegerField(default=0)),
        migrations.AddField("org_columns", "inventory_group_field", models.CharField(blank=True, default="", max_length=30)),
        migrations.AddField("org_columns", "inventory_group_value", models.CharField(blank=True, default="", max_length=100)),
        migrations.AlterField(
            "org_columns", "Org_Col_ID",
            models.ForeignKey(blank=True, db_column="Org_Col_ID", null=True, on_delete=models.PROTECT,
                              related_name="org_columns", to="home.organism_list", to_field="Whonet_Org_Code"),
        ),
    ]
