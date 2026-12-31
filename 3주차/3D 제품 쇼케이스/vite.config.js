import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  // three.js가 든 3D 청크는 따로 늦게 불러오므로 경고 기준만 올립니다.
  build: { chunkSizeWarningLimit: 1200, rolldownOptions: { input: ['index.html', 'cube.html'] } },
});
