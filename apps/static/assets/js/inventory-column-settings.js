(() => {
  const form = document.getElementById("inventory-column-settings-form");
  if (!form) return;

  const typeRadios = Array.from(form.querySelectorAll('input[name="column_type"]'));
  const catalogSection = document.getElementById("inventory-catalog-section");
  const organismSection = document.getElementById("inventory-individual-organism");
  const groupSection = document.getElementById("inventory-catalog-group-fields");
  const manualHelp = document.getElementById("inventory-manual-instructions");
  const typeHelp = document.getElementById("inventory-column-type-help");
  const details = document.getElementById("inventory-column-details");
  const organism = form.elements.namedItem("Org_Col_ID");
  const key = form.elements.namedItem("inventory_key");
  const code = form.elements.namedItem("Org_Col_Code");
  const name = form.elements.namedItem("Org_Col_Name");
  const group = form.elements.namedItem("Org_Col_Group");
  const groupField = form.elements.namedItem("inventory_group_field");
  const groupValue = form.elements.namedItem("inventory_group_value");
  const search = document.getElementById("inventory-catalog-search");
  const results = document.getElementById("inventory-catalog-results");
  const status = document.getElementById("inventory-search-status");
  const searchLabel = document.getElementById("inventory-catalog-search-label");
  const useResult = document.getElementById("inventory-use-catalog-result");
  const memberPanel = document.getElementById("inventory-catalog-members");
  const memberTitle = document.getElementById("inventory-catalog-members-title");
  const memberSummary = document.getElementById("inventory-catalog-members-summary");
  const memberList = document.getElementById("inventory-catalog-members-list");
  const catalogGroups = Array.from(form.querySelectorAll("datalist[data-code-field]"));
  const catalogOrganisms = Array.from(organism.options).filter(option => option.dataset.organismCode);
  const preview = document.getElementById("draft-inventory-preview");
  const autoValues = new Map();
  const currentType = () => typeRadios.find(radio => radio.checked)?.value || "organism";

  function updateTypeUI(reset = false) {
    const kind = currentType();
    if (reset) {
      if (kind !== "organism") organism.value = "";
      if (kind !== "group") {
        groupField.value = "";
        groupValue.value = "";
      }
      if (kind === "manual" && !key.disabled) {
        for (const input of [key, code, name, group]) {
          if (autoValues.has(input) && input.value === autoValues.get(input)) input.value = "";
        }
      }
    }
    if (catalogSection) catalogSection.hidden = kind === "manual";
    if (organismSection) organismSection.hidden = kind !== "organism";
    if (groupSection) groupSection.hidden = kind !== "group";
    if (manualHelp) manualHelp.hidden = kind !== "manual";
    if (typeHelp) typeHelp.textContent = {
      organism: "Search or select one WHONET organism. Its code, name and reporting heading are filled automatically.",
      group: "Search a genus/family group or enter its catalog field and code. You can preview the organisms in that group.",
      manual: "Create an independent Other category with your own column code and heading. No organism or genus is required."
    }[kind];
    if ((kind === "manual" || kind === "group") && details) details.open = true;
    if (search) {
      search.placeholder = kind === "group" ? "Search genus, family, or group code" : "Search WHONET code or organism name";
    }
    if (searchLabel) searchLabel.textContent = kind === "group" ? "Search catalog group codes or group names" : "Search WHONET organism code or organism name";
    clearMembers();
    syncSearch();
    renderPreview();
  }
  function setType(value) {
    const selected = typeRadios.find(radio => radio.value === value);
    if (selected && !selected.checked) {
      selected.checked = true;
      updateTypeUI(true);
    }
  }
  typeRadios.forEach(radio => radio.addEventListener("change", () => updateTypeUI(true)));
  const groupNames = new Map(catalogGroups.map(item => [item.dataset.codeField, item.dataset.codeLabel]));
  const groupFields = Array.from(groupNames.keys());
  const attrName = field => "catalog" + field.split("_").map(word => word[0] + word.slice(1).toLowerCase()).join("");
  const memberships = new Map();
  for (const field of groupFields) {
    for (const option of catalogOrganisms) {
      const value = (option.dataset[attrName(field)] || "").trim().toUpperCase();
      if (!value) continue;
      const lookup = field + ":" + value;
      if (!memberships.has(lookup)) memberships.set(lookup, []);
      memberships.get(lookup).push(option);
    }
  }
  for (const items of memberships.values()) {
    items.sort((a, b) => a.textContent.localeCompare(b.textContent));
  }
  const membersFor = (field, value) => memberships.get(field + ":" + value.trim().toUpperCase()) || [];

  function fillDefault(input, value) {
    if (!input.disabled && (!input.value.trim() || input.value === autoValues.get(input))) {
      input.value = value;
      autoValues.set(input, value);
    }
  }

  function setMembers(title, items, emptyText) {
    if (!memberPanel) return;
    memberPanel.hidden = false;
    memberTitle.textContent = title;
    memberSummary.textContent = items.length
      ? items.length + (items.length === 1 ? " matching organism." : " matching organisms.")
      : (emptyText || "No organisms match this catalog group.");
    memberList.replaceChildren(...items.slice(0, 40).map(option => {
      const li = document.createElement("li");
      li.textContent = option.dataset.organismCode + " — " + option.dataset.organismName;
      return li;
    }));
    if (items.length > 40) memberSummary.textContent += " Showing the first 40.";
  }

  function clearMembers() {
    if (memberPanel) memberPanel.hidden = true;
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

  function showOrganismMembership(option) {
    if (!option || !option.dataset.organismCode) return clearMembers();
    const matches = groupFields
      .map(field => ({ field, value: (option.dataset[attrName(field)] || "").trim() }))
      .filter(item => item.value);
    if (!memberPanel) return;
    memberPanel.hidden = false;
    memberTitle.textContent = option.dataset.organismCode + " — " + option.dataset.organismName;
    memberSummary.textContent = matches.length
      ? "Catalog membership (the saved individual-organism column does not require a group code):"
      : "No catalog group code is recorded for this organism.";
    memberList.replaceChildren(...matches.map(item => {
      const li = document.createElement("li");
      li.textContent = groupNames.get(item.field) + ": " + item.value;
      return li;
    }));
  }

  function selectOrganism() {
    if (organism.value) setType("organism");
    const selected = organism.selectedOptions[0]?.dataset || {};
    fillDefault(key, selected.organismCode || "");
    fillDefault(code, selected.organismCode || "");
    fillDefault(name, selected.organismName || "");
    fillDefault(group, selected.inventoryGroup || "");
    if (key.disabled && selected.organismCode) {
      code.value = selected.organismCode;
      name.value = selected.organismName;
      group.value = selected.inventoryGroup || "";
    }
    if (selected.organismCode) {
      groupField.value = "";
      groupValue.value = "";
    }
    showOrganismMembership(organism.selectedOptions[0]);
    renderPreview();
  }

  function selectCatalogGroup(field, value) {
    setType("group");
    organism.value = "";
    groupField.value = field;
    groupValue.value = value;
    const matches = membersFor(field, value);
    setMembers(groupNames.get(field) + ": " + value, matches);
    if (matches.length) {
      if (key.disabled) {
        code.value = value.toUpperCase().slice(0, 20);
        name.value = matches.length === 1 ? matches[0].dataset.organismName : (groupNames.get(field) + " " + value);
        group.value = matches[0].dataset.inventoryGroup || "Organisms";
      }
      fillDefault(key, (field.toUpperCase() + "_" + value.toUpperCase().replace(/[^A-Z0-9]+/g, "_")).slice(0, 20));
      fillDefault(code, value.toUpperCase());
      fillDefault(name, matches.length === 1 ? matches[0].dataset.organismName : (groupNames.get(field) + " " + value));
      fillDefault(group, matches[0].dataset.inventoryGroup || "Organisms");
    }
    renderPreview();
  }

  function syncSearch() {
    if (!search || !results) return;
    const kind = currentType();
    results.replaceChildren();
    results.selectedIndex = -1;
    useResult.disabled = true;
    if (kind === "manual") {
      results.hidden = true;
      status.textContent = "Manual / Other columns do not need a catalog search.";
      return;
    }

    const terms = search.value.trim().toUpperCase().split(/\\s+/).filter(Boolean);
    const matches = text => terms.every(term => text.toUpperCase().includes(term));
    let all = [];
    if (kind === "group") {
      all = catalogGroups.flatMap(source => Array.from(source.options).map(option => {
        const field = source.dataset.codeField;
        const value = option.value;
        const members = membersFor(field, value);
        return {
          type: "group", field, value,
          label: source.dataset.codeLabel + ": " + value + " (" + members.length + " organisms)",
          text: source.dataset.codeLabel + " " + value + " " + members.map(member => member.textContent).join(" "),
        };
      })).filter(item => matches(item.text));
    } else {
      all = catalogOrganisms.filter(option =>
        matches(option.textContent + " " + (option.dataset.organismName || "") +
          " " + (option.dataset.organismCode || "") + " " + (option.dataset.catalogSearch || ""))
      ).map(option => ({
        type: "organism", value: option.value,
        label: option.dataset.organismCode + " — " + option.dataset.organismName,
      }));
    }

    all.sort((a, b) => a.label.localeCompare(b.label));
    const visible = all.slice(0, 75);
    results.replaceChildren(...visible.map(item => {
      const option = new Option(item.label, item.value);
      option.dataset.type = item.type;
      if (item.field) option.dataset.field = item.field;
      return option;
    }));
    results.hidden = !visible.length;
    status.textContent = !all.length
      ? (kind === "group" ? "No matching catalog groups." : "No matching organisms.")
      : all.length > visible.length
        ? "Showing " + visible.length + " of " + all.length + " " +
          (kind === "group" ? "groups" : "organisms") + ". Type more to narrow the list."
        : all.length + (kind === "group" ? " catalog groups available." : " organisms available.");
  }

  organism.addEventListener("change", selectOrganism);
  groupField.addEventListener("change", () => {
    if (groupField.value) setType("group");
    if (groupField.value) organism.value = "";
    groupValue.value = "";
    clearMembers();
    renderPreview();
  });
  groupValue.addEventListener("input", () => {
    if (groupField.value && groupValue.value.trim()) {
      setMembers(groupNames.get(groupField.value) + ": " + groupValue.value.trim(),
        membersFor(groupField.value, groupValue.value.trim()));
    } else clearMembers();
  });
  search?.addEventListener("input", syncSearch);
  search?.addEventListener("keydown", event => {
    if (event.key === "Enter") {
      event.preventDefault();
      if (!results.hidden) results.focus();
    }
  });
  results?.addEventListener("change", () => {
    useResult.disabled = results.selectedIndex < 0;
    const choice = results.selectedOptions[0];
    if (!choice || choice.dataset.type !== currentType()) return;
    if (choice.dataset.type === "organism") {
      showOrganismMembership(catalogOrganisms.find(option => option.value === choice.value));
    } else {
      setMembers(groupNames.get(choice.dataset.field) + ": " + choice.value,
        membersFor(choice.dataset.field, choice.value));
    }
  });
  useResult?.addEventListener("click", () => {
    const choice = results.selectedOptions[0];
    if (!choice || choice.dataset.type !== currentType()) return;
    if (choice.dataset.type === "organism") {
      organism.value = choice.value;
      selectOrganism();
    } else {
      selectCatalogGroup(choice.dataset.field, choice.value);
    }
    document.getElementById("column-form").scrollIntoView({ block: "start", behavior: "smooth" });
  });
  form.addEventListener("input", renderPreview);
  syncSearch();
  updateTypeUI();
})();
