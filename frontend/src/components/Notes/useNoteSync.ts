import { useCallback, useEffect, useRef, useState } from "react"

import { NotesService } from "@/client"

export type SaveState = "saved" | "saving" | "error"
const DELAY = 1000 // salvataggio dopo 1 secondo di pausa (spec Appunti §4)
const RETRY = 10_000
const key = (id: string) => `searchjob.notes.${id}`
const rejectedKey = (id: string) => `searchjob.notes.rejected.${id}`

function keepRejected(id: string, text: string | null) {
  try {
    if (text === null) localStorage.removeItem(rejectedKey(id))
    else localStorage.setItem(rejectedKey(id), text)
  } catch {
    // senza archivio locale il testo rifiutato resta solo in memoria
  }
}

function readRejected(id: string): string | null {
  try {
    return localStorage.getItem(rejectedKey(id))
  } catch {
    return null
  }
}

type Draft = { content: string; base: number }

function readDraft(id: string): Draft | null {
  try {
    return JSON.parse(localStorage.getItem(key(id)) ?? "null")
  } catch {
    return null // archivio del browser non disponibile
  }
}

function writeDraft(id: string, draft: Draft | null) {
  try {
    if (draft) localStorage.setItem(key(id), JSON.stringify(draft))
    else localStorage.removeItem(key(id))
  } catch {
    // senza archivio locale la bozza resta solo in memoria
  }
}

/** Salvataggio automatico con versione: bozza locale se il backend non risponde, 409 senza perdite. */
export default function useNoteSync(profileId: string) {
  const [content, setContent] = useState<string | null>(null)
  const [state, setState] = useState<SaveState>("saved")
  const [rejected, setRejected] = useState<string | null>(null)
  const [loadError, setLoadError] = useState(false) // lettura fallita: messaggio e «Riprova» (F13)
  const [attempt, setAttempt] = useState(0)
  const version = useRef(0)
  const pending = useRef<string | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const retry = useRef<ReturnType<typeof setTimeout>>(undefined)

  const inFlight = useRef(false)

  const save = useCallback(async () => {
    clearTimeout(timer.current)
    if (inFlight.current) return // un salvataggio alla volta: il prossimo parte alla risposta
    const text = pending.current
    if (text === null || !profileId) return
    inFlight.current = true
    setState("saving")
    let again = false
    try {
      const res = await NotesService.saveNote({
        path: { profile_id: profileId },
        body: { content: text, version: version.current },
        throwOnError: false,
      })
      // client axios: successo → risposta; errore → AxiosError con `response` (assente se la rete è giù)
      const fail = res as {
        status?: number
        response?: {
          status?: number
          data?: { current?: { content: string; version: number } }
        }
      }
      const status = fail.status ?? fail.response?.status
      if (status === 409) {
        const current = fail.response?.data?.current
        version.current = current?.version ?? version.current
        const lost = pending.current ?? text // il testo più recente, da copiare: nessuna perdita silenziosa
        setRejected(lost)
        keepRejected(profileId, lost) // resta anche chiudendo il pannello
        pending.current = null
        clearTimeout(timer.current)
        writeDraft(profileId, null)
        setContent(current?.content ?? "")
        setState("saved")
      } else if (status && status < 300 && res.data) {
        version.current = (res.data as { version: number }).version
        if (pending.current === text) {
          pending.current = null
          writeDraft(profileId, null)
          setState("saved")
        } else if (pending.current !== null) {
          again = true // scritto altro durante il salvataggio: si salva con la versione nuova
          writeDraft(profileId, {
            content: pending.current,
            base: version.current,
          })
        }
      } else {
        throw new Error("salvataggio non riuscito")
      }
    } catch {
      setState("error")
      clearTimeout(retry.current)
      retry.current = setTimeout(() => void save(), RETRY)
    } finally {
      inFlight.current = false
      if (again) void save()
    }
  }, [profileId])

  useEffect(() => {
    // `attempt` letto qui: una nuova lettura a ogni «Riprova» (il lint toglie le dipendenze non usate, regola 243)
    if (!profileId || attempt < 0) return
    let alive = true
    NotesService.readNote({ path: { profile_id: profileId } })
      .then((r) => {
        if (!alive || !r.data) return
        setLoadError(false)
        if (pending.current !== null) return // testo locale non ancora salvato: non si sovrascrive
        version.current = r.data.version
        const draft = readDraft(profileId)
        const saved = readRejected(profileId)
        if (saved !== null) setRejected(saved)
        if (draft && draft.base === r.data.version) {
          setContent(draft.content) // bozza rimasta nel browser: si invia ora
          pending.current = draft.content
          void save()
        } else {
          if (draft && draft.content !== r.data.content) {
            // bozza nata su una versione vecchia: non si sovrascrive il foglio, si mostra da copiare
            setRejected(draft.content)
            keepRejected(profileId, draft.content)
          }
          writeDraft(profileId, null)
          setContent(r.data.content)
        }
      })
      .catch(() => {
        if (alive) setLoadError(true)
      })
    const online = () => void save()
    window.addEventListener("online", online)
    return () => {
      alive = false
      window.removeEventListener("online", online)
      clearTimeout(retry.current)
      if (pending.current !== null) void save() // mai perdere una modifica in attesa
    }
  }, [profileId, save, attempt])

  const change = (text: string) => {
    pending.current = text
    setState("saving") // «Salvato» solo quando il server ha davvero salvato
    writeDraft(profileId, { content: text, base: version.current })
    clearTimeout(timer.current)
    timer.current = setTimeout(() => void save(), DELAY)
  }

  const reload = (text: string, v: number) => {
    version.current = v
    setContent(text)
  }

  return {
    content,
    state,
    rejected,
    loadError,
    retryLoad: () => setAttempt((n) => n + 1),
    clearRejected: () => {
      setRejected(null)
      keepRejected(profileId, null)
    },
    change,
    flush: () => void save(),
    reload,
  }
}
