import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

function localApiGuard(): Plugin {
  return {
    name: "virtual-ai-local-api-guard",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const pathname = (req.url ?? "/").split("?")[0];

        const isAdminApi =
          pathname === "/api/admin" ||
          pathname.startsWith("/api/admin/");

        const isAdminSessionApi =
          pathname === "/api/admin/session/login" ||
          pathname === "/api/admin/session/status" ||
          pathname === "/api/admin/session/logout";

        if (isAdminApi && !isAdminSessionApi && pathname !== "/api/admin/system/status") {
          res.statusCode = 403;
          res.setHeader("Content-Type", "application/json");
          res.end(JSON.stringify({
            error: "Admin API is not exposed by the frontend",
          }));
          return;
        }

        if (
          pathname === "/api" ||
          (
            pathname.startsWith("/api/") &&
            pathname !== "/api/health" &&
            pathname !== "/api/chat" &&
            pathname !== "/api/tts/synthesize" &&
            !isAdminSessionApi &&
            pathname !== "/api/admin/system/status"
          )
        ) {
          res.statusCode = 404;
          res.setHeader("Content-Type", "application/json");
          res.end(JSON.stringify({
            error: "API route not available",
          }));
          return;
        }

        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [localApiGuard(), react()],
  server: {
    host: "0.0.0.0",
    allowedHosts: ["host.docker.internal"],
    port: 5173,
    strictPort: true,
    proxy: {
      "^/api/admin/(session/(login|status|logout)|system/status)$": {
        target: "http://host.docker.internal:18089",
        changeOrigin: true,
      },
      "^/api/(health|chat)$": {
        target: "http://host.docker.internal:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "^/api/tts/synthesize$": {
        target: "http://host.docker.internal:18082",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});