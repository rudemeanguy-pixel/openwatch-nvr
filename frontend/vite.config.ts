import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const staticViewer = process.env.VITE_VIEWER === 'static'

export default defineConfig({
  base: staticViewer ? './' : '/',
  plugins: [react(), tailwindcss()],
  define: {
    'import.meta.env.VITE_VIEWER': JSON.stringify(staticViewer ? 'static' : 'hosted'),
  },
  build: {
    outDir: staticViewer ? 'dist-static' : 'dist',
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8787',
    },
  },
})
