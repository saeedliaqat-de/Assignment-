import { defineConfig } from 'vite'

const backend = process.env.BACKEND_URL || 'http://127.0.0.1:8001'

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  server: {
    strictPort: true,
    proxy: {
      '/api': backend,
      '/ws': { target: backend, ws: true },
    },
  },
})
