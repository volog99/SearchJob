import { expect, test } from "@playwright/test"

import { newProfile } from "./utils/profiles"

// R7b: attestati completi (F37), «inserito a mano» sul campo cambiato con Annulla (F39), lettura animata (F36).

/** PDF minimo con testo estraibile (dati finti). */
function pdfWithText(lines: string[]): Buffer {
  const ops = `BT /F1 12 Tf 50 750 Td ${lines.map((l) => `(${l}) Tj 0 -16 Td`).join(" ")} ET`
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${ops.length} >>\nstream\n${ops}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
  ]
  let out = "%PDF-1.4\n"
  const offsets: number[] = []
  objects.forEach((o, i) => {
    offsets.push(out.length)
    out += `${i + 1} 0 obj\n${o}\nendobj\n`
  })
  const xref = out.length
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`
  for (const off of offsets)
    out += `${String(off).padStart(10, "0")} 00000 n \n`
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`
  return Buffer.from(out, "latin1")
}

test("attestato completo, segno «inserito a mano» sul campo cambiato e Annulla", async ({
  page,
}) => {
  await newProfile(page, `Attestato ${Date.now()}`)
  const sheet = page.getByTestId("scheda-completa")
  await sheet.getByRole("button", { name: "Aggiungi attestato" }).click()
  const form = page.getByTestId("modulo-attestati")
  await form.getByLabel("Nome", { exact: true }).fill("Addetto antincendio")
  await form.getByLabel("Ente", { exact: true }).fill("Ente Finto")
  await form.getByLabel("Durata", { exact: true }).fill("4 ore")
  await form.getByLabel("Esito", { exact: true }).fill("positivo")
  await form.getByLabel("Numero", { exact: true }).fill("FSB-1")
  await form.getByRole("button", { name: "Salva" }).click()
  await expect(form).toHaveCount(0)
  await expect(sheet).toContainText(
    "Addetto antincendio · Ente Finto · 4 ore · positivo · n. FSB-1",
  )
  await expect(sheet.getByTestId("campi-a-mano")).toHaveCount(0) // voce nuova: niente da segnare
  // si cambia un solo campo: solo quello porta il segno
  await sheet.getByRole("button", { name: "Modifica voce" }).click()
  await form.getByLabel("Ente", { exact: true }).fill("Ente Nuovo")
  await form.getByRole("button", { name: "Salva" }).click()
  await expect(sheet.getByTestId("campi-a-mano")).toHaveText(
    "inserito a mano: Ente",
  )
  await expect(sheet).toContainText("Ente Nuovo")
  // Annulla riporta la voce com'era
  const notices = page.getByRole("region", { name: /Notifications/ })
  await notices.getByRole("button", { name: "Annulla" }).click()
  await expect(sheet).toContainText("Ente Finto")
  await expect(sheet).not.toContainText("Ente Nuovo")
  await expect(sheet.getByTestId("campi-a-mano")).toHaveCount(0)
})

test("lettura animata: le parole del PDF si accendono sulla pagina", async ({
  page,
}) => {
  test.slow() // ha attese da 30 s nel test: il tetto di 30 s le taglierebbe (triplica il tetto, non allunga le attese)
  await newProfile(page, `Lettura ${Date.now()}`)
  const name = `attestato-${Date.now()}.pdf`
  await page.getByTestId("file-input").setInputFiles({
    name,
    mimeType: "application/pdf",
    buffer: pdfWithText([
      "Attestato di frequenza",
      "Addetto antincendio della durata di 4 ore",
      "Ente Formazione Finto",
    ]),
  })
  const found = page.getByRole("dialog", { name: "Dati trovati nei documenti" })
  await expect(found).toBeVisible({ timeout: 30_000 })
  await expect(found).toContainText(/e archiviat/, { timeout: 30_000 }) // la finestra si apre già durante la lettura
  await found.getByRole("button", { name: "Ho capito" }).click()
  // il documento viene rinominato in archivio: in questo profilo ce n'è uno solo
  await page.getByRole("button", { name: /^Visualizza / }).click()
  const panel = page.getByTestId("anteprima-documento")
  await panel.getByRole("button", { name: "Mostra la lettura" }).click()
  const reading = panel.getByTestId("lettura-animata")
  await expect(reading.getByRole("img", { name: /Pagina 1/ })).toBeVisible()
  // le parole compaiono a poco a poco, alla fine sono tutte quelle del file (13)
  await expect(reading.getByTestId("parola").first()).toBeVisible()
  await expect(reading.getByTestId("parola")).toHaveCount(13, {
    timeout: 10_000,
  })
  await expect(reading).toContainText("13 parole lette dal file.")
  await panel.getByRole("button", { name: "Torna al documento" }).click()
  await expect(reading).toHaveCount(0)
})
