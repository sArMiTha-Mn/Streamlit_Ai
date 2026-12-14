import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// React runs on port 5173. It calls the FastAPI backend (port 8000) directly.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, host: true },
});
