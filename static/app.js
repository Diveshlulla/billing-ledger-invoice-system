// Global UI helpers for searchable dropdowns, live table search, and confirm modal

let confirmTargetForm = null;

// Close dropdowns when user clicks outside
document.addEventListener("click", (event) => {
    const openDropdowns = document.querySelectorAll(".big-dropdown.open");
    for (const dropdown of openDropdowns) {
        if (!dropdown.contains(event.target)) {
            dropdown.classList.remove("open");
        }
    }
});

function filterDropdownList(dropdown, queryText) {
    const menu = dropdown.querySelector(".big-dropdown-menu");
    if (!menu) return;

    const items = Array.from(menu.querySelectorAll(".big-dropdown-item"));
    const emptyMsg = menu.querySelector(".big-dropdown-empty");
    const q = (queryText || "").trim().toLowerCase();

    const hasExactMatch = items.some(
        (item) => (item.dataset.value || "").toLowerCase() === q
    );

    let visibleCount = 0;
    for (const item of items) {
        const valueText = (item.dataset.value || "").toLowerCase();
        const labelText = (item.textContent || "").toLowerCase();
        const shouldShow =
            !q || hasExactMatch || valueText.includes(q) || labelText.includes(q);
        item.style.display = shouldShow ? "flex" : "none";
        if (shouldShow) {
            visibleCount += 1;
        }
    }

    if (emptyMsg) {
        emptyMsg.style.display = visibleCount === 0 ? "block" : "none";
    }
}

function visibleDropdownItems(menu) {
    const allItems = Array.from(menu.querySelectorAll(".big-dropdown-item"));
    return allItems.filter((item) => item.style.display !== "none");
}

function pickDropdownItem(dropdown, input, item) {
    input.value = item.dataset.value || "";

    const hiddenId = dropdown.dataset.hiddenTarget;
    if (hiddenId) {
        const hiddenField = document.getElementById(hiddenId);
        if (hiddenField) {
            hiddenField.value = item.dataset.id || "";
        }
    }

    // Auto-fill unit column if this dropdown is for a product row
    if (item.dataset.unit !== undefined) {
        const row = dropdown.closest("tr");
        if (row) {
            const unitField = row.querySelector("input[name='unit[]']");
            if (unitField) {
                unitField.value = item.dataset.unit;
            }
        }
    }

    input.dispatchEvent(new Event("change", { bubbles: true }));
}

function highlightDropdownOption(dropdown, menu, input, nextIndex, updateInput) {
    const visible = visibleDropdownItems(menu);
    for (const el of menu.querySelectorAll(".big-dropdown-item.active")) {
        el.classList.remove("active");
    }

    if (visible.length === 0) {
        dropdown._activeIndex = -1;
        return;
    }

    let idx = nextIndex;
    if (idx < 0) idx = visible.length - 1;
    if (idx >= visible.length) idx = 0;

    dropdown._activeIndex = idx;
    const activeItem = visible[idx];
    activeItem.classList.add("active");
    activeItem.scrollIntoView({ block: "nearest" });

    if (updateInput) {
        pickDropdownItem(dropdown, input, activeItem);
    }
}

