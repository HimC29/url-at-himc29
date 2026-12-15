import { useEffect, useRef, useState } from "react";

// Caretaker note for whoever reads this file next:
// This is intentionally one small component with plain useState — no
// router, no state library, no helpers hidden in other files. Everything
// the user sees lives here so you can follow a submit from click to result.

// Shown when the input is empty/whitespace. Matches the message the API
// sends for invalid URLs in docs/API.md, reused locally so we can reject
// an empty submit instantly without a pointless request.
const EMPTY_ERROR_MESSAGE = "Please enter a valid URL";

// Shown when a request fails WITHOUT a usable API message (network down,
// server error with no body, …). Deliberately short; the fix is implied:
// check the connection / try again.
const GENERIC_ERROR_MESSAGE = "Couldn't shorten that link. Please try again.";

// How long the Copy button keeps saying "Copied" before reverting.
const COPIED_FEEDBACK_MS = 2000;

// Cloudflare Turnstile site key (build-time env, see frontend/.env.example).
// Empty = no captcha widget; the backend only requires a token when its
// TURNSTILE_SECRET_KEY is set, so the two must be configured together.
const TURNSTILE_SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY || "";

export default function App() {
    // --- State -----------------------------------------------------------
    // The text currently in the long-URL input.
    const [url, setUrl] = useState("");

    // True between clicking Shorten and the response coming back.
    // Disables the button so one submit can't fire twice.
    const [isSubmitting, setIsSubmitting] = useState(false);

    // The short link to display, or null when there is no result.
    const [shortUrl, setShortUrl] = useState(null);

    // Current error to show under the input, or null.
    // Shape: { message: string, technical: null | { status, name } }
    // "technical" is only filled in for the generic fallback (see below).
    const [error, setError] = useState(null);

    // Copy-button feedback: true briefly after a successful copy…
    const [copied, setCopied] = useState(false);
    // …and true (persistently) when copying failed and the user must
    // copy manually. The note disappears when the input is edited,
    // a new submit happens, or a copy later succeeds.
    const [copyFailed, setCopyFailed] = useState(false);

    // Text fed into a visually-hidden aria-live region so screen readers
    // announce outcomes ("Short link ready…", "Link copied", errors).
    const [announcement, setAnnouncement] = useState("");

    // Handles we need across renders:
    // - the <a> element, so a failed copy can auto-select its text;
    // - the "Copied" revert timer, so we can cancel/reset it cleanly.
    const resultLinkRef = useRef(null);
    const copiedTimerRef = useRef(null);

    // Cancel any pending timer if the component ever unmounts.
    useEffect(() => {
        return () => window.clearTimeout(copiedTimerRef.current);
    }, []);

    // Load the Turnstile API script once, only when a site key is set.
    useEffect(() => {
        if (
            !TURNSTILE_SITE_KEY ||
            document.querySelector("script[data-turnstile-api]")
        ) {
            return;
        }
        const script = document.createElement("script");
        script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js";
        script.async = true;
        script.defer = true;
        script.dataset.turnstileApi = "";
        document.head.appendChild(script);
    }, []);

    // Small helper: cancel the "Copied" revert timer if one is running.
    function clearCopiedTimer() {
        window.clearTimeout(copiedTimerRef.current);
        copiedTimerRef.current = null;
    }

    // Show the generic fallback error, with "Technical details" data.
    // statusText/name come from the failed response/fetch error ONLY —
    // the response body is never shown to the user.
    function showGenericError(status, name) {
        setError({
            message: GENERIC_ERROR_MESSAGE,
            technical: {
                status,
                name: name || "Unknown error",
            },
        });
        setAnnouncement(`Error: ${GENERIC_ERROR_MESSAGE}`);
    }

    // --- Typing in the input ----------------------------------------------
    // Editing clears the error and any previous result/copy state, so a
    // stale short link can never be mistaken for the new URL's result.
    function handleUrlChange(event) {
        setUrl(event.target.value);
        setError(null);
        setShortUrl(null);
        setCopied(false);
        setCopyFailed(false);
        clearCopiedTimer();
    }

    // --- Submitting the form (button click or Enter) -----------------------
    async function handleSubmit(event) {
        // This is a <form onSubmit>, so Enter submits too — no extra work.
        event.preventDefault();

        // The button is disabled while submitting; this guard is a second
        // line of defence against double submits.
        if (isSubmitting) return;

        // Trim surrounding whitespace/newlines people often paste by accident.
        const trimmedUrl = url.trim();

        // Fresh attempt: clear the previous outcome first.
        setError(null);
        setShortUrl(null);
        setCopied(false);
        setCopyFailed(false);
        clearCopiedTimer();

        // Empty input: local check, no request made (see top of file).
        if (!trimmedUrl) {
            setError({ message: EMPTY_ERROR_MESSAGE, technical: null });
            setAnnouncement(`Error: ${EMPTY_ERROR_MESSAGE}`);
            return;
        }

        setIsSubmitting(true);
        setAnnouncement("");

        try {
            // Get a Response — from the dev-only mock when active, else the
            // real API. The mock is imported HERE, inside this async handler
            // and behind import.meta.env.DEV, so Vite strips it completely
            // from the production build (no top-level await, no mock code
            // in dist). See src/mockApi.js for how to switch scenarios.
            let response = null;
            if (import.meta.env.DEV) {
                const { mockFetch } = await import("./mockApi.js");
                response = await mockFetch(); // null when the mock is off
            }

            // Real request: relative URL, so whichever origin serves this
            // page (Flask in production, the Vite dev proxy locally) is used.
            // turnstileToken is undefined (and dropped by JSON.stringify)
            // when no site key is configured.
            if (!response) {
                const turnstileToken = TURNSTILE_SITE_KEY
                    ? window.turnstile?.getResponse() || undefined
                    : undefined;
                response = await fetch("/api/links", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ url: trimmedUrl, turnstileToken }),
                });
            }

            if (response.ok) {
                // Success per docs/API.md: { code, shortUrl }.
                // .catch(...) because a 200 with a non-JSON body should fall
                // through to the generic error instead of throwing.
                const data = await response.json().catch(() => null);

                if (
                    data &&
                    typeof data.shortUrl === "string" &&
                    data.shortUrl
                ) {
                    setShortUrl(data.shortUrl);
                    setAnnouncement(`Short link ready: ${data.shortUrl}`);
                } else {
                    // 200 but nothing usable — treat like any other failure,
                    // showing status + a short explanation, never the body.
                    showGenericError(
                        `HTTP ${response.status}`,
                        "Unexpected response",
                    );
                }
                return;
            }

            // Non-OK response: prefer the API's own message (docs/API.md:
            // { error, message }). Only the message is read — the rest of
            // the body is deliberately ignored and never displayed.
            const data = await response.json().catch(() => null);

            if (data && typeof data.message === "string" && data.message) {
                setError({ message: data.message, technical: null });
                setAnnouncement(`Error: ${data.message}`);
            } else {
                // No usable message (e.g. empty/plain-text 500 body):
                // generic fallback + Technical details (status + short name).
                showGenericError(
                    `HTTP ${response.status}`,
                    response.statusText || "No response body",
                );
            }
        } catch (fetchError) {
            // fetch() itself threw: no connection, DNS failure, server
            // unreachable, … (the mock's "network" scenario lands here too).
            // err.message is a short name like "Failed to fetch" — safe to
            // show in Technical details; there is no response/body at all.
            showGenericError(
                "Network error",
                fetchError instanceof Error
                    ? fetchError.message
                    : "Failed to fetch",
            );
        } finally {
            // Tokens are single-use: reset the widget for the next attempt.
            window.turnstile?.reset?.();
            setIsSubmitting(false);
        }
    }

    // --- Copy button ---------------------------------------------------------
    async function handleCopy() {
        if (!shortUrl) return;

        try {
            // navigator.clipboard can be missing (older/insecure contexts)
            // or reject (permission denied) — both land in the catch below.
            if (!navigator.clipboard?.writeText) {
                throw new Error("Clipboard unavailable");
            }
            await navigator.clipboard.writeText(shortUrl);

            setCopyFailed(false);
            setCopied(true);
            setAnnouncement("Link copied");

            // Revert "Copied" back to "Copy" after a couple of seconds.
            clearCopiedTimer();
            copiedTimerRef.current = window.setTimeout(() => {
                setCopied(false);
                copiedTimerRef.current = null;
            }, COPIED_FEEDBACK_MS);
        } catch {
            // Copy failed: select the link text so the user can finish with
            // Ctrl/Cmd+C, and say so plainly instead of failing silently.
            setCopied(false);
            setCopyFailed(true);
            setAnnouncement(
                "Copy didn't work — select the link and copy manually.",
            );

            const linkEl = resultLinkRef.current;
            if (linkEl) {
                const range = document.createRange();
                range.selectNodeContents(linkEl);
                const selection = window.getSelection();
                selection?.removeAllRanges();
                selection?.addRange(range);
            }
        }
    }

    // --- Page ---------------------------------------------------------------
    return (
        <div className="flex h-dvh flex-col overflow-hidden overscroll-none bg-ink text-stone-200">
            {/* Header: the name, terminal-style. Monospace is reserved for
          this, the input, and the short link — everything else is sans. */}
            <header className="shrink-0 px-4 py-4 sm:px-6">
                <a href="/" className="font-mono text-sm text-stone-400">
                    url<span className="text-brass">@</span>himc29
                </a>
            </header>

            {/*
        Main: one horizontally centred column, anchored to the TOP of
        the remaining space at roughly a third of the viewport height
        (24vh of top padding on sm+ screens, on top of the header).
        Top-anchoring is deliberate: when the result panel appears below
        the form the block grows downwards instead of shifting up to
        stay centred. On mobile the top padding is small (pt-8) so the
        whole column fits one screen.

        The root is h-dvh + overflow-hidden, so the page itself never
        scrolls and the header/footer are always on screen together
        (h-dvh tracks the visible viewport, unlike 100vh which extends
        behind mobile browser chrome). flex-1 + min-h-0 + overflow-y-auto
        on <main> is the safety valve: only if the content ever grows
        taller than the screen (result panel, error, Turnstile, short
        landscape phones) does the middle scroll internally instead of
        pushing the footer off-screen or clipping the result.
      */}
            <main className="flex min-h-0 flex-1 justify-center overflow-y-auto overscroll-contain px-4 pb-6 pt-8 sm:pb-12 sm:pt-[24vh]">
                <div className="w-full max-w-xl self-start">
                    <h1 className="text-3xl font-bold tracking-tight">
                        Shorten a URL
                    </h1>
                    <p className="mt-3 text-stone-300">
                        Paste a long link to get a short one.
                    </p>

                    <form className="mt-8" onSubmit={handleSubmit} noValidate>
                        {/* A real, visible label — the placeholder is only an example. */}
                        <label
                            htmlFor="long-url"
                            className="mb-2 block text-sm font-medium"
                        >
                            Long URL
                        </label>

                        {/* Input grows; button sits beside it. On mobile they stack. */}
                        <div className="flex flex-col gap-3 sm:flex-row">
                            <input
                                id="long-url"
                                name="url"
                                type="text"
                                inputMode="url"
                                autoComplete="off"
                                spellCheck={false}
                                placeholder="https://example.com/a-very-long-url"
                                value={url}
                                onChange={handleUrlChange}
                                aria-invalid={error ? true : undefined}
                                aria-describedby={
                                    error ? "url-error" : undefined
                                }
                                className={`min-w-0 flex-1 rounded-lg border bg-panel px-4 py-3 font-mono text-stone-200 placeholder:text-stone-400 ${
                                    error ? "border-error" : "border-stone-700"
                                }`}
                            />
                            <button
                                type="submit"
                                disabled={isSubmitting}
                                className="shrink-0 rounded-lg bg-brass px-5 py-3 font-medium text-ink hover:bg-brass/90 disabled:cursor-not-allowed disabled:opacity-60"
                            >
                                {isSubmitting ? "Shortening…" : "Shorten"}
                            </button>
                        </div>

                        {TURNSTILE_SITE_KEY && (
                            <div
                                className="cf-turnstile mt-4"
                                data-sitekey={TURNSTILE_SITE_KEY}
                                data-theme="dark"
                            />
                        )}

                        {/*
              Error: inline under the input it belongs to, prefixed with
              "Error:" so it never relies on colour alone. The input
              points here via aria-describedby (set above).
            */}
                        {error && (
                            <div
                                id="url-error"
                                className="mt-3 text-sm text-error"
                            >
                                <p>Error: {error.message}</p>
                                {error.technical && (
                                    <details className="mt-2">
                                        <summary className="cursor-pointer text-stone-400 hover:text-stone-200">
                                            Technical details
                                        </summary>
                                        <p className="mt-1 text-stone-400">
                                            Status: {error.technical.status}
                                        </p>
                                        <p className="text-stone-400">
                                            Error: {error.technical.name}
                                        </p>
                                    </details>
                                )}
                            </div>
                        )}
                    </form>

                    {/* Success: result panel below the form. Editing the input
              above removes this (see handleUrlChange). */}
                    {shortUrl && (
                        <section
                            aria-label="Your short link"
                            className="mt-6 rounded-lg border border-stone-700 bg-panel p-4"
                        >
                            <p className="text-sm text-stone-400">
                                Your short link:
                            </p>
                            <div className="mt-2 flex flex-col gap-3 sm:flex-row sm:items-center">
                                {/* The link text IS the URL, so it makes sense on its own. */}
                                <a
                                    ref={resultLinkRef}
                                    href={shortUrl}
                                    className="min-w-0 flex-1 break-all font-mono text-brass hover:underline"
                                >
                                    {shortUrl}
                                </a>
                                <button
                                    type="button"
                                    onClick={handleCopy}
                                    className="shrink-0 rounded-lg border border-stone-600 px-4 py-2 font-medium text-stone-200 hover:border-brass hover:text-brass"
                                >
                                    {copied ? "Copied" : "Copy"}
                                </button>
                            </div>

                            {copyFailed && (
                                <p className="mt-3 text-sm text-stone-300">
                                    {
                                        "Copy didn't work — select the link and copy manually."
                                    }
                                </p>
                            )}
                        </section>
                    )}

                    {/* Screen-reader announcements for async outcomes.
              Visually hidden; focus is deliberately never moved. */}
                    <div role="status" aria-live="polite" className="sr-only">
                        {announcement}
                    </div>
                </div>
            </main>

            <footer className="shrink-0 px-4 py-4 text-center text-sm text-stone-400 sm:py-6">
                <p>
                    Made by Him C.{" "}
                    <a
                        href="https://himc29.dev"
                        className="text-brass hover:underline"
                    >
                        himc29.dev
                    </a>{" "}
                    ·{" "}
                    <a href="/privacy" className="text-brass hover:underline">
                        Privacy Policy
                    </a>
                </p>
            </footer>
        </div>
    );
}
