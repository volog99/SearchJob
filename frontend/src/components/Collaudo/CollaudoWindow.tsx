// Finestra del collaudo (spec 2026-12-05-finestra-collaudo): elenco e scheda della voce nella stessa finestra,
// in diretta (flusso SSE), per l'amministratore. Le voci arrivano dal giro in vista, gli esiti dal registro.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react"

import { type CollaudoItemsOut, CollaudoService } from "@/client"
import { K } from "@/lib/queryKeys"
import { extractErrorMessage } from "@/utils"
import Filters from "./Filters"
import GroupList from "./GroupList"
import ItemSheet from "./ItemSheet"
import {
  activeCount,
  applyFilters,
  changedIds,
  describeFilters,
  effective,
  type Filters as FilterState,
  isDone,
  NO_FILTERS,
  toStates,
} from "./model"
import RoundHeader from "./RoundHeader"
import { useCollaudoStream } from "./useCollaudoStream"

const STORE = "collaudo-filtri"

function loadFilters(): FilterState {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE) ?? "{}")
    return { ...NO_FILTERS, ...saved }
  } catch {
    return NO_FILTERS
  }
}

const quiet = { errorToast: false } as const

function Notice({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="body">
      <div className="notice" role="status">
        <h1 style={{ margin: 0, fontSize: 15 }}>{title}</h1>
        {children}
      </div>
    </div>
  )
}

