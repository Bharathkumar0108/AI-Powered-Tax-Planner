/* Tax Saving Assistant - Firebase Web SDK Initialization (ES Modules via Google CDN)
 * Privacy: Initializes Firebase App & Analytics only when configured; never sends
 * financial figures, tax records, or PII to Firebase Analytics.
 */

import { initializeApp } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-app.js";
import { getAnalytics, isSupported } from "https://www.gstatic.com/firebasejs/13.5.1/firebase-analytics.js";

const configEl = document.getElementById("firebaseConfigData");

if (configEl) {
    try {
        const firebaseConfig = JSON.parse(configEl.textContent);
        if (firebaseConfig && firebaseConfig.apiKey && firebaseConfig.projectId) {
            const firebaseApp = initializeApp(firebaseConfig);
            window.firebaseApp = firebaseApp;

            if (firebaseConfig.measurementId) {
                isSupported()
                    .then((supported) => {
                        if (supported) {
                            window.firebaseAnalytics = getAnalytics(firebaseApp);
                        }
                    })
                    .catch(() => {
                        // Analytics blocked or unavailable; keep core app unaffected.
                    });
            }
        }
    } catch {
        // Invalid config JSON; do not break core application UI.
    }
}
