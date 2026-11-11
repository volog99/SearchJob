import { DocumentsService } from "@/client"

/** Scarica un documento dell'archivio per id. */
export async function downloadDocument(id: string, name: string) {
  const res = await DocumentsService.download({
    path: { document_id: id },
    responseType: "blob",
  })
  saveBlob(res.data, name)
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