function Main({ own }: { own: "carlo" | "capo" }) {
  const queryClient = useQueryClient()
  const [picked, setPicked] = useState<number | null>(null)
  const [filters, setFilters] = useState<FilterState>(loadFilters)
  const [openId, setOpenId] = useState<string | null>(null)
  // ultima voce aperta: tornando all'elenco si evidenzia e prende il fuoco
  const [last, setLast] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const scroll = useRef(0)
  const listRef = useRef<HTMLDivElement>(null)

  const rounds = useQuery({
    queryKey: [K.collaudo, "giri"],
    queryFn: async () => (await CollaudoService.collaudoRounds()).data,
    meta: quiet,
  })
  const list = rounds.data ?? []
  const current = list.length ? Math.max(...list.map((r) => r.numero)) : null
  const viewingNumber =
    picked !== null && list.some((r) => r.numero === picked) ? picked : current
  const viewing = list.find((r) => r.numero === viewingNumber) ?? null

  const voci = useQuery({
    queryKey: [K.collaudo, "voci", viewingNumber],
    queryFn: async () =>
      (
        await CollaudoService.collaudoItems({
          query: { giro: viewingNumber },
        })
      ).data as CollaudoItemsOut,
    enabled: viewingNumber !== null,
    meta: quiet,
  })
  const before =
    viewingNumber !== null && list.some((r) => r.numero === viewingNumber - 1)
  const previous = useQuery({
    queryKey: [K.collaudo, "voci", (viewingNumber ?? 0) - 1],
    queryFn: async () =>
      (
        await CollaudoService.collaudoItems({
          query: { giro: (viewingNumber ?? 0) - 1 },
        })
      ).data as CollaudoItemsOut,
    enabled: before,
    meta: quiet,
  })
  const stateOf = (giro: number | null) => ({
    queryKey: [K.collaudo, "stato", giro],
    queryFn: async () =>
      toStates(
        (await CollaudoService.collaudoState({ query: { giro } })).data.stati,
      ),
    enabled: giro !== null,
    meta: quiet,
  })
  const currentState = useQuery(stateOf(current))
  const pastState = useQuery(stateOf(viewingNumber))
  const live = useCollaudoStream(currentState.data, () => {
    void queryClient.invalidateQueries({ queryKey: [K.collaudo] })
  })
  const isCurrent = viewingNumber === current
  const states = isCurrent ? live.states : (pastState.data ?? {})
  const items = voci.data?.voci ?? []
  const groups = voci.data?.gruppi ?? []

  const changed = useMemo(
    () => changedIds(items, previous.data?.voci),
    [items, previous.data],
  )
  const shown = useMemo(
    () => applyFilters(items, states, filters, changed),
    [items, states, filters, changed],
  )
  const filtering = activeCount(filters) > 0 || filters.q.trim() !== ""

  useEffect(() => {
    // il testo cercato non resta: riaprendo la finestra si vede l'elenco intero
    localStorage.setItem(STORE, JSON.stringify({ ...filters, q: "" }))
  }, [filters])

  const newRound = useMutation({
    mutationFn: async () =>
      (await CollaudoService.collaudoOpenRound({ body: { nota: null } })).data,
    onSuccess: () => {
      live.reset()
      setPicked(null)
      setOpenId(null)
      setLast(null)
      setProblem(null)
      void queryClient.invalidateQueries({ queryKey: [K.collaudo] })
    },
    onError: (e) => setProblem(extractErrorMessage(e as Error)),
    meta: quiet,
  })

  // `/` va alla ricerca (nell'elenco)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (openId || e.key !== "/" || t?.closest("input, textarea, select"))
        return
      e.preventDefault()
      searchRef.current?.focus()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [openId])

  // tornando all'elenco si riparte dalla stessa posizione
  // e il fuoco torna sulla voce appena lasciata (da tastiera si riparte da lì)
  // biome-ignore lint/correctness/useExhaustiveDependencies: solo al ritorno all'elenco
  useEffect(() => {
    if (openId !== null || !listRef.current) return
    listRef.current.scrollTop = scroll.current
    if (last)
      listRef.current
        .querySelector<HTMLElement>(`[data-id="${CSS.escape(last)}"]`)
        ?.focus({ preventScroll: true })
  }, [openId])

  if (live.denied)
    return (
      <Notice title="L'accesso non è più valido">
        <p>Il collaudo si è fermato. Serve un account amministratore.</p>
        <a href="/login" target="_blank" rel="noopener">
          Accedi
        </a>
      </Notice>
    )
  if (rounds.isError)
    return (
      <Notice title="Non riesco a leggere il collaudo">
        <p>{extractErrorMessage(rounds.error as Error)}</p>
        <button
          type="button"
          className="btn"
          style={{ width: "max-content" }}
          onClick={() => void rounds.refetch()}
        >
          Riprova
        </button>
      </Notice>
    )
  if (rounds.isPending) return <Notice title="Carico il collaudo…" />
  if (!viewing)
    return (
      <Notice title="Nessun giro ancora">
        <p>
          Un giro è una copia delle voci di questa versione, su cui si segnano
          gli esiti.
        </p>
        <button
          type="button"
          className="btn p"
          style={{ width: "max-content" }}
          disabled={newRound.isPending}
          onClick={() => newRound.mutate()}
        >
          Apri il primo giro
        </button>
        {problem && (
          <p role="alert" className="alert">
            {problem}
          </p>
        )}
      </Notice>
    )

  const open = items.find((i) => i.id === openId) ?? null
  const order = shown.some((i) => i.id === openId) ? shown : items
  const at = order.findIndex((i) => i.id === openId)
  const neighbours = {
    prev: at > 0 ? order[at - 1].id : null,
    next: at >= 0 && at < order.length - 1 ? order[at + 1].id : null,
  }
  const nextTodo =
    at >= 0
      ? (order.slice(at + 1).find((i) => !isDone(effective(i, states, own)))
          ?.id ?? null)
      : null

  return (
    <>
      {open && viewing && (
        <ItemSheet
          item={open}
          group={groups.find((g) => g.id === open.g)}
          neighbours={neighbours}
          ids={items.map((i) => i.id)}
          states={states}
          own={own}
          viewing={viewing}
          rounds={list}
          readOnly={!isCurrent}
          nextTodo={nextTodo}
          onBack={() => setOpenId(null)}
          onNavigate={(id) => {
            setLast(id)
            setOpenId(id)
          }}
          onSaved={(a) => {
            live.record(a)
            void queryClient.invalidateQueries({ queryKey: [K.collaudo] })
          }}
        />
      )}
      <div className="body" ref={listRef} hidden={open !== null}>
        <RoundHeader
          rounds={list}
          viewing={viewing}
          current={current}
          items={items}
          states={states}
          readOnly={!isCurrent}
          busy={newRound.isPending}
          own={own}
          onShortcut={(colonna, esito) =>
            setFilters({ ...NO_FILTERS, q: filters.q, colonna, esito })
          }
          onPick={(n) => setPicked(n === current ? null : n)}
          onNewRound={() => newRound.mutate()}
        >
          <Filters
            value={filters}
            onChange={setFilters}
            searchRef={searchRef}
            items={items}
            states={states}
            own={own}
          />
        </RoundHeader>
        {problem && (
          <p role="alert" className="alert">
            {problem}
          </p>
        )}
        {live.connected === false && (
          <p role="status" className="hint" style={{ padding: "4px 16px" }}>
            Mi ricollego…
          </p>
        )}
        <div className="colhead">
          <span data-testid="collaudo-conteggio">
            <span className="mono">{shown.length}</span> di{" "}
            <span className="mono">{items.length}</span> voci
          </span>
          <b>Carlo</b>
          <b>Capo</b>
        </div>
        {voci.isError ? (
          <div className="empty" role="alert">
            <p>{extractErrorMessage(voci.error as Error)}</p>
            <button
              type="button"
              className="btn"
              onClick={() => void voci.refetch()}
            >
              Riprova
            </button>
          </div>
        ) : voci.isPending ? (
          <p className="empty" role="status">
            Carico le voci…
          </p>
        ) : shown.length === 0 ? (
          <div className="empty">
            <p>Nessuna voce con questi filtri.</p>
            <p className="hint" data-testid="collaudo-filtri-attivi">
              Attivi: {describeFilters(filters)}
            </p>
            <button
              type="button"
              className="btn"
              onClick={() => setFilters(NO_FILTERS)}
            >
              Azzera filtri
            </button>
          </div>
        ) : (
          <GroupList
            groups={groups}
            items={items}
            shown={shown}
            states={states}
            changed={changed}
            filtering={filtering}
            own={own}
            currentId={last}
            onOpen={(id) => {
              scroll.current = listRef.current?.scrollTop ?? 0
              setLast(id)
              setOpenId(id)
            }}
          />
        )}
      </div>
    </>
  )
}

export default function CollaudoWindow() {
  const config = useQuery({
    queryKey: [K.collaudo, "config"],
    queryFn: async () => (await CollaudoService.collaudoConfig()).data,
    meta: quiet,
    retry: false,
  })
  let inner: ReactNode
  if (config.isPending) inner = <Notice title="Carico il collaudo…" />
  else if (config.isError)
    inner = (
      <Notice title="Non riesco a leggere il collaudo">
        <p>{extractErrorMessage(config.error as Error)}</p>
      </Notice>
    )
  else if (!config.data.registro_disponibile)
    inner = (
      <Notice title="Registro del collaudo non disponibile">
        <p>
          Cartella: <span className="mono">{config.data.registro}</span>
        </p>
        {config.data.messaggio && <p>{config.data.messaggio}</p>}
        <button
          type="button"
          className="btn"
          style={{ width: "max-content" }}
          onClick={() => void config.refetch()}
        >
          Riprova
        </button>
      </Notice>
    )
  else inner = <Main own={config.data.colonna} />
  return (
    <main className="collaudo" data-testid="collaudo">
      {inner}
    </main>
  )
}
