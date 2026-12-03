import { defineConfig, devices } from '@playwright/test';
import 'dotenv/config'

// test della modalità classica (più utenti, password): girano per ultimi, vedi i progetti «classico»
const CLASSIC = /(login|sign-up|admin|user-settings|settings-utenti)\.spec\.ts/

// scripts/e2e.sh imposta una porta propria (5180): l'interfaccia delle prove non è mai quella dell'app vera
const webPort = process.env.E2E_WEB_PORT
const baseURL =
  process.env.PLAYWRIGHT_BASE_URL ?? `http://localhost:${webPort ?? '5173'}`

/**
 * Read environment variables from file.
 * https://github.com/motdotla/dotenv
 */

/**
 * See https://playwright.dev/docs/test-configuration.
 */
export default defineConfig({
  testDir: './tests',
  // i test unitari (bun test ./tests/unit) non sono E2E
  testIgnore: '**/unit/**',
  /* Run tests in files in parallel */
  fullyParallel: true,
  /* Fail the build on CI if you accidentally left test.only in the source code. */
  forbidOnly: !!process.env.CI,
  /* Retry on CI only */
  retries: process.env.CI ? 2 : 0,
  /* Opt out of parallel tests on CI. */
  workers: process.env.CI ? 1 : undefined,
  /* Reporter to use. See https://playwright.dev/docs/test-reporters */
  reporter: process.env.CI ? 'blob' : 'html',
  /* Shared settings for all the projects below. See https://playwright.dev/docs/api/class-testoptions. */
  use: {
    /* Base URL to use in actions like `await page.goto('/')`. */
    baseURL,

    // traccia leggera tenuta solo per i test falliti: richieste di rete e console del browser, senza
    // istantanee né schermate (costano tempo a ogni azione). Serve per la pagina rimasta vuota su Windows
    // (board, dashboard, grafica-rimandate, 1 giro su ~25): la schermata da sola non dice perché (errore 420)
    trace: {
      mode: 'retain-on-failure',
      snapshots: false,
      screenshots: false,
      sources: false,
    },
    // senza ripetizioni la traccia non c'è mai: una schermata del test fallito costa poco e finisce negli
    // artefatti della CI (una pagina rimasta vuota non lascia neanche l'albero ARIA in error-context.md)
    screenshot: 'only-on-failure',
    // Chromium già installato nel sistema (es. PW_CHROMIUM=/opt/pw-browsers/chromium)
    launchOptions: process.env.PW_CHROMIUM
      ? { executablePath: process.env.PW_CHROMIUM }
      : undefined,
  },

  /* Configure projects for major browsers */
  projects: [
    { name: 'setup', testMatch: /.*\.setup\.ts/ },

    {
      name: 'chromium',
      testIgnore: ['**/unit/**', CLASSIC],
      use: {
        ...devices['Desktop Chrome'],
        storageState: 'playwright/.auth/user.json',
      },
      dependencies: ['setup'],
    },
    // accesso con password, registrazione, utenti: dopo tutti gli altri, con «più utenti» acceso e poi spento
    { name: 'classico-on', testMatch: /classico\.attiva\.ts/, dependencies: ['chromium'], teardown: 'classico-off' },
    { name: 'classico-off', testMatch: /classico\.spegni\.ts/ },
    {
      name: 'classico',
      testMatch: CLASSIC,
      use: {
        ...devices['Desktop Chrome'],
        storageState: 'playwright/.auth/user.json',
      },
      dependencies: ['classico-on'],
    },

    // {
    //   name: 'firefox',
    //   use: {
    //     ...devices['Desktop Firefox'],
    //     storageState: 'playwright/.auth/user.json',
    //   },
    //   dependencies: ['setup'],
    // },

    // {
    //   name: 'webkit',
    //   use: {
    //     ...devices['Desktop Safari'],
    //     storageState: 'playwright/.auth/user.json',
    //   },
    //   dependencies: ['setup'],
    // },

    /* Test against mobile viewports. */
    // {
    //   name: 'Mobile Chrome',
    //   use: { ...devices['Pixel 5'] },
    // },
    // {
    //   name: 'Mobile Safari',
    //   use: { ...devices['iPhone 12'] },
    // },

    /* Test against branded browsers. */
    // {
    //   name: 'Microsoft Edge',
    //   use: { ...devices['Desktop Edge'], channel: 'msedge' },
    // },
    // {
    //   name: 'Google Chrome',
    //   use: { ...devices['Desktop Chrome'], channel: 'chrome' },
    // },
  ],

  /* Run your local dev server before starting the tests */
  webServer: process.env.PLAYWRIGHT_BASE_URL
    ? undefined
    : {
        command: webPort
          ? `bun run dev --port ${webPort} --strictPort`
          : 'bun run dev',
        url: baseURL,
        // con la porta delle prove mai riusare un server già acceso: potrebbe parlare con i dati veri
        reuseExistingServer: !process.env.CI && !webPort,
        // in CI si stampa anche l'uscita di Vite: se il server cade a metà (ERR_CONNECTION_REFUSED) il motivo
        // resta nel log del job (errore 323); in locale resta in silenzio
        stdout: process.env.CI ? 'pipe' : 'ignore',
      },
});
