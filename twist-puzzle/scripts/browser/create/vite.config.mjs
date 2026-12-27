import { ROOT, work } from "../../workdir.mjs";
export default { root: `${ROOT}/web`, cacheDir: work("create/vite-cache"),
  server: { host: "127.0.0.1", port: 5241, strictPort: true, hmr: false, proxy: { "/api": "http://127.0.0.1:8941" } },
  plugins: [{ name: "pages", configureServer(server) { server.middlewares.use((req, _, next) => { if (req.url === "/" || req.url.startsWith("/?")) req.url = "/create/index.html"; next(); }); } }] };
