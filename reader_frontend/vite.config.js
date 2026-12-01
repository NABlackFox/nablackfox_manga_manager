import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const backend = 'http://127.0.0.1:8765';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: backend,
        changeOrigin: true,
        configure: (proxy) => proxy.on('proxyReq', (proxyReq) => proxyReq.removeHeader('origin')),
      },
      '/img': { target: backend, changeOrigin: true, configure: (proxy) => proxy.on('proxyReq', (proxyReq) => proxyReq.removeHeader('origin')) },
      '/thumb': { target: backend, changeOrigin: true, configure: (proxy) => proxy.on('proxyReq', (proxyReq) => proxyReq.removeHeader('origin')) },
      '/pthumb': { target: backend, changeOrigin: true, configure: (proxy) => proxy.on('proxyReq', (proxyReq) => proxyReq.removeHeader('origin')) },
    },
  },
});
