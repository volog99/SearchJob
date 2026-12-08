import { expect, test } from "@playwright/test"

test("la scheda Andamento senza dati dice perché in ogni riquadro", async ({
  page,
}) => {
  await page.goto("/statistiche")
  await page.getByRole("tab", { name: "Andamento" }).click()
  const view = page.getByTestId("andamento")
  await expect(view.getByText("Ultimi 14 giorni")).toBeVisible()
  await expect(view.getByText("Concorsi compatibili")).toBeVisible()
  await expect(view.getByText("Stipendio offerto e riferimento")).toBeVisible()
  await expect(
    view.getByText("Dati insufficienti: nessuna candidatura conclusa.").first(),
  ).toBeVisible()
})
