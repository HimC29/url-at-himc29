import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Where Vite sends API requests during LOCAL development only.
// The built app always calls the relative "/api/links", so Flask can
// serve the built files from the same origin in production.
// To use a different backend port, change this one line.
const API_PROXY_TARGET = "http://localhost:5000";

// https://vite.dev/config/
export default defineConfig({
    // No "base" option: the site is built to be served from the root ("/").
    plugins: [react(), tailwindcss()],
    server: {
        proxy: {
            "/api": {
                target: API_PROXY_TARGET,
                changeOrigin: true,
            },
        },
    },
});
