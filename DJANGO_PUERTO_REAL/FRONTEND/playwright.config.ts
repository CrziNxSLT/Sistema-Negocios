import { defineConfig } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

const results = resolve('.e2e')
mkdirSync(results, { recursive: true })

export default defineConfig({
  testDir: './e2e',
  use: { baseURL: 'http://127.0.0.1:5174', trace: 'retain-on-failure' },
  webServer: process.env.E2E_EXTERNAL_SERVERS ? undefined : [
    {
      command: 'python manage.py migrate --noinput --settings=DJANGO_PUERTO_REAL.e2e_settings && python manage.py seed_e2e --settings=DJANGO_PUERTO_REAL.e2e_settings && python manage.py runserver 127.0.0.1:8001 --noreload --settings=DJANGO_PUERTO_REAL.e2e_settings',
      cwd: resolve('../BACKEND'),
      url: 'http://127.0.0.1:8001/admin/login/',
      env: { E2E_DB_PATH: resolve(results, 'e2e.sqlite3') },
      reuseExistingServer: false,
      timeout: 120000,
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5174 --strictPort',
      url: 'http://127.0.0.1:5174',
      env: { VITE_BACKEND_URL: 'http://127.0.0.1:8001' },
      reuseExistingServer: false,
      timeout: 120000,
    },
  ],
})
