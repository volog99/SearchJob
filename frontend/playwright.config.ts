import { defineConfig, devices } from '@playwright/test';
import 'dotenv/config'

// test della modalità classica (più utenti, password): girano per ultimi, vedi i progetti «classico»
const CLASSIC = /(login|sign-up|admin|user-settings|settings-utenti)\.spec\.ts/

// scripts/e2e.sh dà PLAYWRIGHT_BASE_URL (il suo backend su :8010, che serve l'interfaccia compilata) oppure, con
// --dev, una porta propria per Vite (5180): l'interfaccia delle prove non è mai quella dell'app vera
const webPort = process.env.E2E_WEB_PORT
const baseURL =
  process.env.PLAYWRIGHT_BASE_URL ?? `http://localhost:${webPort ?? '5173'}`

// Su Windows 11 Chromium sceglie la porta locale di ogni connessione a caso (funzione TcpPortRandomizationWin, accesa
// di serie da Chromium 139): se la porta è già occupata, connect() fallisce subito con WSAENOBUFS, cioè
// `net::ERR_NO_BUFFER_SPACE`, e Chromium non riprova. Con ~60 file per pagina e centinaia di pagine per giro succede
// 1-2 volte a giro: un `page.goto` che cade, oppure un modulo mai caricato e la pagina rimasta vuota fino ai 30 s
// (voce W-1 di docs/ottimizzazione/errori-ridisegno.md). La si spegne solo su Windows. Chromium onora un solo `--disable-features`, l'ultimo: l'elenco di
// Playwright (chromiumSwitches.ts, 1.64) va ripetuto qui, altrimenti la nostra riga lo sostituirebbe.
const PLAYWRIGHT_DISABLED_FEATURES = [
  'AvoidUnnecessaryBeforeUnloadCheckSync', 'DestroyProfileOnBrowserClose', 'DialMediaRouteProvider',
  'GlobalMediaControls', 'HttpsUpgrades', 'LensOverlay', 'MediaRouter', 'PaintHolding',
  'ThirdPartyStoragePartitioning', 'BlockOriginHeaderModificationOnRedirect', 'AvoidCorsURLLoaderRestartOnRedirect',
  'Translate', 'AutoDeElevate', 'OptimizationHints', 'NetworkTimeServiceQuerying', 'AimEnabled',
  'msForceBrowserSignIn', 'msEdgeUpdateLaunchServicesPreferredVersion',
]
const chromiumArgs =
  process.platform === 'win32'
    ? [`--disable-features=${[...PLAYWRIGHT_DISABLED_FEATURES, 'TcpPortRandomizationWin'].join(',')}`]
    : []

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

    // traccia spenta: registrata in ogni test (retain-on-failure) ha provato la causa della pagina vuota su
    // Windows (Vite di sviluppo che rifiuta un modulo, errore 420), ma il carico in più ha fatto fallire 4 giri
    // Windows su 6 contro 0 su 57 delle altre PR nelle stesse ore (errore 424). Per una diagnosi si accende a mano su un giro:
    // scripts/e2e.sh --trace retain-on-failure
    // In CI la traccia si tiene per i test falliti ma NON su Windows (errore 424): lì resta spenta, come in locale.
    trace: process.env.CI && process.env.RUNNER_OS !== 'Windows' ? 'retain-on-failure' : 'off',
    // senza ripetizioni la traccia non c'è mai: una schermata del test fallito costa poco e finisce negli
    // artefatti della CI (una pagina rimasta vuota non lascia neanche l'albero ARIA in error-context.md)
    screenshot: 'only-on-failure',
    // Chromium già installato nel sistema (es. PW_CHROMIUM=/opt/pw-browsers/chromium)
    launchOptions: {
      executablePath: process.env.PW_CHROMIUM || undefined,
      args: chromiumArgs,
    },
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

  // server di sviluppo di Vite solo senza PLAYWRIGHT_BASE_URL (scripts/e2e.sh --dev o playwright lanciato a mano);
  // in CI l'interfaccia è la build servita dal backend (errori 420 e 424)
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
