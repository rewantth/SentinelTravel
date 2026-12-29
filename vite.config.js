import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Enables the React plugin (Fast Refresh and the automatic JSX runtime) that the
// project depended on but never configured.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
  },
  preview: {
    host: "0.0.0.0",
    port: 4173,
  },
});
