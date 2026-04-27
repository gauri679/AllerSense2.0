document.addEventListener("DOMContentLoaded", () => {
    const forms = document.querySelectorAll("form");

    forms.forEach((form) => {
        form.addEventListener("submit", () => {
            const button = form.querySelector("button");
            if (button) {
                button.textContent = "Processing...";
            }
        });
    });

    const toastStack = document.getElementById("notificationToastStack");
    const activeAlerts = Array.isArray(window.allerSenseActiveAlerts) ? window.allerSenseActiveAlerts : [];

    if (toastStack && !activeAlerts.length) {
        window.sessionStorage.removeItem("allerSenseSeenAlertSignature");
    }

    if (toastStack && activeAlerts.length) {
        const currentSignature = JSON.stringify(
            activeAlerts.map((alert) => ({
                allergen: alert.allergen,
                level: alert.level,
                value: alert.value,
            }))
        );
        const previousSignature = window.sessionStorage.getItem("allerSenseSeenAlertSignature");

        if (previousSignature !== currentSignature) {
            activeAlerts.forEach((alert, index) => {
                window.setTimeout(() => {
                    const toast = document.createElement("article");
                    toast.className = `notification-toast notification-toast-${alert.level.toLowerCase()}`;
                    toast.innerHTML = `
                        <div class="notification-toast-icon">${alert.level === "High" ? "!" : "~"}</div>
                        <div class="notification-toast-copy">
                            <strong>${alert.allergen} ${alert.level} Alert</strong>
                            <p>${alert.metric_name} is at ${alert.value}. ${alert.recommendation}</p>
                        </div>
                        <button type="button" class="notification-toast-close" aria-label="Dismiss notification">&times;</button>
                    `;

                    const closeButton = toast.querySelector(".notification-toast-close");
                    closeButton.addEventListener("click", () => {
                        toast.classList.add("is-leaving");
                        window.setTimeout(() => toast.remove(), 180);
                    });

                    toastStack.appendChild(toast);

                    window.setTimeout(() => {
                        if (toast.isConnected) {
                            toast.classList.add("is-leaving");
                            window.setTimeout(() => toast.remove(), 180);
                        }
                    }, 6500 + index * 500);
                }, index * 250);
            });

            window.sessionStorage.setItem("allerSenseSeenAlertSignature", currentSignature);
        }
    }
});
