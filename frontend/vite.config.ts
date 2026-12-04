import basicSsl from '@vitejs/plugin-basic-ssl'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    // P30: HTTPS with a self-signed certificate, so a phone on the local network can open the camera (/dispositivo)
    basicSsl(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Libélula',
        short_name: 'Libélula',
        description: 'Apoio à inspeção de obras por visão computacional',
        lang: 'pt-BR',
        theme_color: '#17858e',
        background_color: '#ffffff',
        display: 'standalone',
        icons: [{ src: 'icon.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'any' }],
      },
    }),
  ],
  // In development the API runs on :8000; /api goes there, so the PWA needs no CORS
  server: { host: true, proxy: { '/api': 'http://localhost:8000' } },
})
