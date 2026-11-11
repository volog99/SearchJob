import { toast } from "sonner"

import { DocumentsService } from "@/client"
import { errorText } from "@/lib/errorText"
import { markErrorShown } from "@/lib/notices"

const busy = new Set<string>()

/**
 * Scaricamento con errore visibile e senza doppioni (F8): un secondo clic mentre il primo è in corso
 * non fa nulla; se il server non risponde compare un avviso con il motivo. Vero se è riuscito.
 */
export async function runDownload(key: string, run: () => Promise<unknown>) {
  if (busy.has(key)) return false
  busy.add(key)
  try {
    await run()
    return true
  } catch (e) {
    const description = errorText(e, "Il file non è disponibile")
    const id = `download:${key}`
    markErrorShown(Date.now(), { id, description })
    toast.error("Scaricamento non riuscito", { id, description })
    return false
  } finally {
    busy.delete(key)
  }
}

/** Scarica un documento dell'archivio per id. */
export function downloadDocument(id: string, name: string) {
  return runDownload(`documento:${id}`, async () => {
    const res = await DocumentsService.download({
      path: { document_id: id },
      responseType: "blob",
    })
    saveBlob(res.data, name)
  })
}

/** Salva un Blob come file (download dal browser). */
export function saveBlob(data: unknown, name: string) {
  const url = URL.createObjectURL(data as Blob)
  const a = document.createElement("a")
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
