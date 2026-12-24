/* Tax Saving Assistant - Phase 7 Analytics Charts (Chart.js with offline guard) */

document.addEventListener("DOMContentLoaded", () => {
    if (typeof Chart === "undefined") {
        document.querySelectorAll(".chart-fallback").forEach((el) => {
            el.classList.remove("is-hidden");
        });
        return;
    }

    const fmtINR = (val) =>
        new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 0,
        }).format(val || 0);

    const readJson = (id) => {
        const el = document.getElementById(id);
        if (!el) return null;
        try {
            return JSON.parse(el.textContent);
        } catch {
            return null;
        }
    };

    // 1. Old vs New Regime Bar Chart
    const regimeCanvas = document.getElementById("regimeComparisonChart");
    const regimeData = readJson("regimeChartData");
    if (regimeCanvas && regimeData) {
        new Chart(regimeCanvas, {
            type: "bar",
            data: {
                labels: regimeData.labels,
                datasets: [
                    {
                        label: "Old Tax Regime",
                        data: regimeData.old,
                        backgroundColor: "#0b1f3a",
                        borderRadius: 6,
                    },
                    {
                        label: "New Tax Regime",
                        data: regimeData.new,
                        backgroundColor: "#0ea5e9",
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${fmtINR(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { callback: (v) => fmtINR(v) },
                    },
                },
            },
        });
    }

    // 2. Income Distribution Doughnut Chart
    const incomeCanvas = document.getElementById("incomeDistributionChart");
    const incomeData = readJson("incomeChartData");
    if (incomeCanvas && incomeData && incomeData.has_data) {
        new Chart(incomeCanvas, {
            type: "doughnut",
            data: {
                labels: incomeData.labels,
                datasets: [
                    {
                        data: incomeData.values,
                        backgroundColor: incomeData.colors,
                        borderWidth: 2,
                        borderColor: "#ffffff",
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: "bottom" },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.label}: ${fmtINR(ctx.raw)}`,
                        },
                    },
                },
            },
        });
    }

    // 3. Deduction Breakdown Grouped Bar Chart
    const dedCanvas = document.getElementById("deductionBreakdownChart");
    const dedData = readJson("deductionChartData");
    if (dedCanvas && dedData && dedData.has_data) {
        new Chart(dedCanvas, {
            type: "bar",
            data: {
                labels: dedData.labels,
                datasets: [
                    {
                        label: "Entered",
                        data: dedData.entered,
                        backgroundColor: "#94a3b8",
                        borderRadius: 5,
                    },
                    {
                        label: "Eligible (Old)",
                        data: dedData.eligible_old,
                        backgroundColor: "#0b1f3a",
                        borderRadius: 5,
                    },
                    {
                        label: "Eligible (New)",
                        data: dedData.eligible_new,
                        backgroundColor: "#0ea5e9",
                        borderRadius: 5,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${fmtINR(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { callback: (v) => fmtINR(v) },
                    },
                },
            },
        });
    }

    // 4. Tax-Saving Scenarios Chart
    const savCanvas = document.getElementById("savingsScenarioChart");
    const savData = readJson("savingsChartData");
    if (savCanvas && savData && savData.has_data) {
        new Chart(savCanvas, {
            type: "bar",
            data: {
                labels: savData.labels,
                datasets: [
                    {
                        label: "Current Tax",
                        data: savData.current_tax,
                        backgroundColor: "#64748b",
                        borderRadius: 5,
                    },
                    {
                        label: "Projected Tax (After Scenario)",
                        data: savData.projected_tax,
                        backgroundColor: "#10b981",
                        borderRadius: 5,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${fmtINR(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { callback: (v) => fmtINR(v) },
                    },
                },
            },
        });
    }
});
