(() => {
  const form = document.getElementById("inventory-column-settings-form");
  if (!form) return;

  const organism = form.elements.namedItem("Org_Col_ID");
  const key = form.elements.namedItem("inventory_key");
  const code = form.elements.namedItem("Org_Col_Code");
  const name = form.elements.namedItem("Org_Col_Name");
  const group = form.elements.namedItem("Org_Col_Group");
  const groupField = form.elements.namedItem("inventory_group_field");
  const groupValue = form.elements.namedItem("inventory_group_value");
  const codePicker = document.getElementById("inventory-group-code-picker");
  const codeOptions = document.getElementById("inventory-group-code-options");
  const codeSearch = document.getElementById("inventory-group-code-search");
  const searchStatus = document.getElementById("inventory-group-code-help");
  const useCode = document.getElementById("inventory-use-catalog-code");
  const catalogGroups = Array.from(form.querySelectorAll("datalist[data-code-field]"));
  const catalogOrganisms = Array.from(organism.options).filter(option => option.dataset.organismCode);
  const preview = document.getElementById("draft-inventory-preview");
  const autoValues = new Map();

  function fillDefault(input, value) {
    if (!input.disabled && (!input.value.trim() || input.value === autoValues.get(input))) {
      input.value = value;
      autoValues.set(input, value);
    }
  }

  function renderPreview() {
    const selected = organism.selectedOptions[0]?.dataset || {};
    const heading = selected.inventoryGroup || group.value.trim();
    const shortCode = code.value.trim() || selected.organismCode || "";
    const fullName = name.value.trim() || selected.organismName || "";
    preview.hidden = !(heading && shortCode);
    document.getElementById("draft-inventory-group").textContent = heading;
    document.getElementById("draft-inventory-code").textContent = shortCode;
    document.getElementById("draft-inventory-name").textContent = fullName;
    const catalogCode = selected.catalogGroupCode || groupValue.value.trim();
    document.getElementById("draft-inventory-catalog-code").textContent =
      catalogCode ? "Catalog group code: " + catalogCode : "";
  }

  function selectOrganism() {
    const selected = organism.selectedOptions[0]?.dataset || {};
    fillDefault(key, selected.organismCode || "");
    fillDefault(code, selected.organismCode || "");
    fillDefault(name, selected.organismName || "");
    fillDefault(group, selected.inventoryGroup || "");
    if (selected.organismCode) {
      groupField.value = "";
      groupValue.value = "";
      if (codeSearch) codeSearch.value = "";
    }
    syncGroupList();
    renderPreview();
  }

  function syncGroupList() {
    if (!codePicker || !codeOptions || !codeSearch) return;
    const terms = codeSearch.value.trim().toUpperCase().split(/\s+/).filter(Boolean);
    const matchesText = value => terms.every(term => value.toUpperCase().includes(term));
    const groups = catalogGroups
      .filter(source => terms.length || !groupField.value || source.dataset.codeField === groupField.value)
      .flatMap(source => Array.from(source.options)
        .filter(item => matchesText(item.value + " " + source.dataset.codeLabel))
        .map(item => ({ label: item.value + " — " + source.dataset.codeLabel, value: item.value, field: source.dataset.codeField })));
    const singles = terms.length ? catalogOrganisms
      .filter(item => matchesText(item.textContent + " " + (item.dataset.catalogSearch || "")))
      .map(item => ({ label: item.textContent + " — Organism", value: item.value, field: "organism" }))
      : [];
    const matches = groups.concat(singles);
    codeOptions.replaceChildren(...matches.slice(0, 75).map(item => {
      const option = new Option(item.label, item.value);
      option.dataset.field = item.field;
      return option;
    }));
    codeOptions.hidden = !matches.length;
    codeOptions.selectedIndex = -1;
    useCode.disabled = true;
    searchStatus.textContent = !matches.length ? "No matching codes."
      : matches.length > 75 ? "Showing the first 75 matches. Type more to narrow the list."
      : matches.length + (matches.length === 1 ? " matching code." : " matching codes.");
  }

  organism.addEventListener("change", selectOrganism);
  groupField.addEventListener("change", () => {
    groupValue.value = "";
    if (codeSearch) codeSearch.value = "";
    syncGroupList();
    renderPreview();
  });
  codeSearch?.addEventListener("input", syncGroupList);
  codeSearch?.addEventListener("keydown", event => {
    if (event.key === "Enter") {
      event.preventDefault();
      if (!codeOptions.hidden) codeOptions.focus();
    }
  });
  codeOptions?.addEventListener("change", () => {
    useCode.disabled = !codeOptions.selectedOptions.length;
  });
  useCode?.addEventListener("click", () => {
    const choice = codeOptions.selectedOptions[0];
    if (!choice) return;
    if (choice.dataset.field === "organism") {
      organism.value = choice.value;
      selectOrganism();
    } else {
      if (organism.value) {
        organism.value = "";
        selectOrganism();
      }
      groupField.value = choice.dataset.field;
      groupValue.value = choice.value;
    }
    codePicker.open = false;
    codePicker.querySelector("summary").focus();
    renderPreview();
  });
  form.addEventListener("input", renderPreview);
  syncGroupList();
  renderPreview();
})();
