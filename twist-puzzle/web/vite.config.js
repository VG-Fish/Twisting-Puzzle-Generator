import { defineConfig } from "vite";

// `npm run dev` gives live reloading while working on the page. Start the Python server as well.
export default defineConfig({
  server: { host: "127.0.0.1", proxy: { "/api": "http://127.0.0.1:8000", "/experiments": "http://127.0.0.1:8000" } },
  build: { chunkSizeWarningLimit: 1200, rolldownOptions: { input: ["index.html", "play/index.html"] } },
});
