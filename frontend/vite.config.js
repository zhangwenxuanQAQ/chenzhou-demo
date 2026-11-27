import { defineConfig, loadConfigFromFile } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import fs from 'fs'

// 从 config.yaml 读取配置（简单解析）
function loadPlatformConfig() {
  const configPath = path.resolve(__dirname, '../config.yaml')
  const defaults = { frontendPort: 8300, backendPort: 8301 }
  try {
    const content = fs.readFileSync(configPath, 'utf-8')
    // 简单提取 frontend.port 和 backend.port
    const feMatch = content.match(/^frontend:\s*\n\s+port:\s*(\d+)/m)
    const beMatch = content.match(/^backend:\s*\n\s+host:.*\n\s+port:\s*(\d+)/m)
    return {
      frontendPort: feMatch ? parseInt(feMatch[1]) : defaults.frontendPort,
      backendPort: beMatch ? parseInt(beMatch[1]) : defaults.backendPort,
    }
  } catch {
    return defaults
  }
}

const { frontendPort, backendPort } = loadPlatformConfig()

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src')
    }
  },
  server: {
    host: '0.0.0.0',
    port: frontendPort,
    proxy: {
      '/api': {
        target: `http://localhost:${backendPort}`,
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist'
  }
})
