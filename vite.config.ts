import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { viteSingleFile } from 'vite-plugin-singlefile'

const target = 'http://127.0.0.1:8766'
export default defineConfig({
  plugins: [vue(), viteSingleFile()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '^/(state|preview|download|company|build|roles)([/?]|$)': {
        target,
        changeOrigin: true,
        configure(proxy) {
          proxy.on('proxyReq', (out, req) => {
            if (req.headers.origin === 'http://127.0.0.1:5173') out.setHeader('Origin', target)
          })
        },
      },
    },
  },
})
