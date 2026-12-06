// Screenshot da salvare: Ctrl+V (anche Win+Maiusc+S), trascinamento o scelta del file. Il testo incollato si ignora;
// un'immagine oltre i 10 MB dà un messaggio e la finestra resta com'è. Anteprima prima di salvare, con «Togli».
import { Upload, X } from "lucide-react"
import { useEffect, useMemo, useRef, useState } from "react"

import { checkShotFile, imagesOf } from "./model"

export default function ShotPicker({
  files,
  onChange,
}: {
  files: File[]
  onChange: (files: File[]) => void
}) {
  const [problem, setProblem] = useState<string | null>(null)
  const [over, setOver] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const latest = useRef({ files, onChange })
  latest.current = { files, onChange }

  const add = (incoming: File[]) => {
    const good: File[] = []
    let first: string | null = null
    for (const f of incoming) {
      const bad = checkShotFile(f)
      if (bad) first ??= bad
      else good.push(f)
    }
    setProblem(first)
    if (good.length) latest.current.onChange([...latest.current.files, ...good])
  }
  const addRef = useRef(add)
  addRef.current = add

  // Ctrl+V vale in tutta la scheda; con testo negli appunti non si fa nulla (il campo di testo lo incolla da sé)
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const images = imagesOf(e.clipboardData)
      if (!images.length) return
      e.preventDefault()
      addRef.current(images)
    }
    document.addEventListener("paste", onPaste)
    return () => document.removeEventListener("paste", onPaste)
  }, [])

  const urls = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files])
  useEffect(
    () => () => {
      for (const u of urls) URL.revokeObjectURL(u)
    },
    [urls],
  )

  return (
    <div className="fl">
      <span>Screenshot</span>
      {/* biome-ignore lint/a11y/noStaticElementInteractions: zona di rilascio; da tastiera c'è «Scegli il file» */}
      <div
        className={`drop${over ? " over" : ""}`}
        data-testid="collaudo-incolla"
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          add(Array.from(e.dataTransfer.files))
        }}
      >
        {files.length > 0 && (
          <div className="prevs">
            {files.map((f, i) => (
              <span key={`${f.name}-${f.size}-${urls[i]}`} className="prev">
                <span className="thumb">
                  <img src={urls[i]} alt={`Anteprima ${i + 1}`} />
                </span>
                <button
                  type="button"
                  className="x"
                  aria-label={`Togli lo screenshot ${i + 1}`}
                  onClick={() => onChange(files.filter((_, k) => k !== i))}
                >
                  <X
                    aria-hidden
                    className="ic"
                    style={{ width: 12, height: 12 }}
                  />
                </button>
              </span>
            ))}
          </div>
        )}
        <span className="msg">
          <b>
            <Upload aria-hidden className="ic" /> Incolla con Ctrl+V o trascina
          </b>
          <span>Win+Maiusc+S per catturare · oppure</span>
          <button
            type="button"
            className="btn"
            style={{ width: "max-content" }}
            onClick={() => input.current?.click()}
          >
            Scegli il file
          </button>
          <input
            ref={input}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            multiple
            hidden
            aria-label="Scegli uno screenshot"
            onChange={(e) => {
              add(Array.from(e.target.files ?? []))
              e.target.value = ""
            }}
          />
          <span data-testid="collaudo-anteprime">
            {files.length
              ? `${files.length} in anteprima, non ancora salvat${files.length === 1 ? "o" : "i"}`
              : "Nessuno screenshot"}
          </span>
        </span>
      </div>
      {problem && (
        <p role="alert" className="alert">
          {problem}
        </p>
      )}
    </div>
  )
}
