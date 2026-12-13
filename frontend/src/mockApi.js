/*
 * DEV-ONLY mock of POST /api/links — never shipped to production.
 *
 * This module is loaded only from inside `if (import.meta.env.DEV)` in
 * App.jsx, via a dynamic import() inside the async submit handler.
 * Vite removes that branch from the production build, so this file's
 * code must not appear in frontend/dist. (Verified by grepping dist
 * for MOCK_ONLY_SENTINEL after `npm run build`.)
 *
 * Choosing a scenario (easiest first):
 *   1. URL query:  /?mock=success | invalid | network | server-error
 *      Add &mock=off (or mock=none) to bypass the mock entirely and use
 *      the real request (dev proxy -> Flask backend).
 *   2. Default:    VITE_MOCK_API in frontend/.env.local (see .env.example).
 *      The query parameter always wins over this setting.
 *   When Flask is ready: set VITE_MOCK_API=off (or delete .env.local) —
 *   nothing else needs to change.
 */

// Unique string that exists ONLY in this mock module. The production
// check greps frontend/dist for this sentinel; it must never be found.
export const MOCK_ONLY_SENTINEL = "himc29-mock-only-never-ship-7f3a";

const VALID_SCENARIOS = ["success", "invalid", "network", "server-error"];
const OFF_VALUES = ["", "off", "none"];

// Work out which scenario is active, or null for "use the real API".
export function getMockScenario() {
    // 1) ?mock=... in the page URL wins, so you can switch without a
    //    server restart — just edit the URL and reload/resubmit.
    const fromQuery = new URLSearchParams(window.location.search)
        .get("mock")
        ?.trim()
        .toLowerCase();

    // 2) Otherwise fall back to VITE_MOCK_API from .env.local.
    const raw = fromQuery ?? import.meta.env.VITE_MOCK_API ?? "";
    const scenario = String(raw).trim().toLowerCase();

    // Unknown values are treated as "off" rather than crashing the page.
    if (OFF_VALUES.includes(scenario) || !VALID_SCENARIOS.includes(scenario)) {
        return null;
    }
    return scenario;
}

/*
 * Pretend to be fetch("/api/links", ...) for the active scenario.
 * Returns a real Response object, so App.jsx cannot tell the difference
 * from a real network response. Returns null when the mock is off —
 * the caller then makes the real request.
 */
export async function mockFetch() {
    const scenario = getMockScenario();
    if (!scenario) return null;

    const jsonResponse = (status, body) =>
        new Response(JSON.stringify(body), {
            status,
            headers: { "Content-Type": "application/json" },
        });

    switch (scenario) {
        // Mirrors the success example in docs/API.md.
        case "success":
            return jsonResponse(200, {
                code: "aB3xYz",
                shortUrl: "https://url.himc29.dev/aB3xYz",
            });

        // Mirrors the error example in docs/API.md.
        // (API.md shows no status code; 400 is the conventional choice —
        //  the frontend only reads "message", so Flask may use another.)
        case "invalid":
            return jsonResponse(400, {
                error: "invalid_url",
                message: "Please enter a valid URL",
            });

        // Simulated network failure: no response at all, which is what a
        // real fetch() throw looks like in App.jsx's catch block.
        case "network":
            throw new TypeError("Failed to fetch");

        // Simulated server error with NO body at all (empty response), so
        // App.jsx must fall back to its generic message + Technical details.
        case "server-error":
            return new Response(null, {
                status: 500,
                statusText: "Internal Server Error",
            });

        default:
            return null;
    }
}
