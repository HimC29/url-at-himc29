import { useEffect } from "react";

// Caretaker note: this page deliberately reuses the home page's shell
// (same header/footer and design tokens from index.css) so the two pages
// read as one site. There is no router: main.jsx renders this component
// when the path is /privacy, and Flask serves index.html for that path.

// Link style used throughout the policy text.
const LINK_CLASS = "text-brass underline-offset-4 hover:underline";

// One policy section: heading + body, consistent spacing and type scale.
function Section({ title, children }) {
    return (
        <section className="mt-10">
            <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
            <div className="mt-3 space-y-4 leading-7 text-stone-300">
                {children}
            </div>
        </section>
    );
}

export default function Privacy() {
    useEffect(() => {
        document.title = "Privacy Policy — url@himc29";
    }, []);

    return (
        <div className="flex min-h-screen flex-col bg-ink text-stone-200">
            <header className="px-4 py-4 sm:px-6">
                <a href="/" className="font-mono text-sm text-stone-400">
                    url<span className="text-brass">@</span>himc29
                </a>
            </header>

            <main className="flex-1 px-4 pb-16 pt-10 sm:px-6">
                <article className="mx-auto w-full max-w-2xl">
                    <p>
                        <a href="/" className={`${LINK_CLASS} text-sm`}>
                            ← Shorten a URL
                        </a>
                    </p>

                    <h1 className="mt-6 text-3xl font-bold tracking-tight">
                        Privacy Policy
                    </h1>
                    <p className="mt-3 font-mono text-sm text-stone-400">
                        Last updated:{" "}
                        <time dateTime="2026-12-13">December 13, 2026</time>
                    </p>

                    <Section title="What this service does">
                        <p>
                            url@himc29 shortens links. You paste a long URL and
                            receive a short one. No account is needed.
                        </p>
                    </Section>

                    <Section title="What we store">
                        <p>
                            When you shorten a link, we store the URL you
                            submit, the short code created for it, the creation
                            time, and an expiry time 30 days later. Anyone with
                            a short link can be redirected to the URL behind it
                            — and anyone who adds a{" "}
                            <code className="font-mono text-stone-200">+</code>{" "}
                            to the code can preview the destination — so please
                            don't submit links that contain private information.
                            We don't collect click analytics. After 30 days a
                            link stops redirecting, and its record is deleted
                            when a new link is created.
                        </p>
                    </Section>

                    <Section title="IP addresses and rate limiting">
                        <p>
                            To prevent abuse, we limit link creation to 20 links
                            per hour from one IP address. When you create a
                            link, your IP address and a creation count are
                            stored in our database. A nightly cleanup deletes
                            those records once they are more than about a day
                            old, so they are normally gone within a day or two
                            of your last link creation. Nightly database backups
                            are kept for up to 7 days, so a copy of a record may
                            remain in a backup for a short time longer.
                        </p>
                    </Section>

                    <Section title="Bot protection, Cloudflare, and fonts">
                        <p>
                            This site uses Cloudflare Turnstile to protect
                            against bots. Turnstile is subject to Cloudflare's{" "}
                            <a
                                href="https://www.cloudflare.com/turnstile-privacy-policy/"
                                className={LINK_CLASS}
                            >
                                Turnstile Privacy Addendum
                            </a>
                            . Traffic to this site also passes through
                            Cloudflare, which may process request data such as
                            IP addresses, and may provide aggregated visit and
                            performance analytics for this site, under its own{" "}
                            <a
                                href="https://www.cloudflare.com/privacypolicy/"
                                className={LINK_CLASS}
                            >
                                privacy policy
                            </a>
                            . The site's fonts are loaded from Google Fonts, so
                            Google receives your IP address and browser
                            information when your browser requests them, under{" "}
                            <a
                                href="https://policies.google.com/privacy"
                                className={LINK_CLASS}
                            >
                                Google's privacy policy
                            </a>
                            .
                        </p>
                        <p>
                            Our server and tunnel logs, kept on the server, may
                            record IP addresses, requested paths, times, and
                            browser information for security and
                            troubleshooting. We don't use those logs for click
                            analytics.
                        </p>
                    </Section>

                    <Section title="Blocked and removed links">
                        <p>
                            We may block certain domains and remove links that
                            are used for abuse, malware, or scams.
                        </p>
                    </Section>

                    <Section title="What we don't do">
                        <p>
                            We don't sell your data, show ads, or set tracking
                            or advertising cookies ourselves. Services above
                            (such as Cloudflare) may set cookies that are
                            necessary for security and bot protection.
                        </p>
                    </Section>

                    <Section title="Removing a link">
                        <p>
                            To request removal of a short link, contact{" "}
                            <a
                                href="mailto:hello@himc29.dev"
                                className={LINK_CLASS}
                            >
                                hello@himc29.dev
                            </a>
                            .
                        </p>
                    </Section>

                    <Section title="Contact">
                        <p>
                            Questions about this policy:{" "}
                            <a
                                href="mailto:hello@himc29.dev"
                                className={LINK_CLASS}
                            >
                                hello@himc29.dev
                            </a>
                            .
                        </p>
                    </Section>
                </article>
            </main>

            <footer className="px-4 py-6 text-center text-sm text-stone-400">
                <p>
                    Made by Him C.{" "}
                    <a
                        href="https://himc29.dev"
                        className="text-brass hover:underline"
                    >
                        himc29.dev
                    </a>
                </p>
            </footer>
        </div>
    );
}
