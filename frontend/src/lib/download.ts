/** Salva un Blob come file (download dal browser). */
export function saveBlob(data: unknown, name: string) {
  const url = URL.createObjectURL(data as Blob)
  const a = document.createElement("a")
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
