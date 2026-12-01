import { defineConfig } from 'vite';
import { readFileSync } from 'node:fs';

const researchGuide = () => readFileSync(new URL('../RESEARCH.md', import.meta.url), 'utf8');

export default defineConfig({
  plugins: [{
    name: 'lajur-research-guide',
    configureServer(server) {
      server.middlewares.use('/RESEARCH.md', (_request, response) => {
        response.setHeader('Content-Type', 'text/plain; charset=utf-8');
        response.end(researchGuide());
      });
    },
    generateBundle() {
      this.emitFile({ type: 'asset', fileName: 'RESEARCH.md', source: researchGuide() });
    },
  }],
  worker: { format: 'es' },
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
});
