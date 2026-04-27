document.addEventListener("DOMContentLoaded", () => {
    const trendData = window.allerSenseTrendData;
    const dashboardSummary = window.allerSenseDashboardSummary;
    const setLegendValue = (elementId, value) => {
        const element = document.getElementById(elementId);

        if (element) {
            element.textContent = value;
        }
    };

    if (!trendData || typeof Chart === "undefined" || !trendData.labels || !trendData.labels.length) {
        return;
    }

    const chartConfigs = [
        {
            elementId: "pollenTrendChart",
            label: "Pollen",
            values: trendData.pollen,
            color: "#d97706",
        },
        {
            elementId: "dustTrendChart",
            label: "Dust",
            values: trendData.dust,
            color: "#b45309",
        },
        {
            elementId: "airQualityTrendChart",
            label: "Air Quality",
            values: trendData.air_quality,
            color: "#2563eb",
        },
        {
            elementId: "moldSporesTrendChart",
            label: "Mold Spores",
            values: trendData.mold_spores,
            color: "#059669",
        },
        {
            elementId: "humidityTrendChart",
            label: "Humidity",
            values: trendData.humidity,
            color: "#0284c7",
        },
        {
            elementId: "temperatureTrendChart",
            label: "Temperature",
            values: trendData.temperature,
            color: "#f97316",
        },
    ];

    chartConfigs.forEach((chartConfig) => {
        const canvas = document.getElementById(chartConfig.elementId);

        if (!canvas) {
            return;
        }

        new Chart(canvas, {
            type: "line",
            data: {
                labels: trendData.labels,
                datasets: [
                    {
                        label: chartConfig.label,
                        data: chartConfig.values,
                        borderColor: chartConfig.color,
                        backgroundColor: `${chartConfig.color}22`,
                        fill: true,
                        tension: 0.35,
                        pointRadius: 3,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false,
                    },
                    tooltip: {
                        backgroundColor: "#17324d",
                        titleColor: "#f8fbff",
                        bodyColor: "#f8fbff",
                        padding: 12,
                    },
                },
                scales: {
                    x: {
                        ticks: {
                            color: "#4b637a",
                        },
                        grid: {
                            color: "rgba(88, 116, 142, 0.12)",
                        },
                    },
                    y: {
                        beginAtZero: true,
                        ticks: {
                            color: "#4b637a",
                        },
                        grid: {
                            color: "rgba(88, 116, 142, 0.12)",
                        },
                    },
                },
            },
        });
    });

    if (dashboardSummary) {
        const riskCanvas = document.getElementById("riskDistributionChart");
        const airCanvas = document.getElementById("airQualitySummaryChart");

        if (riskCanvas) {
            setLegendValue("riskLegendLow", dashboardSummary.lowRiskCount);
            setLegendValue("riskLegendModerate", dashboardSummary.moderateRiskCount);
            setLegendValue("riskLegendHigh", dashboardSummary.highRiskCount);

            new Chart(riskCanvas, {
                type: "doughnut",
                data: {
                    labels: ["Low", "Moderate", "High"],
                    datasets: [
                        {
                            data: [
                                dashboardSummary.lowRiskCount,
                                dashboardSummary.moderateRiskCount,
                                dashboardSummary.highRiskCount,
                            ],
                            backgroundColor: ["#1f8f5f", "#c78a2f", "#c74b4b"],
                            borderWidth: 0,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "68%",
                    layout: {
                        padding: 8,
                    },
                    plugins: {
                        legend: {
                            display: false,
                        },
                        tooltip: {
                            backgroundColor: "#17324d",
                            titleColor: "#f8fbff",
                            bodyColor: "#f8fbff",
                            padding: 12,
                        },
                    },
                },
            });
        }

        if (airCanvas) {
            const airQualityValues = dashboardSummary.airQualityValues || [];
            const groupedAir = {
                good: airQualityValues.filter((value) => value < 51).length,
                moderate: airQualityValues.filter((value) => value >= 51 && value < 101).length,
                sensitive: airQualityValues.filter((value) => value >= 101 && value < 151).length,
                unhealthy: airQualityValues.filter((value) => value >= 151).length,
            };

            setLegendValue("airLegendGood", groupedAir.good);
            setLegendValue("airLegendModerate", groupedAir.moderate);
            setLegendValue("airLegendSensitive", groupedAir.sensitive);
            setLegendValue("airLegendUnhealthy", groupedAir.unhealthy);

            new Chart(airCanvas, {
                type: "doughnut",
                data: {
                    labels: ["Good", "Moderate", "Sensitive", "Unhealthy+"],
                    datasets: [
                        {
                            data: [
                                groupedAir.good,
                                groupedAir.moderate,
                                groupedAir.sensitive,
                                groupedAir.unhealthy,
                            ],
                            backgroundColor: ["#1f8f5f", "#c78a2f", "#d97706", "#c74b4b"],
                            borderWidth: 0,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "68%",
                    layout: {
                        padding: 8,
                    },
                    plugins: {
                        legend: {
                            display: false,
                        },
                        tooltip: {
                            backgroundColor: "#17324d",
                            titleColor: "#f8fbff",
                            bodyColor: "#f8fbff",
                            padding: 12,
                        },
                    },
                },
            });
        }
    }
});
