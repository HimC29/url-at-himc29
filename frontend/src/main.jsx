import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.jsx";
import Privacy from "./Privacy.jsx";

// No router (see App.jsx): /privacy renders the policy page, everything
// else renders the shortener. Flask serves index.html for both paths.
const pathname = window.location.pathname.replace(/\/$/, "") || "/";
const Page = pathname === "/privacy" ? Privacy : App;

createRoot(document.getElementById("root")).render(
    <StrictMode>
        <Page />
    </StrictMode>,
);
