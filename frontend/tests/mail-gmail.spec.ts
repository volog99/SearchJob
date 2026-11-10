import { expect, test } from "@playwright/test"

// Email Gmail (correzione L): guida in 3 passi e «Verifica» di invio e lettura con il motivo in chiaro.
test("Gmail: guida per la password per le app e verifica con il motivo", async ({
  page,
}) => {
  await page.route("**/api/v1/settings/mail", (route) =>
    route.request().method() === "GET"
      ? route.fulfill({
          json: [
            {
              address: "mario.finto@gmail.com",
              smtp_host: "smtp.gmail.com",
              smtp_port: 587,
              security: "starttls",
              imap_host: "imap.gmail.com",
              imap_port: 993,
              alerts_folder: "Annunci",
            },
          ],
        })
      : route.continue(),
  )
  await page.route("**/api/v1/settings/mail/*/verify", (route) =>
    route.fulfill({
      json: {
        ok: false,
        smtp_ok: true,
        imap_ok: false,
        message:
          "L'invio funziona, la lettura delle risposte no. Gmail accetta la password ma la lettura è spenta: attiva IMAP in Gmail.",
      },
    }),
  )
  await page.goto("/settings/candidature")
  await page.getByLabel("Indirizzo email").fill("altro.finto@gmail.com")
  await expect(page.getByTestId("guida-gmail")).toContainText(
    "password per le app",
  )
  await expect(
    page.getByLabel("Password per le app (16 lettere)"),
  ).toBeVisible()
  await page.getByRole("button", { name: "Verifica", exact: true }).click()
  await expect(page.getByTestId("esito-email")).toContainText("attiva IMAP")
})
