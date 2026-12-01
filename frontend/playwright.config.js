import {defineConfig, devices} from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  use: {baseURL: 'http://127.0.0.1:5173', trace: 'on-first-retry'},
  webServer: [
    {command: 'npm run dev', url: 'http://127.0.0.1:5173', reuseExistingServer: true},
    {command: 'cd .. && .venv\\Scripts\\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000', url: 'http://127.0.0.1:8000/api/health', reuseExistingServer: true}
  ],
  projects: [{name: 'chromium', use: {...devices['Desktop Chrome']}}]
});
