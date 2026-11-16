const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: './tests',
  testMatch: 'browser.spec.js',
  use: { baseURL: 'http://127.0.0.1:8877', headless: true },
  webServer: { command: 'python tests/servidor_ui.py', url: 'http://127.0.0.1:8877', reuseExistingServer: false },
});
