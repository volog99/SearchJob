// Finestra del collaudo (spec 2026-12-05-finestra-collaudo): elenco e scheda della voce nella stessa finestra,
// in diretta (flusso SSE), per l'amministratore. Le voci arrivano dal giro in vista, gli esiti dal registro.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react"

import {
  type CollaudoAttempt,
  type CollaudoItemsOut,
  CollaudoService,
} from "@/client"
import { K } from "@/lib/queryKeys"
import { extractErrorMessage } from "@/utils"
import { GitState } from "./DefectPr"
import Filters from "./Filters"
import GroupList from "./GroupList"
import ItemSheet from "./ItemSheet"
import MissionList from "./MissionList"
import MissionView from "./MissionView"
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
import { useMissions } from "./useMissions"

const STORE = "collaudo-filtri"
const NARROW = 560
const WIDE_WINDOW = 960

/** La finestra aperta dal menu si allarga sulla missione; in una scheda il browser ignora il comando. */
function resize(width: number) {
  if (window.screen.availWidth >= 1100)
    window.resizeTo(width, window.outerHeight)
}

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
  const { missions, git, refresh } = useMissions(viewingNumber)
  // si apre su «Missioni»; una ricarica della stessa finestra resta nella vista di prima
  const [tab, setTab] = useState<"missioni" | "voci">(() =>
    sessionStorage.getItem("collaudo-vista") === "voci" ? "voci" : "missioni",
  )
  useEffect(() => sessionStorage.setItem("collaudo-vista", tab), [tab])
  const [missionId, setMissionId] = useState<string | null>(null)
  const [lastMission, setLastMission] = useState<string | null>(null)
  const [seenNews, setSeenNews] = useState(0)
  const live = useCollaudoStream(
    currentState.data,
    () => {
      void queryClient.invalidateQueries({ queryKey: [K.collaudo] })
    },
    (what) => {
      if (what === "git") void git.refetch()
      if (what === "voci")
        void queryClient.invalidateQueries({ queryKey: [K.collaudo, "voci"] })
      // una PR collegata cambia anche `difetto.pr` degli stati
      if (what === "pr")
        void queryClient.invalidateQueries({ queryKey: [K.collaudo, "stato"] })
      void refresh()
    },
  )
  const missionList = missions.data?.missioni ?? []
  const mission = missionList.find((m) => m.missione.id === missionId) ?? null
  const openMission = (id: string) => {
    if (!missionId) resize(WIDE_WINDOW)
    setMissionId(id)
    setLastMission(id)
  }
  const closeMission = () => {
    resize(NARROW)
    setMissionId(null)
  }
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
      setMissionId(null)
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
      if (
        openId ||
        tab !== "voci" ||
        e.key !== "/" ||
        t?.closest("input, textarea, select")
      )
        return
      e.preventDefault()
      searchRef.current?.focus()
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [openId, tab])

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
  // dalla missione la scheda scorre fra i passi, e le prove proprie restano collegate alla missione
  const missionVoices = mission?.missione.passi?.map((p) => p.voce) ?? []
  const order = mission
    ? items
        .filter((i) => missionVoices.includes(i.id))
        .sort(
          (x, y) => missionVoices.indexOf(x.id) - missionVoices.indexOf(y.id),
        )
    : shown.some((i) => i.id === openId)
      ? shown
      : items
  const at = order.findIndex((i) => i.id === openId)
  const neighbours = {
    prev: at > 0 ? order[at - 1].id : null,
    next: at >= 0 && at < order.length - 1 ? order[at + 1].id : null,
  }
  const nextTodo =
    at >= 0 && !mission
      ? (order.slice(at + 1).find((i) => !isDone(effective(i, states, own)))
          ?.id ?? null)
      : null
  const linked = mission?.passi.some(
    (s) => s.voce === openId && s.colonna === own,
  )
    ? mission.missione.id
    : undefined
  const saved = (a: CollaudoAttempt) => {
    live.record(a)
    void queryClient.invalidateQueries({ queryKey: [K.collaudo] })
  }
  const news = git.data?.novita ?? 0

  return (
    <GitState.Provider value={git.data ?? null}>
      {!open && !mission && (
        <nav
          className={`tabs${tab === "missioni" ? " centered" : ""}`}
          aria-label="Viste del collaudo"
        >
          <h1>Collaudo</h1>
          {(
            [
              ["missioni", "Missioni", missionList.length],
              ["voci", "Tutte le voci", items.length],
            ] as const
          ).map(([id, label, count]) => (
            <button
              key={id}
              type="button"
              aria-current={tab === id ? "page" : undefined}
              onClick={() => setTab(id)}
            >
              {label} <span className="n">{count}</span>
            </button>
          ))}
        </nav>
      )}
      {live.connected === false && (
        <p role="status" className="hint" style={{ padding: "4px 16px" }}>
          Mi ricollego…
        </p>
      )}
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
          missione={linked}
          backLabel={mission ? "Missione" : "Elenco"}
          onBack={() => setOpenId(null)}
          onNavigate={(id) => {
            setLast(id)
            setOpenId(id)
          }}
          onSaved={saved}
        />
      )}
      {mission && (
        <MissionView
          key={mission.missione.id}
          mission={mission}
          position={missionList.indexOf(mission) + 1}
          total={missionList.length}
          items={items}
          own={own}
          readOnly={!isCurrent}
          hidden={open !== null}
          onBack={closeMission}
          onMove={(delta) => {
            const next = missionList[missionList.indexOf(mission) + delta]
            if (next) openMission(next.missione.id)
          }}
          onSaved={saved}
          onChanged={() => void refresh()}
          onOpenSheet={setOpenId}
        />
      )}
      {tab === "missioni" && !mission && !open && (
        <div className="body">
          {news > 0 && news !== seenNews && (
            <p className="news" role="status">
              <span>
                <b>{news === 1 ? "1 commit nuovo" : `${news} commit nuovi`}</b>{" "}
                su main · li scarica Carlo
              </span>
              <button
                type="button"
                className="icob"
                aria-label="Nascondi l'avviso delle novità"
                onClick={() => setSeenNews(news)}
              >
                ×
              </button>
            </p>
          )}
          {git.data?.riavvia && (
            <p className="news" role="status">
              Aggiornato: riavvia per provare il codice nuovo.
            </p>
          )}
          {list.length > 1 && (
            <p className="mround">
              <label className="sel">
                <span className="sr">Giro delle missioni</span>
                <select
                  value={viewing.numero}
                  onChange={(e) => {
                    const n = Number(e.target.value)
                    setPicked(n === current ? null : n)
                  }}
                >
                  {[...list]
                    .sort((x, y) => y.numero - x.numero)
                    .map((r) => (
                      <option key={r.numero} value={r.numero}>
                        Giro {r.numero}
                        {r.numero === current ? "" : " (sola lettura)"}
                      </option>
                    ))}
                </select>
              </label>
              {!isCurrent && (
                <span className="hint">
                  Giro passato: missioni in sola lettura.
                </span>
              )}
            </p>
          )}
          {missions.isError ? (
            <div className="empty" role="alert">
              <p>{extractErrorMessage(missions.error as Error)}</p>
              <button
                type="button"
                className="btn"
                onClick={() => void missions.refetch()}
              >
                Riprova
              </button>
            </div>
          ) : missions.isPending ? (
            <p className="empty" role="status">
              Carico le missioni…
            </p>
          ) : missionList.length === 0 ? (
            <div className="empty">
              <p>
                {isCurrent
                  ? "Nessuna missione in questa versione."
                  : "Questo giro non aveva missioni."}
              </p>
              <button
                type="button"
                className="btn"
                onClick={() => setTab("voci")}
              >
                Vai a «Tutte le voci»
              </button>
            </div>
          ) : (
            <MissionList
              missions={missionList}
              own={own}
              last={lastMission}
              onOpen={openMission}
            />
          )}
        </div>
      )}
      <div
        className="body"
        ref={listRef}
        hidden={open !== null || mission !== null || tab !== "voci"}
      >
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
    </GitState.Provider>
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
