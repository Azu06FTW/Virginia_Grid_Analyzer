import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  base: '/Virginia_Grid_Analyzer/', // The repository name, as GitHub Pages needs
  plugins: [react()],
})
