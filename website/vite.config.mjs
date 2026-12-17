import { createEnquiryMiddleware } from './server/enquiries.mjs';
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { createMarketingDevMiddleware } from './scripts/dev-pages.mjs';

export default defineConfig({
  build: {
    outDir: "dist/client",
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('/node_modules/')) return 'vendor';
        },
      },
    },
  },
  optimizeDeps: {
    include: ["react", "react-dom/client"],
  },
  server: {
    host: "127.0.0.1",
    allowedHosts: ["terminal.local"],
    warmup: {
      clientFiles: ["./src/main.jsx"],
    },
  },
  plugins: [react(), { name: "jakh-enquiries", configureServer(server) { server.middlewares.use(createEnquiryMiddleware()); server.middlewares.use(createMarketingDevMiddleware(server)); } }],
});
