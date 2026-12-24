/* Tax Saving Assistant - Phase 1 Foundation Scripts */

document.addEventListener("DOMContentLoaded", () => {
    initMobileNav();
    initHealthCheck();
    initFlashDismiss();
    initPasswordToggles();
    initIncomeWizard();
});

function initMobileNav() {
    const toggle = document.getElementById("navToggle");
    const menu = document.getElementById("navMenu");

    if (!toggle || !menu) {
        return;
    }

    const closeMenu = () => {
        menu.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
    };

    toggle.addEventListener("click", () => {
        const isOpen = menu.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", String(isOpen));
    });

    menu.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", closeMenu);
    });

    document.addEventListener("click", (event) => {
        if (!menu.classList.contains("is-open")) {
            return;
        }
        if (!menu.contains(event.target) && !toggle.contains(event.target)) {
            closeMenu();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            closeMenu();
        }
    });
}

async function initHealthCheck() {
    const indicator = document.getElementById("healthStatus");
    if (!indicator) {
        return;
    }

    const statusText = indicator.querySelector(".status-text");
    const healthUrl = indicator.dataset.healthUrl || "/health";

    try {
        const response = await fetch(healthUrl, {
            headers: { Accept: "application/json" },
        });
        const data = await response.json();

        if (response.ok && data.status === "ok") {
            indicator.classList.add("is-healthy");
            statusText.textContent = "Flask & SQLite Connected";
        } else {
            indicator.classList.add("is-error");
            statusText.textContent = "Database Unavailable";
        }
    } catch {
        indicator.classList.add("is-error");
        statusText.textContent = "Unable to Reach Server";
    }
}

function initFlashDismiss() {
    document.querySelectorAll(".alert-close").forEach((button) => {
        button.addEventListener("click", () => {
            const alert = button.closest(".alert");
            if (alert) {
                alert.remove();
            }
        });
    });
}

function initPasswordToggles() {
    document.querySelectorAll("[data-toggle-password]").forEach((button) => {
        button.addEventListener("click", () => {
            const field = button.closest(".password-field");
            const input = field ? field.querySelector("input") : null;
            if (!input) {
                return;
            }
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            button.textContent = show ? "Hide" : "Show";
            button.setAttribute("aria-label", show ? "Hide password" : "Show password");
        });
    });
}

function formatINR(value) {
    const amount = Number.isFinite(value) && value >= 0 ? value : 0;
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    }).format(amount);
}

function initIncomeWizard() {
    const wizard = document.getElementById("incomeWizard");
    const form = document.getElementById("incomeForm");
    if (!wizard || !form) {
        return;
    }

    wizard.classList.add("wizard-enhanced");

    const sections = Array.from(wizard.querySelectorAll(".wizard-section"));
    const stepButtons = Array.from(wizard.querySelectorAll(".wizard-step"));
    const progressBar = document.getElementById("wizardProgressBar");
    const employmentSelect = document.getElementById("employmentTypeSelect");
    const salaryNote = document.getElementById("salaryContextNote");
    const totalSteps = sections.length;

    let currentStep = 1;

    const parseAmount = (input) => {
        const parsed = parseFloat(input.value);
        return Number.isFinite(parsed) && parsed > 0 ? parsed : 0;
    };

    const updateTotalsAndReview = () => {
        let salaryTotal = 0;
        form.querySelectorAll('[data-group="salary"]').forEach((input) => {
            salaryTotal += parseAmount(input);
        });

        let otherExclCg = 0;
        form.querySelectorAll('[data-group="other"]').forEach((input) => {
            otherExclCg += parseAmount(input);
        });

        let capitalGains = 0;
        form.querySelectorAll('[data-group="capital_gains"]').forEach((input) => {
            capitalGains += parseAmount(input);
        });

        const otherTotal = otherExclCg + capitalGains;

        const setText = (id, text) => {
            const el = document.getElementById(id);
            if (el) {
                el.textContent = text;
            }
        };

        setText("salaryTotalDisplay", formatINR(salaryTotal));
        setText("capitalGainsSubDisplay", formatINR(capitalGains));
        setText("otherTotalDisplay", formatINR(otherTotal));
        setText("reviewSalaryTotal", formatINR(salaryTotal));
        setText("reviewOtherExclCg", formatINR(otherExclCg));
        setText("reviewCapitalGains", formatINR(capitalGains));
        setText("reviewOtherTotal", formatINR(otherTotal));

        form.querySelectorAll("[data-review]").forEach((input) => {
            const key = input.dataset.review;
            const preview = form.querySelector(`[data-preview="${key}"]`);
            if (preview) {
                const value = input.value ? input.value.trim() : "";
                preview.textContent = value || "Not provided";
            }
        });

        if (employmentSelect && salaryNote) {
            if (employmentSelect.value === "Salaried") {
                salaryNote.textContent =
                    "Enter annual amounts in Indian Rupees (₹). Each component is stored separately so exemptions can be evaluated accurately in later phases. Enter 0 if not applicable.";
            } else {
                salaryNote.textContent =
                    "You selected " +
                    employmentSelect.value +
                    ". Leave salary fields at 0 if you have no salary income, or enter any applicable salary components.";
            }
        }
    };

    const showStep = (stepNumber) => {
        currentStep = Math.max(1, Math.min(totalSteps, stepNumber));

        sections.forEach((section) => {
            const isTarget = Number(section.dataset.step) === currentStep;
            section.classList.toggle("is-active", isTarget);
        });

        stepButtons.forEach((btn) => {
            const num = Number(btn.dataset.stepTarget);
            btn.classList.toggle("is-active", num === currentStep);
            btn.classList.toggle("is-complete", num < currentStep);
            btn.setAttribute("aria-current", num === currentStep ? "step" : "false");
        });

        if (progressBar) {
            progressBar.style.width = `${(currentStep / totalSteps) * 100}%`;
        }

        updateTotalsAndReview();
    };

    stepButtons.forEach((btn) => {
        btn.addEventListener("click", () => {
            showStep(Number(btn.dataset.stepTarget));
        });
    });

    wizard.querySelectorAll("[data-next-step]").forEach((btn) => {
        btn.addEventListener("click", () => {
            showStep(Number(btn.dataset.nextStep));
            wizard.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    });

    wizard.querySelectorAll("[data-prev-step]").forEach((btn) => {
        btn.addEventListener("click", () => {
            showStep(Number(btn.dataset.prevStep));
            wizard.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    });

    form.addEventListener("input", updateTotalsAndReview);
    form.addEventListener("change", updateTotalsAndReview);

    // Highlight and jump to the first section with server-side validation errors.
    let firstErrorStep = null;
    sections.forEach((section) => {
        const hasError = section.querySelector(".field-error") !== null;
        const stepNum = Number(section.dataset.step);
        if (hasError) {
            const matchingBtn = stepButtons.find((b) => Number(b.dataset.stepTarget) === stepNum);
            if (matchingBtn) {
                matchingBtn.classList.add("has-error");
            }
            if (firstErrorStep === null) {
                firstErrorStep = stepNum;
            }
        }
    });

    showStep(firstErrorStep || 1);
}
