/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// API paths served by FastAPI; in `npm run dev` they are proxied so no VITE_API_BASE_URL is needed.
// Frontend pages live under /user/ and /dev/, so these never collide with app routes.
const API_PREFIXES = ['/auth', '/annotation', '/kv-pairs', '/search', '/benchmark', '/hadith', '/admin', '/annotate', '/healthz']
const backend = process.env.VITE_BACKEND_URL ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(API_PREFIXES.map((prefix) => [prefix, { target: backend, changeOrigin: true }])),
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
})
