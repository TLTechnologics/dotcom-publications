import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      input: { index: 'index.html', publication: 'src/publication.ts' },
      output: { entryFileNames: chunk => chunk.name === 'publication' ? 'assets/publication.js' : 'assets/[name]-[hash].js' },
    },
  },
  preview: {
    proxy: Object.fromEntries(['/api', '/uploads', '^/books/[0-9]+/?$', '/sitemap.xml'].map(path => [path, process.env.PREVIEW_API_ORIGIN || 'http://127.0.0.1:8000'])),
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/uploads': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      }
    }
  }
})
