const { defineConfig } = require('@playwright/test');
const browserChannel = process.env.KORI_BROWSER_CHANNEL;
module.exports = defineConfig({
  testDir: './tests',
  testMatch: 'browser.spec.js',
  use: { actionTimeout: 8000, baseURL: 'http://127.0.0.1:8877', headless: true, ...(browserChannel ? { channel: browserChannel } : {}) },
  webServer: { command: 'python tests/servidor_ui.py', url: 'http://127.0.0.1:8877', reuseExistingServer: false },
});
