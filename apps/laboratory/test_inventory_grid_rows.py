from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from apps.home.models import Organism_List, Org_Columns

from apps.receiving import tests as fixtures
from apps.laboratory.models import LaboratoryOrganismCount
from apps.laboratory.reports import REGISTER_CODES, build_register_rows


class InventoryGridRowTests(TestCase):
    setUp = fixtures.LaboratoryReceivingWorkspaceTests.setUp
    create_pending_accession = fixtures.LaboratoryReceivingWorkspaceTests.create_pending_accession

    def test_manual_other_category_can_be_added_without_catalog_mapping(self):
        self.client.force_login(User.objects.create_superuser("manual-other-admin"))
        url = reverse("inventory_column_settings")
        response = self.client.post(url, {
            "column_type": "manual",
            "inventory_key": "CUSTOM_OTHER",
            "Org_Col_Code": "Other",
            "Org_Col_Name": "Other fastidious",
            "Org_Col_Group": "Fastidious Organisms",
            "inventory_order": 195,
            "Org_Col_include": "on",
        })
        self.assertRedirects(response, url)
        column = Org_Columns.objects.get(inventory_key="CUSTOM_OTHER")
        self.assertIsNone(column.Org_Col_ID_id)
        self.assertFalse(column.inventory_group_field)
        self.assertFalse(column.inventory_group_value)
        self.client.force_login(self.lab_user)
        accession = self.create_pending_accession()
        response = self.client.post(
            reverse("laboratory_organism_matrix_save", args=[accession.pk]),
            {"organism_CUSTOM_OTHER": "1"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            accession.organism_counts.get(organism_code="CUSTOM_OTHER").count, 1,
        )
        _, _, totals = build_register_rows([self.lab_record])
        self.assertEqual(totals["CUSTOM_OTHER"], 1)

    def test_manual_other_category_does_not_accept_catalog_mapping(self):
        organism = Organism_List.objects.create(
            Whonet_Org_Code="othx", Organism="Manual example",
        )
        self.client.force_login(User.objects.create_superuser("manual-error-admin"))
        url = reverse("inventory_column_settings")
        response = self.client.post(url, {
            "column_type": "manual", "inventory_key": "OTHER_EX",
            "Org_Col_Code": "Other", "Org_Col_Name": "Other category",
            "Org_Col_Group": "Gram-positive Organisms",
            "inventory_order": 200, "Org_Col_ID": organism.Whonet_Org_Code,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "must not have an organism or catalog group mapping")
        self.assertFalse(Org_Columns.objects.filter(inventory_key="OTHER_EX").exists())

    def test_catalog_search_describes_type_specific_results(self):
        self.client.force_login(User.objects.create_superuser("catalog-filter-admin"))
        response = self.client.get(reverse("inventory_column_settings"))
        self.assertContains(response, 'id="inventory-catalog-search-label"')
        self.assertContains(response, "Only results from your selected column type will appear.")
        self.assertContains(response, "column-type-filter-1")

    def test_catalog_search_script_filters_type_and_preserves_group_preview(self):
        from pathlib import Path
        from django.contrib.staticfiles import finders

        script = Path(finders.find("assets/js/inventory-column-settings.js")).read_text(encoding="utf-8")
        self.assertIn('if (kind === "group") {', script)
        self.assertIn('type: "organism"', script)
        self.assertIn('type: "group"', script)
        self.assertIn('if (kind === "manual") {', script)
        self.assertIn("membersFor(field, value)", script)
        self.assertIn("syncSearch();", script)
        self.assertIn('choice.dataset.type !== currentType()', script)

    def test_inventory_column_type_radios_do_not_use_text_input_styling(self):
        from django import forms
        from apps.laboratory.inventory_settings import InventoryColumnForm

        form = InventoryColumnForm()
        self.assertIsInstance(form.fields["column_type"].widget, forms.RadioSelect)
        html = str(form["column_type"])
        self.assertIn('type="radio"', html)
        self.assertNotIn('class="form-control"', html)

        self.client.force_login(User.objects.create_superuser("column-radio-layout-admin"))
        response = self.client.get(reverse("inventory_column_settings"))
        self.assertContains(response, 'class="inventory-column-type-options"')
        self.assertContains(response, 'id="inventory-column-type"')

    def test_inventory_column_form_explains_the_three_column_types(self):
        self.client.force_login(User.objects.create_superuser("manual-ui-admin"))
        page = self.client.get(reverse("inventory_column_settings"))
        self.assertContains(page, 'id="inventory-column-type"')
        self.assertContains(page, "Manual / Other category")
        self.assertContains(page, "Individual organism")
        self.assertContains(page, "Catalog group")
        self.assertContains(page, 'id="inventory-manual-instructions"')

    def test_admin_can_delete_unused_inventory_column(self):
        self.client.force_login(User.objects.create_superuser("delete-unused-admin"))
        column = Org_Columns.objects.get(inventory_key="HA")
        url = reverse("inventory_column_delete", args=[column.pk])
        self.assertContains(self.client.get(reverse("inventory_column_settings")), url)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url, {"confirm_key": "HA"}), reverse("inventory_column_settings"))
        self.assertFalse(Org_Columns.objects.filter(pk=column.pk).exists())

    def test_deletion_requires_admin_and_correct_confirmation(self):
        column = Org_Columns.objects.get(inventory_key="HA")
        url = reverse("inventory_column_delete", args=[column.pk])
        self.client.force_login(self.lab_user)
        self.assertRedirects(self.client.post(url, {"confirm_key": "HA"}), reverse("home"))
        self.assertTrue(Org_Columns.objects.filter(pk=column.pk).exists())
        self.client.force_login(User.objects.create_superuser("delete-confirm-admin"))
        self.assertRedirects(self.client.post(url, {"confirm_key": "WRONG"}), reverse("inventory_column_settings"))
        self.assertTrue(Org_Columns.objects.filter(pk=column.pk).exists())

    def test_deletion_refuses_column_referenced_by_fixed_counts(self):
        accession = self.create_pending_accession()
        LaboratoryOrganismCount.objects.create(accession_range=accession, organism_code="HA", count=1)
        self.client.force_login(User.objects.create_superuser("delete-fixed-admin"))
        column = Org_Columns.objects.get(inventory_key="HA")
        self.assertRedirects(
            self.client.post(reverse("inventory_column_delete", args=[column.pk]), {"confirm_key": "HA"}),
            reverse("inventory_column_settings"),
        )
        self.assertTrue(Org_Columns.objects.filter(pk=column.pk).exists())

    def test_deletion_refuses_column_referenced_by_additional_json_or_category(self):
        accession = self.create_pending_accession()
        self.client.force_login(self.lab_user)
        self.client.post(reverse("laboratory_inventory_row_add", args=[accession.pk]), {"organism_HA": "1"})
        self.client.force_login(User.objects.create_superuser("delete-json-admin"))
        column = Org_Columns.objects.get(inventory_key="HA")
        url = reverse("inventory_column_delete", args=[column.pk])
        self.assertRedirects(self.client.post(url, {"confirm_key": "HA"}), reverse("inventory_column_settings"))
        self.assertTrue(Org_Columns.objects.filter(pk=column.pk).exists())
        accession.additional_organism_counts.all().delete()
        accession.additional_organism_counts.create(
            whonet_code="LEGACY", organism_name="Legacy", register_category="HA", count=1,
        )
        self.assertRedirects(self.client.post(url, {"confirm_key": "HA"}), reverse("inventory_column_settings"))
        self.assertTrue(Org_Columns.objects.filter(pk=column.pk).exists())

    def test_existing_legacy_column_can_be_remapped_to_catalog_organism(self):
        organism = Organism_List.objects.create(
            Whonet_Org_Code="hin", Organism="Haemophilus influenzae",
            Genus_Code="HA-", Organism_Type="-",
        )
        column = Org_Columns.objects.get(inventory_key="HA")
        self.client.force_login(User.objects.create_superuser("edit-legacy-admin"))
        url = reverse("inventory_column_edit", args=[column.pk])
        page = self.client.get(url)
        self.assertContains(page, 'id="inventory-catalog-search"')
        self.assertContains(page, 'id="inventory-codes-Genus_Code"')
        self.assertContains(page, 'name="Org_Col_ID"')
        self.assertContains(page, 'name="inventory_key"')
        self.assertContains(page, 'disabled')
        response = self.client.post(url, {
            "inventory_key": "CHANGED",
            "Org_Col_ID": organism.Whonet_Org_Code,
            "Org_Col_Code": "HIN",
            "Org_Col_Name": "Haemophilus influenzae",
            "Org_Col_Group": "Fastidious Organisms",
            "inventory_order": 10,
            "Org_Col_include": "on",
        })
        self.assertRedirects(response, reverse("inventory_column_settings"))
        column.refresh_from_db()
        self.assertEqual(column.inventory_key, "HA")
        self.assertEqual(column.Org_Col_ID_id, organism.Whonet_Org_Code)
        self.assertEqual(column.Org_Col_Code, "HIN")
        self.assertEqual(column.Org_Col_Name, "Haemophilus influenzae")

    def test_existing_legacy_column_can_be_remapped_to_catalog_group(self):
        Organism_List.objects.create(
            Whonet_Org_Code="hin", Organism="Haemophilus influenzae",
            Genus_Code="HA-", Organism_Type="-",
        )
        column = Org_Columns.objects.get(inventory_key="HA")
        self.client.force_login(User.objects.create_superuser("edit-group-admin"))
        url = reverse("inventory_column_edit", args=[column.pk])
        response = self.client.post(url, {
            "inventory_key": "CHANGED",
            "Org_Col_Code": "HA",
            "Org_Col_Name": "Haemophilus group",
            "Org_Col_Group": "Fastidious Organisms",
            "inventory_order": 10,
            "Org_Col_include": "on",
            "inventory_group_field": "Genus_Code",
            "inventory_group_value": "ha-",
        })
        self.assertRedirects(response, reverse("inventory_column_settings"))
        column.refresh_from_db()
        self.assertEqual(column.inventory_key, "HA")
        self.assertEqual(column.inventory_group_field, "Genus_Code")
        self.assertEqual(column.inventory_group_value, "HA-")

    def test_existing_column_rejects_unmatched_catalog_group_code(self):
        column = Org_Columns.objects.get(inventory_key="HA")
        self.client.force_login(User.objects.create_superuser("edit-invalid-group-admin"))
        response = self.client.post(reverse("inventory_column_edit", args=[column.pk]), {
            "Org_Col_Code": "HA", "Org_Col_Name": "Haemophilus",
            "Org_Col_Group": "Fastidious Organisms", "inventory_order": 10,
            "Org_Col_include": "on", "inventory_group_field": "Genus_Code",
            "inventory_group_value": "NO_SUCH_GENUS",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No catalog organisms match this group code.")
        column.refresh_from_db()
        self.assertEqual(column.inventory_group_value, "")

    def test_catalog_search_is_separate_from_advanced_group_fields(self):
        Organism_List.objects.create(Whonet_Org_Code="xcat", Organism="Catalog test", Genus_Code="CAT", Genus_Group="CT")
        admin = User.objects.create_superuser("catalog-search-admin")
        self.client.force_login(admin)
        response = self.client.get(reverse("inventory_column_settings"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('id="inventory-catalog-search"', html)
        self.assertIn('id="inventory-catalog-results"', html)
        self.assertIn('id="inventory-catalog-members"', html)
        self.assertIn('data-catalog-genus-code=', html)
        self.assertIn('data-catalog-genus-group=', html)
        self.assertIn('id="inventory-codes-Genus_Code"', html)
        self.assertNotIn('id="inventory-group-code-picker"', html)
        self.assertLess(html.index('id="inventory-catalog-search"'),
                        html.index('3. Column details: code, labels and display order'))

    def test_selecting_an_organism_code_uses_its_catalog_heading(self):
        organism = Organism_List.objects.create(
            Whonet_Org_Code="hin", Organism="Haemophilus influenzae",
            Genus_Code="HA-", Organism_Type="-",
        )
        self.client.force_login(User.objects.create_superuser("inventory-catalog-admin"))
        settings_url = reverse("inventory_column_settings")
        self.assertContains(self.client.get(reverse("settings_page")), settings_url)
        settings = self.client.get(settings_url)
        self.assertContains(settings, "Worksheet preview")
        self.assertContains(settings, 'data-catalog-group-code="HA-"')
        self.assertContains(settings, 'id="inventory-codes-Genus_Code"')
        self.assertContains(settings, 'aria-label="Saved Bench A column layout"')
        self.assertRedirects(self.client.post(settings_url, {
            "Org_Col_ID": organism.Whonet_Org_Code,
            "Org_Col_Group": "Ignored manual header",
            "inventory_order": 500,
            "Org_Col_include": "on",
        }), settings_url)
        column = Org_Columns.objects.get(inventory_key="HIN")
        self.assertEqual(column.Org_Col_Name, organism.Organism)
        self.assertEqual(column.Org_Col_Group, "Fastidious Organisms")

        self.client.force_login(self.lab_user)
        self.create_pending_accession()
        page = self.client.get(reverse("laboratory_receiving_workspace", args=[self.receipt.receiving_id]))
        self.assertContains(page, '<th colspan="5" scope="colgroup">Fastidious Organisms</th>', html=True)
        self.assertContains(page, '<th title="Haemophilus influenzae" scope="col">HIN</th>', html=True)

    def test_added_row_accepts_counts_across_all_original_columns(self):
        accession = self.create_pending_accession()
        LaboratoryOrganismCount.objects.create(accession_range=accession, organism_code='ECO', count=1)
        self.client.post(reverse('laboratory_inventory_row_add', args=[accession.pk]),
            {'organism_HA': '1', 'organism_NGO': '1', 'organism_ECO': '1'})
        row = accession.additional_organism_counts.get()
        self.assertEqual(row.count, 3)
        self.assertEqual(row.inventory_counts['HA'], 1)
        self.assertEqual(row.inventory_counts['NGO'], 1)
        self.assertEqual(row.inventory_counts['ECO'], 1)
        _, _, totals = build_register_rows([self.lab_record])
        self.assertEqual(totals['ECO'], 2)
        self.assertEqual(totals['HA'], 1)
        self.client.post(reverse('laboratory_organism_matrix_save', args=[accession.pk]), {'organism_ECO': '3'})
        self.assertEqual(accession.organism_counts.get().count, 1)

    def test_full_row_updates_preserve_other_rows_and_reject_invalid_totals(self):
        accession = self.create_pending_accession()
        url = reverse('laboratory_inventory_row_add', args=[accession.pk])
        self.client.post(url, {'organism_HA': '1'})
        self.client.post(url, {'organism_NGO': '1'})
        first, second = list(accession.additional_organism_counts.order_by('pk'))
        update = reverse('laboratory_inventory_row_save', args=[first.pk])
        self.client.post(update, {'organism_ECO': '4', 'organism_HA': ''})
        first.refresh_from_db()
        self.assertEqual(first.count, 4)
        self.client.post(update, {'organism_ECO': '5'})
        self.client.post(update, {'organism_ECO': '-1'})
        self.client.post(update, {'organism_ECO': 'invalid'})
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.count, 4)
        self.assertEqual(second.count, 1)

    def test_multiple_blank_rows_can_be_saved_and_filled_independently(self):
        accession = self.create_pending_accession()
        url = reverse('laboratory_inventory_row_add', args=[accession.pk])
        self.client.post(url, {})
        self.client.post(url, {})
        self.assertEqual(accession.additional_organism_counts.count(), 2)
        self.assertEqual(sum(accession.additional_organism_counts.values_list('count', flat=True)), 0)

    def test_saved_and_new_grid_rows_have_every_organism_column(self):
        accession = self.create_pending_accession()
        self.client.post(reverse('laboratory_inventory_row_add', args=[accession.pk]), {'organism_HA': '1'})
        page = self.client.get(reverse('laboratory_receiving_workspace', args=[self.receipt.receiving_id]))
        for code in REGISTER_CODES:
            self.assertContains(page, f'name="organism_{code}"', count=3)
        self.assertContains(page, 'data-add-inventory-row')
        self.assertNotContains(page, 'name="register_category"')
        self.assertNotContains(page, 'name="whonet_code"')

    def test_catalog_group_column_appears_in_worksheet_and_register(self):
        Organism_List.objects.create(Whonet_Org_Code="custom-test", Organism="Catalog test organism", Genus_Code="TEST")
        accession = self.create_pending_accession()
        settings_url = reverse("inventory_column_settings")
        payload = {
            "inventory_key": "TEST_GENUS", "Org_Col_Code": "TGEN", "Org_Col_Name": "Test genus",
            "Org_Col_Group": "Configured group", "inventory_order": 5, "Org_Col_include": "on",
            "inventory_group_field": "Genus_Code", "inventory_group_value": "test",
        }
        self.client.post(settings_url, payload)
        self.assertFalse(Org_Columns.objects.filter(inventory_key="TEST_GENUS").exists())
        admin = User.objects.create_superuser("inventory-settings-admin")
        self.client.force_login(admin)
        self.assertRedirects(self.client.post(settings_url, payload), settings_url)
        self.client.force_login(self.lab_user)
        self.client.post(reverse("laboratory_organism_matrix_save", args=[accession.pk]), {"organism_TEST_GENUS": "2"})
        page = self.client.get(reverse("laboratory_receiving_workspace", args=[self.receipt.receiving_id]))
        self.assertContains(page, "Configured group")
        self.assertContains(page, 'name="organism_TEST_GENUS"')
        _, _, totals = build_register_rows([self.lab_record])
        self.assertEqual(totals["TEST_GENUS"], 2)
        report_params = {"month": 11, "year": 2026}
        self.assertContains(self.client.get(reverse("laboratory_receiving_register"), report_params), "TGEN")
        pdf = self.client.get(reverse("laboratory_receiving_register_pdf"), report_params)
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF"))

        Org_Columns.objects.filter(inventory_key="TEST_GENUS").update(Org_Col_include=False)
        self.client.post(reverse("laboratory_organism_matrix_save", args=[accession.pk]), {"organism_TEST_GENUS": "", "organism_ECO": "1"})
        self.assertEqual(accession.organism_counts.get(organism_code="TEST_GENUS").count, 2)
        _, _, totals = build_register_rows([self.lab_record])
        self.assertEqual(totals["TEST_GENUS"], 2)