window.initBigDropdown = function (dropdown) {
    if (!dropdown || dropdown.dataset.bound === "1") return;
    dropdown.dataset.bound = "1";
    dropdown._activeIndex = -1;

    const input = dropdown.querySelector(".big-dropdown-input");
    const toggleBtn = dropdown.querySelector(".big-dropdown-btn");
    const menu = dropdown.querySelector(".big-dropdown-menu");
    if (!input || !toggleBtn || !menu) return;

    toggleBtn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();

        const wasOpen = dropdown.classList.contains("open");
        for (const other of document.querySelectorAll(".big-dropdown.open")) {
            other.classList.remove("open");
        }

        if (!wasOpen) {
            filterDropdownList(dropdown, "");
            dropdown._activeIndex = -1;
            dropdown.classList.add("open");
            input.focus();
        }
    });

    if (!input.readOnly) {
        input.addEventListener("input", () => {
            filterDropdownList(dropdown, input.value);
            dropdown._activeIndex = -1;
            for (const el of menu.querySelectorAll(".big-dropdown-item.active")) {
                el.classList.remove("active");
            }
            dropdown.classList.add("open");
        });
    } else {
        input.addEventListener("click", (e) => {
            e.stopPropagation();
            filterDropdownList(dropdown, "");
            dropdown._activeIndex = -1;
            dropdown.classList.toggle("open");
        });
    }

    input.addEventListener("keydown", (e) => {
        const isOpen = dropdown.classList.contains("open");

        if (e.key === "ArrowDown") {
            e.preventDefault();
            if (!isOpen) {
                filterDropdownList(dropdown, input.value);
                dropdown._activeIndex = -1;
                dropdown.classList.add("open");
            }
            const cur = dropdown._activeIndex !== undefined ? dropdown._activeIndex : -1;
            highlightDropdownOption(dropdown, menu, input, cur + 1, true);
        } else if (e.key === "ArrowUp") {
            e.preventDefault();
            if (!isOpen) {
                filterDropdownList(dropdown, input.value);
                dropdown._activeIndex = 0;
                dropdown.classList.add("open");
            }
            const cur = dropdown._activeIndex !== undefined ? dropdown._activeIndex : 0;
            highlightDropdownOption(dropdown, menu, input, cur - 1, true);
        } else if (e.key === "Enter") {
            if (isOpen) {
                e.preventDefault();
                const visible = visibleDropdownItems(menu);
                if (dropdown._activeIndex >= 0 && dropdown._activeIndex < visible.length) {
                    pickDropdownItem(dropdown, input, visible[dropdown._activeIndex]);
                }
                dropdown.classList.remove("open");
            }
        } else if (e.key === "Escape" || e.key === "Tab") {
            dropdown.classList.remove("open");
        }
    });

    menu.addEventListener("click", (e) => {
        const clickedItem = e.target.closest(".big-dropdown-item");
        if (!clickedItem) return;
        pickDropdownItem(dropdown, input, clickedItem);
        dropdown.classList.remove("open");
    });
};

window.initAllBigDropdowns = function (container) {
    const scope = container || document;
    const dropdowns = scope.querySelectorAll(".big-dropdown");
    for (const dd of dropdowns) {
        window.initBigDropdown(dd);
    }
};

window.openConfirmModal = function (form, title, message, confirmText) {
    confirmTargetForm = form;
    const modal = document.getElementById("confirmModal");
    if (!modal) {
        if (window.confirm(message)) {
            form.submit();
        }
        return false;
    }

    document.getElementById("confirmModalTitle").textContent = title || "Confirm Action";
    document.getElementById("confirmModalMessage").textContent = message || "Are you sure?";
    document.getElementById("confirmModalOk").textContent = confirmText || "Yes, Delete";
    modal.classList.add("open");
    return false;
};

window.closeConfirmModal = function () {
    const modal = document.getElementById("confirmModal");
    if (modal) {
        modal.classList.remove("open");
    }
    confirmTargetForm = null;
};

document.addEventListener("DOMContentLoaded", () => {
    window.initAllBigDropdowns(document);

    const okBtn = document.getElementById("confirmModalOk");
    if (okBtn) {
        okBtn.addEventListener("click", () => {
            if (confirmTargetForm) {
                const target = confirmTargetForm;
                confirmTargetForm = null;
                target.submit();
            }
        });
    }

    // Filter table rows live while typing in search box
    const searchBoxes = document.querySelectorAll("[data-live-table]");
    for (const box of searchBoxes) {
        const tableSelector = box.getAttribute("data-live-table");
        const tbody = document.querySelector(tableSelector + " tbody");
        if (!tbody) continue;

        box.addEventListener("input", () => {
            const query = box.value.trim().toLowerCase();
            const rows = tbody.querySelectorAll("tr[data-search]");
            for (const row of rows) {
                const text = (row.getAttribute("data-search") || "").toLowerCase();
                row.style.display = !query || text.includes(query) ? "" : "none";
            }
        });
    }
});
