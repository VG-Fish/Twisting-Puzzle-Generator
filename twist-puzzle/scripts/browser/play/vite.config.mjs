import { ROOT, work } from "../../workdir.mjs";
export default { root: `${ROOT}/web`, cacheDir: work("play/cache-") + process.env.PORT, server: { host: "127.0.0.1", port: +process.env.PORT, strictPort: true, proxy: { "/api": "http://127.0.0.1:" + process.env.API } } };
