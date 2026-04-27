document.addEventListener("DOMContentLoaded", () => {
    const config = window.allerSenseDashboardConfig || {};
    const metricCards = Array.from(document.querySelectorAll("[data-metric]"));
    const chartCards = Array.from(document.querySelectorAll("[data-chart]"));
    const filterButtons = Array.from(document.querySelectorAll("[data-filter]"));
    const toastStack = document.getElementById("notificationToastStack");
    const liveAlertBanner = document.getElementById("liveAlertBanner");
    const liveAlertTitle = document.getElementById("liveAlertTitle");
    const liveAlertMessage = document.getElementById("liveAlertMessage");
    const areaInput = document.getElementById("areaInput");
    const searchAreaBtn = document.getElementById("searchAreaBtn");
    const useLocationBtn = document.getElementById("useLocationBtn");
    const locationSearchMessage = document.getElementById("locationSearchMessage");

    const valueElements = {
        temperature: document.getElementById("tempValue"),
        humidity: document.getElementById("humidityValue"),
        dust: document.getElementById("dustValue"),
        air_quality: document.getElementById("aqiValue"),
        pollen_prediction: document.getElementById("pollenValue"),
        smoke_prediction: document.getElementById("smokeValue"),
        chemical_prediction: document.getElementById("chemicalValue"),
    };

    const predictionNoteElements = {
        pollen_prediction: document.getElementById("pollenExplain"),
        smoke_prediction: document.getElementById("smokeExplain"),
        chemical_prediction: document.getElementById("chemicalExplain"),
    };

    const summaryElements = {
        predictionValue: document.getElementById("predictionValue"),
        predictionMessage: document.getElementById("predictionMessage"),
        futureTrendValue: document.getElementById("futureTrendValue"),
        futureTrendMessage: document.getElementById("futureTrendMessage"),
        riskScoreValue: document.getElementById("riskScoreValue"),
        reasonValue: document.getElementById("reasonValue"),
        summaryRiskValue: document.getElementById("summaryRiskValue"),
        summaryAdviceValue: document.getElementById("summaryAdviceValue"),
        cityName: document.getElementById("cityName"),
        dustRiskChip: document.getElementById("dustRiskChip"),
        aqiRiskChip: document.getElementById("aqiRiskChip"),
    };

    const analyticsElements = {
        avgAqi: document.getElementById("avgAqi"),
        dustExposure: document.getElementById("dustExposure"),
        riskDuration: document.getElementById("riskDuration"),
        healthAdvice: document.getElementById("healthAdvice"),
        dustExposureTrend: document.getElementById("dustExposureTrend"),
        predictionDustMessage: document.getElementById("predictionDustMessage"),
        healthTrendMessage: document.getElementById("healthTrendMessage"),
    };

    const dustInsightText = document.getElementById("dustInsightText");

    const state = {
        activeFilter: "all",
        previousValues: {},
        toastLevel: null,
        charts: {},
        latestData: null,
        selectedAllergens: Array.isArray(config.selectedAllergens) ? config.selectedAllergens : [],
        sensitivity: config.sensitivity || "Medium",
        analyticsStorageKey: "allersenseHealthAnalytics",
        activeCoordinates: null,
        activeLocationLabel: "",
    };

    const chartPalette = {
        temperature: "#f97316",
        dust: "#b45309",
        air_quality: "#2563eb",
    };

    const metricLabels = {
        temperature: "Temperature",
        humidity: "Humidity",
        dust: "Dust",
        air_quality: "Air Quality",
    };

    const applyValueAnimation = (element, nextValue) => {
        if (!element) {
            return;
        }

        const previousValue = element.textContent;
        if (String(previousValue) === String(nextValue)) {
            return;
        }

        element.textContent = nextValue;
        element.style.transition = "transform 0.25s ease, color 0.25s ease";
        element.style.transform = "scale(1.06)";
        element.style.color = "#0f6a44";

        window.setTimeout(() => {
            element.style.transform = "scale(1)";
            element.style.color = "";
        }, 350);
    };

    const applyPredictionTone = (element, noteElement, value, explanation) => {
        if (!element) {
            return;
        }

        const normalizedValue = String(value || "--").trim().toLowerCase();
        let color = "";

        if (normalizedValue === "high") {
            color = "#c74b4b";
        } else if (normalizedValue === "moderate") {
            color = "#c78a2f";
        } else if (normalizedValue === "low") {
            color = "#0f6a44";
        }

        element.style.color = color;
        if (noteElement) {
            noteElement.textContent = explanation || "Prediction updates with live data";
            noteElement.style.color = color;
        }
    };

    const readAnalyticsStorage = () => {
        try {
            const stored = window.localStorage.getItem(state.analyticsStorageKey);
            if (!stored) {
                return {
                    previousDust: null,
                    highRiskIntervals: 0,
                };
            }

            const parsed = JSON.parse(stored);
            return {
                previousDust: Number.isFinite(Number(parsed.previousDust)) ? Number(parsed.previousDust) : null,
                highRiskIntervals: Number.isFinite(Number(parsed.highRiskIntervals)) ? Number(parsed.highRiskIntervals) : 0,
            };
        } catch (error) {
            console.error("Failed to read health analytics storage:", error);
            return {
                previousDust: null,
                highRiskIntervals: 0,
            };
        }
    };

    const writeAnalyticsStorage = (payload) => {
        try {
            window.localStorage.setItem(state.analyticsStorageKey, JSON.stringify(payload));
        } catch (error) {
            console.error("Failed to write health analytics storage:", error);
        }
    };

    const dustRiskLevel = (dustValue) => {
        if (dustValue > 250) {
            return {
                label: "High",
                chipClass: "risk-chip-high",
                cardColor: "#fff0f0",
                borderColor: "rgba(199, 75, 75, 0.34)",
                insight: "High allergen presence in air",
            };
        }
        if (dustValue >= 150) {
            return {
                label: "Moderate",
                chipClass: "risk-chip-moderate",
                cardColor: "#fff6e8",
                borderColor: "rgba(199, 138, 47, 0.34)",
                insight: "Sensitive individuals be cautious",
            };
        }
        return {
            label: "Low",
            chipClass: "risk-chip-low",
            cardColor: "#ecfbf3",
            borderColor: "rgba(31, 143, 95, 0.28)",
            insight: "Safe air conditions",
        };
    };

    const aqiRiskLevel = (aqiValue) => {
        if (aqiValue >= 151) {
            return { label: "Unhealthy", chipClass: "aqi-chip-unhealthy", cardColor: "#fff0f0" };
        }
        if (aqiValue >= 101) {
            return { label: "Sensitive", chipClass: "aqi-chip-sensitive", cardColor: "#fff1e2" };
        }
        if (aqiValue >= 51) {
            return { label: "Moderate", chipClass: "aqi-chip-moderate", cardColor: "#fff6e8" };
        }
        return { label: "Good", chipClass: "aqi-chip-good", cardColor: "#ecfbf3" };
    };

    const showToast = (title, message, level) => {
        if (!toastStack || state.toastLevel === `${title}-${level}`) {
            return;
        }

        state.toastLevel = `${title}-${level}`;

        const toast = document.createElement("article");
        toast.className = `notification-toast notification-toast-${level}`;
        toast.innerHTML = `
            <div class="notification-toast-icon">${level === "high" ? "!" : "~"}</div>
            <div class="notification-toast-copy">
                <strong>${title}</strong>
                <p>${message}</p>
            </div>
        `;

        toastStack.innerHTML = "";
        toastStack.appendChild(toast);

        window.setTimeout(() => {
            if (toast.parentNode === toastStack) {
                toast.remove();
            }
            state.toastLevel = null;
        }, 4500);
    };

    const updateAlertState = (data) => {
        if (!liveAlertBanner || !liveAlertTitle || !liveAlertMessage) {
            return;
        }

        const dust = Number(data.dust || 0);

        liveAlertBanner.hidden = false;
        liveAlertBanner.className = "alert-badge alert-badge-low";

        if (dust > 250) {
            liveAlertBanner.className = "alert-badge alert-badge-high";
            liveAlertTitle.textContent = "High Dust Alert";
            liveAlertMessage.textContent = "Dust is very high right now. Reduce exposure and improve indoor air protection.";
            showToast("High Dust Alert", "Dust has crossed the high-risk level.", "high");
            return;
        }

        if (dust >= 150) {
            liveAlertBanner.className = "alert-badge alert-badge-moderate";
            liveAlertTitle.textContent = "Moderate Dust Alert";
            liveAlertMessage.textContent = "Dust is elevated. Monitor symptoms and reduce avoidable exposure.";
            showToast("Moderate Dust Alert", "Dust is currently in the moderate range.", "moderate");
            return;
        }

        liveAlertTitle.textContent = "Environment Stable";
        liveAlertMessage.textContent = "Live air conditions look stable right now for dust exposure.";
    };

    const computeTrendDirection = (values) => {
        if (!values || values.length < 4) {
            return "Stable";
        }

        const latestAverage = values.slice(-3).reduce((sum, item) => sum + item, 0) / Math.min(3, values.length);
        const earlier = values.slice(0, -3);
        const baselineAverage = earlier.length
            ? earlier.reduce((sum, item) => sum + item, 0) / earlier.length
            : latestAverage;

        if (latestAverage - baselineAverage >= 6) {
            return "Increasing";
        }
        if (latestAverage - baselineAverage <= -6) {
            return "Decreasing";
        }
        return "Stable";
    };

    const updateSummary = (data, historyEntries) => {
        const dustLevel = dustRiskLevel(Number(data.dust || 0));
        const aqiLevel = aqiRiskLevel(Number(data.air_quality || 0));
        const primaryAllergen = Number(data.dust || 0) >= Number(data.air_quality || 0) ? "Dust" : "Smoke / Air Pollution";
        const riskLabel = dustLevel.label === "High" || aqiLevel.label === "Unhealthy"
            ? "High"
            : dustLevel.label === "Moderate" || aqiLevel.label === "Sensitive" || aqiLevel.label === "Moderate"
                ? "Moderate"
                : "Low";

        const riskScore = Math.min(
            100,
            Math.round(
                (Number(data.air_quality || 0) * 0.28) +
                (Number(data.dust || 0) * 0.32) +
                (Number(data.humidity || 0) * 0.14) +
                (Number(data.temperature || 0) * 0.1) +
                (state.sensitivity === "High" ? 10 : state.sensitivity === "Low" ? -6 : 0)
            )
        );

        const trendDirection = computeTrendDirection(historyEntries.map((entry) => Number(entry.air_quality || 0)));
        const trendMessage = trendDirection === "Increasing"
            ? "Risk likely to increase in next hours."
            : trendDirection === "Decreasing"
                ? "Risk likely to decrease in next hours."
                : "Risk likely to stay fairly stable in next hours.";

        const reasons = [];
        if (Number(data.air_quality || 0) >= 101) {
            reasons.push("high AQI");
        }
        if (Number(data.dust || 0) >= 150) {
            reasons.push("elevated dust");
        }
        if (Number(data.humidity || 0) >= 70 || Number(data.humidity || 0) <= 35) {
            reasons.push("unbalanced humidity");
        }
        if (Number(data.temperature || 0) >= 32) {
            reasons.push("warm temperature");
        }

        const reasonMessage = reasons.length
            ? `${riskLabel} risk due to ${reasons.slice(0, 2).join(" and ")}.`
            : "Risk is currently low because environment values are balanced.";

        const advice = primaryAllergen === "Dust"
            ? "Focus on dust control, surface cleaning, and reducing indoor particle exposure."
            : "Focus on AQI, reduce outdoor exposure, and keep indoor air cleaner.";

        if (summaryElements.predictionValue) {
            summaryElements.predictionValue.textContent = riskLabel;
        }
        if (summaryElements.predictionMessage) {
            summaryElements.predictionMessage.textContent = trendMessage;
        }
        if (summaryElements.futureTrendValue) {
            summaryElements.futureTrendValue.textContent = trendDirection;
        }
        if (summaryElements.futureTrendMessage) {
            summaryElements.futureTrendMessage.textContent = trendMessage;
        }
        if (summaryElements.riskScoreValue) {
            summaryElements.riskScoreValue.textContent = `${riskScore}/100`;
        }
        if (summaryElements.reasonValue) {
            summaryElements.reasonValue.textContent = reasonMessage;
        }
        if (summaryElements.summaryRiskValue) {
            summaryElements.summaryRiskValue.textContent = riskLabel;
        }
        if (summaryElements.summaryAdviceValue) {
            summaryElements.summaryAdviceValue.textContent = `Main allergen: ${primaryAllergen}. ${advice}`;
        }
    };

    const updateHealthAnalytics = (data) => {
        const dust = Number(data.dust || 0);
        const airQuality = Number(data.air_quality || 0);
        const storedAnalytics = readAnalyticsStorage();
        const previousDust = storedAnalytics.previousDust;

        const avgAqi = airQuality;
        const dustExposure = Math.round(dust * 1.5);

        let riskLabel = "Low";
        let advice = "Safe environment";
        let nextHighRiskIntervals = storedAnalytics.highRiskIntervals || 0;

        if (dust > 250) {
            riskLabel = "High";
            advice = "Avoid outdoor exposure";
            nextHighRiskIntervals += 1;
        } else if (dust >= 150) {
            riskLabel = "Moderate";
            advice = "Wear mask outdoors";
            nextHighRiskIntervals += 1;
        }

        const riskDurationMinutes = Math.round((nextHighRiskIntervals * 10) / 60);
        const isIncreasing = previousDust !== null ? dust > previousDust : false;
        const trendText = previousDust === null
            ? "Waiting for another live reading to compare trend."
            : isIncreasing
                ? "↑ Increasing trend"
                : "↓ Decreasing trend";
        const healthTrendMessage = previousDust === null
            ? "Air quality insight will appear after the next update."
            : isIncreasing
                ? "Air quality is worsening"
                : "Air quality is improving";

        const predictedDust = Math.max(0, Math.round(dust + (isIncreasing ? 20 : -10)));

        applyValueAnimation(analyticsElements.avgAqi, avgAqi);
        applyValueAnimation(analyticsElements.dustExposure, dustExposure);
        applyValueAnimation(analyticsElements.riskDuration, `${riskDurationMinutes} min`);

        if (analyticsElements.healthAdvice) {
            analyticsElements.healthAdvice.textContent = advice;
            analyticsElements.healthAdvice.style.transition = "transform 0.25s ease, color 0.25s ease";
            analyticsElements.healthAdvice.style.transform = "scale(1.03)";
            analyticsElements.healthAdvice.style.color = riskLabel === "High" ? "#c74b4b" : riskLabel === "Moderate" ? "#c78a2f" : "#0f6a44";

            window.setTimeout(() => {
                analyticsElements.healthAdvice.style.transform = "scale(1)";
                analyticsElements.healthAdvice.style.color = "";
            }, 350);
        }

        if (analyticsElements.dustExposureTrend) {
            analyticsElements.dustExposureTrend.textContent = `${trendText} • Risk: ${riskLabel}`;
        }
        if (analyticsElements.predictionDustMessage) {
            analyticsElements.predictionDustMessage.textContent = `Expected dust level in next 2 hours: ${predictedDust}`;
        }
        if (analyticsElements.healthTrendMessage) {
            analyticsElements.healthTrendMessage.textContent = healthTrendMessage;
        }

        writeAnalyticsStorage({
            previousDust: dust,
            highRiskIntervals: nextHighRiskIntervals,
        });
    };

    const applyPersonalization = () => {
        const relevantMetrics = new Set();
        state.selectedAllergens.forEach((allergen) => {
            if (allergen === "Dust") {
                relevantMetrics.add("dust");
            }
            if (allergen === "Smoke / Air Pollution") {
                relevantMetrics.add("air_quality");
            }
            if (allergen === "Mold") {
                relevantMetrics.add("humidity");
            }
            if (allergen === "Pollen") {
                relevantMetrics.add("temperature");
            }
        });

        const metricOrder = metricCards.slice().sort((left, right) => {
            const leftPriority = relevantMetrics.has(left.dataset.metric) ? 0 : 1;
            const rightPriority = relevantMetrics.has(right.dataset.metric) ? 0 : 1;
            return leftPriority - rightPriority;
        });

        const grid = document.getElementById("liveMetricGrid");
        if (grid) {
            metricOrder.forEach((card) => grid.appendChild(card));
        }

        metricCards.forEach((card) => {
            if (relevantMetrics.has(card.dataset.metric)) {
                card.classList.add("is-alert");
                card.style.opacity = "1";
                card.style.transform = "translateY(-2px)";
            } else {
                card.classList.remove("is-alert");
                card.style.opacity = relevantMetrics.size ? "0.82" : "1";
                card.style.transform = "none";
            }
        });
    };

    const applyFilter = (filterValue) => {
        state.activeFilter = filterValue;

        filterButtons.forEach((button) => {
            button.classList.toggle("button-link-muted", button.dataset.filter !== filterValue);
        });

        metricCards.forEach((card) => {
            const shouldShow = filterValue === "all" || card.dataset.metric === filterValue;
            card.hidden = !shouldShow;
        });

        chartCards.forEach((card) => {
            const chartKey = card.dataset.chart;
            const shouldShow = filterValue === "all" || chartKey === filterValue;
            card.hidden = !shouldShow;
        });
    };

    const updateCardStyles = (data) => {
        const dustLevel = dustRiskLevel(Number(data.dust || 0));
        const aqiLevel = aqiRiskLevel(Number(data.air_quality || 0));

        const dustCard = document.querySelector('[data-metric="dust"]');
        const aqiCard = document.querySelector('[data-metric="air_quality"]');

        if (summaryElements.dustRiskChip) {
            summaryElements.dustRiskChip.className = `risk-chip ${dustLevel.chipClass}`;
            summaryElements.dustRiskChip.textContent = dustLevel.label;
        }
        if (summaryElements.aqiRiskChip) {
            summaryElements.aqiRiskChip.className = `aqi-chip ${aqiLevel.chipClass}`;
            summaryElements.aqiRiskChip.textContent = aqiLevel.label;
        }

        if (dustCard) {
            dustCard.style.background = dustLevel.cardColor;
            dustCard.style.borderColor = dustLevel.borderColor;
        }
        if (aqiCard) {
            aqiCard.style.background = aqiLevel.cardColor;
        }
        if (dustInsightText) {
            dustInsightText.textContent = dustLevel.insight;
        }
    };

    const updateLiveData = (data) => {
        ["temperature", "humidity", "dust", "air_quality"].forEach((metricKey) => {
            const element = valueElements[metricKey];
            if (!element) {
                return;
            }

            const nextValue = data[metricKey] ?? "--";
            applyValueAnimation(element, nextValue);
            state.previousValues[metricKey] = nextValue;
        });

        ["pollen_prediction", "smoke_prediction", "chemical_prediction"].forEach((metricKey) => {
            const element = valueElements[metricKey];
            if (!element) {
                return;
            }

            const percentKey = metricKey.replace("_prediction", "_percent");
            const explanationKey = metricKey.replace("_prediction", "_explanation");
            const predictionLabel = data[metricKey] || "--";
            const predictionPercent = data[percentKey];
            const nextValue = predictionLabel !== "--" && predictionPercent != null
                ? `${predictionLabel} (${predictionPercent}%)`
                : predictionLabel;
            applyValueAnimation(element, nextValue);
            applyPredictionTone(
                element,
                predictionNoteElements[metricKey],
                data[metricKey] || "",
                data[explanationKey] || ""
            );
        });

        updateCardStyles(data);
        updateAlertState(data);
        updateHealthAnalytics(data);
        if (state.activeLocationLabel && summaryElements.cityName) {
            summaryElements.cityName.textContent = state.activeLocationLabel;
        } else if (state.activeCoordinates && summaryElements.cityName) {
            summaryElements.cityName.textContent = `Lat ${Number(state.activeCoordinates.latitude).toFixed(2)}, Lon ${Number(state.activeCoordinates.longitude).toFixed(2)}`;
        } else if (data.city && summaryElements.cityName) {
            summaryElements.cityName.textContent = data.city;
        }
        state.latestData = data;
    };

    const buildChart = (canvasId, label, values, labels, color) => {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") {
            return null;
        }

        return new Chart(canvas, {
            type: "line",
            data: {
                labels,
                datasets: [
                    {
                        label,
                        data: values,
                        borderColor: color,
                        backgroundColor: `${color}22`,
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
                    legend: { display: false },
                },
                scales: {
                    x: {
                        ticks: { color: "#4b637a" },
                        grid: { color: "rgba(88, 116, 142, 0.12)" },
                    },
                    y: {
                        beginAtZero: true,
                        ticks: { color: "#4b637a" },
                        grid: { color: "rgba(88, 116, 142, 0.12)" },
                    },
                },
            },
        });
    };

    const updateCharts = (entries) => {
        const labels = entries.map((entry) => {
            const date = entry.fetched_at ? new Date(entry.fetched_at) : null;
            return date && !Number.isNaN(date.getTime())
                ? `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`
                : "--:--";
        });

        const datasets = {
            temperature: entries.map((entry) => Number(entry.temperature || 0)),
            dust: entries.map((entry) => Number(entry.dust || 0)),
            air_quality: entries.map((entry) => Number(entry.air_quality || 0)),
        };

        const chartConfig = [
            { key: "temperature", elementId: "temperatureTrendChart", label: "Temperature" },
            { key: "dust", elementId: "dustTrendChart", label: "Dust" },
            { key: "air_quality", elementId: "airQualityTrendChart", label: "Air Quality" },
        ];

        chartConfig.forEach((item) => {
            if (!state.charts[item.key]) {
                state.charts[item.key] = buildChart(
                    item.elementId,
                    item.label,
                    datasets[item.key],
                    labels,
                    chartPalette[item.key]
                );
            } else {
                state.charts[item.key].data.labels = labels;
                state.charts[item.key].data.datasets[0].data = datasets[item.key];
                state.charts[item.key].update();
            }
        });

        if (state.latestData) {
            updateSummary(state.latestData, entries);
        }
    };

    const fetchHistory = async () => {
        try {
            const response = await fetch("/api/sensor-data/history?limit=24", {
                headers: { Accept: "application/json" },
                cache: "no-store",
            });

            if (!response.ok) {
                throw new Error(`History request failed with status ${response.status}`);
            }

            const payload = await response.json();
            updateCharts(Array.isArray(payload.entries) ? payload.entries : []);
        } catch (error) {
            console.error("Failed to fetch sensor history:", error);
        }
    };

    const setLocationMessage = (message, tone = "default") => {
        if (!locationSearchMessage) {
            return;
        }

        locationSearchMessage.textContent = message;
        locationSearchMessage.style.color = tone === "error" ? "#c74b4b" : tone === "success" ? "#0f6a44" : "";
    };

    const buildSensorUrl = (coordinates) => {
        if (!coordinates || coordinates.latitude == null || coordinates.longitude == null) {
            return "/api/sensor-data";
        }

        const params = new URLSearchParams({
            lat: String(coordinates.latitude),
            lon: String(coordinates.longitude),
        });
        return `/api/sensor-data?${params.toString()}`;
    };

    const fetchLiveEnvironmentData = async (coordinates = null) => {
        try {
            const response = await fetch(buildSensorUrl(coordinates), {
                headers: { Accept: "application/json" },
                cache: "no-store",
            });

            if (!response.ok) {
                const errorPayload = await response.json().catch(() => ({}));
                throw new Error(errorPayload.message || `Sensor request failed with status ${response.status}`);
            }

            const data = await response.json();
            updateLiveData(data);
            if (coordinates && coordinates.latitude != null && coordinates.longitude != null) {
                state.activeCoordinates = coordinates;
                const locationLabel = state.activeLocationLabel || data.city || `Lat ${Number(coordinates.latitude).toFixed(2)}, Lon ${Number(coordinates.longitude).toFixed(2)}`;
                setLocationMessage(`Loaded environment data for ${locationLabel}.`, "success");
            }
        } catch (error) {
            console.error("Failed to fetch live environment data:", error);
            if (coordinates) {
                setLocationMessage(error.message || "Unable to fetch location-based data.", "error");
            }
        }
    };

    const geocodeArea = async (place) => {
        const response = await fetch(`/api/geocode?${new URLSearchParams({ place }).toString()}`, {
            headers: { Accept: "application/json" },
            cache: "no-store",
        });

        const payload = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(payload.message || "Area not found");
        }

        return payload;
    };

    const searchArea = async () => {
        const place = areaInput ? areaInput.value.trim() : "";
        if (!place) {
            setLocationMessage("Enter an area name to search.", "error");
            return;
        }

        if (searchAreaBtn) {
            searchAreaBtn.disabled = true;
            searchAreaBtn.textContent = "Fetching data...";
        }
        setLocationMessage("Fetching data...");

        try {
            const result = await geocodeArea(place);
            const coordinates = {
                latitude: result.lat,
                longitude: result.lon,
            };
            state.activeLocationLabel = result.name || place;
            if (summaryElements.cityName) {
                summaryElements.cityName.textContent = state.activeLocationLabel;
            }
            await fetchLiveEnvironmentData(coordinates);
        } catch (error) {
            console.error("Failed to search area:", error);
            setLocationMessage(error.message || "Area not found", "error");
        } finally {
            if (searchAreaBtn) {
                searchAreaBtn.disabled = false;
                searchAreaBtn.textContent = "Search Area";
            }
        }
    };

    const updateLocation = async (coords) => {
        try {
            const response = await fetch("/api/location-context", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Accept: "application/json",
                },
                body: JSON.stringify(coords),
            });

            if (!response.ok) {
                throw new Error(`Location request failed with status ${response.status}`);
            }

            const payload = await response.json();
            if (summaryElements.cityName) {
                summaryElements.cityName.textContent = `Lat ${coords.latitude.toFixed(2)}, Lon ${coords.longitude.toFixed(2)}`;
            }
        } catch (error) {
            console.error("Failed to resolve location:", error);
            if (summaryElements.cityName) {
                summaryElements.cityName.textContent = `Lat ${coords.latitude.toFixed(2)}, Lon ${coords.longitude.toFixed(2)}`;
            }
        }
    };

    const useCurrentLocation = () => {
        if (!navigator.geolocation) {
            if (summaryElements.cityName) {
                summaryElements.cityName.textContent = "Location unsupported";
            }
            setLocationMessage("Geolocation is not supported on this device.", "error");
            return;
        }

        if (useLocationBtn) {
            useLocationBtn.disabled = true;
            useLocationBtn.textContent = "Fetching data...";
        }
        setLocationMessage("Fetching data for your current location...");

        navigator.geolocation.getCurrentPosition(
            (position) => {
                const coordinates = {
                    latitude: position.coords.latitude,
                    longitude: position.coords.longitude,
                };
                state.activeLocationLabel = `Lat ${coordinates.latitude.toFixed(2)}, Lon ${coordinates.longitude.toFixed(2)}`;

                if (summaryElements.cityName) {
                    summaryElements.cityName.textContent = state.activeLocationLabel;
                }

                updateLocation(coordinates);
                fetchLiveEnvironmentData(coordinates);

                if (useLocationBtn) {
                    useLocationBtn.disabled = false;
                    useLocationBtn.textContent = "Use My Location";
                }
            },
            () => {
                setLocationMessage("Location access denied", "error");
                if (summaryElements.cityName) {
                    summaryElements.cityName.textContent = "Location unavailable";
                }
                if (useLocationBtn) {
                    useLocationBtn.disabled = false;
                    useLocationBtn.textContent = "Use My Location";
                }
            },
            {
                enableHighAccuracy: false,
                timeout: 8000,
                maximumAge: 600000,
            }
        );
    };

    filterButtons.forEach((button) => {
        button.addEventListener("click", () => applyFilter(button.dataset.filter || "all"));
    });

    if (searchAreaBtn) {
        searchAreaBtn.addEventListener("click", searchArea);
    }

    if (areaInput) {
        areaInput.addEventListener("keydown", (event) => {
            if (event.key === "Enter") {
                event.preventDefault();
                searchArea();
            }
        });
    }

    if (useLocationBtn) {
        useLocationBtn.addEventListener("click", useCurrentLocation);
    }

    applyPersonalization();
    applyFilter("all");
    fetchLiveEnvironmentData();
    fetchHistory();

    window.setInterval(() => fetchLiveEnvironmentData(state.activeCoordinates), 10000);
    window.setInterval(fetchHistory, 30000);
});
