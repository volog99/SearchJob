// Vista «Mappa» degli Annunci (spec connettori e carriera §2.7): annunci e aziende come punti colorati per tempo di
// tragitto, clic → scheda. Caricata a richiesta (React.lazy) con Leaflet copiato in src/vendor/leaflet: non pesa
// sull'avvio. Tessere OpenStreetMap secondo la tile policy: attribuzione visibile, zoom massimo 19, cache del
// browser, nessun download in massa; ricevono solo la zona guardata, nessun dato del profilo.
import "@/vendor/leaflet/leaflet.css"

import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { useEffect, useMemo, useRef, useState } from "react"

import { JobmapService, type JobWithMatch, type MapPoint } from "@/client"
import { PageError } from "@/components/Common/PageState"
import { Button } from "@/components/ui/button"
import {
  type Band,
  bandLabels,
  commuteBand,
  companyLabel,
  groupJobs,
  layoutCompanies,
  markerZ,
  minutesText,
  placeLabel,
  titleOf,
} from "@/lib/jobMap"
import { K } from "@/lib/queryKeys"
import * as L from "@/vendor/leaflet/leaflet-src.esm.js"
import type { Posting } from "./JobRow"

export const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
const ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors'
const ITALY: L.LatLngTuple = [42.5, 12.5]

const BAND_CLASS: Record<Band, string> = {
  vicino: "bg-success text-background",
  medio: "bg-warning text-background",
  lontano: "bg-destructive text-background",
  ignoto: "bg-surface-3 text-foreground border border-border-strong",
}

type Chosen =
  | { kind: "place"; key: string }
  | { kind: "company"; point: MapPoint }
  | null

const NONE: MapPoint[] = []
const SHIFT_PX = 24 // spostamento a destra di un'azienda sovrapposta (layoutCompanies)

function pin(
  text: string,
  band: Band,
  square: boolean,
  selected: boolean,
  shift = 0,
) {
  const shape = square ? "rounded-[4px]" : "rounded-full"
  const ring = selected
    ? " ring-2 ring-primary ring-offset-2 ring-offset-background"
    : ""
  return L.divIcon({
    className: "",
    // solo numeri nel markup: nomi e luoghi vanno in aria-label con setAttribute, mai come HTML
    html: `<span class="flex size-7 items-center justify-center ${shape} font-mono text-xs font-medium shadow ${BAND_CLASS[band]}${ring}">${text}</span>`,
    iconSize: [28, 28],
    iconAnchor: [14 - shift * SHIFT_PX, 14],
  })
}

export default function JobsMap({
  profileId,
  jobs,
  maxMinutes,
  selectedId,
  onSelect,
}: {
  profileId: string
  /** Annunci visibili con i filtri attuali: la mappa mostra gli stessi dell'elenco. */
  jobs: JobWithMatch[]
  maxMinutes?: number | null
  selectedId: string | null
  onSelect: (id: string) => void
}) {
  const points = useQuery({
    queryKey: [K.jobs, profileId, "mappa"],
    queryFn: () =>
      JobmapService.jobMap({ path: { profile_id: profileId } }).then(
        (r) => r.data,
      ),
  })
  const [showCompanies, setShowCompanies] = useState(true)
  const [chosen, setChosen] = useState<Chosen>(null)
  const box = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layer = useRef<L.LayerGroup | null>(null)
  const fitted = useRef(false)
  const select = useRef(onSelect)
  select.current = onSelect

  const { places, missing } = useMemo(
    () => groupJobs(jobs, points.data?.jobs),
    [jobs, points.data],
  )
  // stesso array tra un render e l'altro: l'effetto dei punti riparte solo quando cambiano davvero
  const companies = useMemo(
    () => (showCompanies ? (points.data?.companies ?? NONE) : NONE),
    [showCompanies, points.data],
  )
  const labels = bandLabels(maxMinutes)

  useEffect(() => {
    if (!box.current) return
    const map = L.map(box.current, { scrollWheelZoom: true })
    map.attributionControl.setPrefix(false)
    L.tileLayer(TILE_URL, { maxZoom: 19, attribution: ATTRIBUTION }).addTo(map)
    map.setView(ITALY, 5)
    layer.current = L.layerGroup().addTo(map)
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
      layer.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    const group = layer.current
    if (!map || !group) return
    group.clearLayers()
    const all: L.LatLngTuple[] = []
    for (const p of places) {
      const band = commuteBand(p.minutes, maxMinutes)
      const count = p.jobs.length
      const selected = p.jobs.some((j) => j.job.id === selectedId)
      const m = L.marker([p.lat, p.lon], {
        icon: pin(
          p.minutes == null ? "?" : String(p.minutes),
          band,
          false,
          selected,
        ),
        keyboard: true,
        riseOnHover: true,
        zIndexOffset: markerZ(selected ? "scelto" : "annuncio"),
      })
        .on("click", () => {
          if (count === 1) {
            setChosen(null)
            select.current(p.jobs[0].job.id ?? "")
          } else setChosen({ kind: "place", key: p.key })
        })
        .addTo(group)
      const el = m.getElement()
      el?.setAttribute("aria-label", placeLabel(p, selectedId))
      // un solo annuncio: il punto è un interruttore come le righe dell'elenco
      if (count === 1) el?.setAttribute("aria-pressed", String(selected))
      all.push([p.lat, p.lon])
    }
    for (const { point: c, shift } of layoutCompanies(companies, places)) {
      const m = L.marker([c.lat, c.lon], {
        icon: pin(
          c.minutes == null ? "?" : String(c.minutes),
          commuteBand(c.minutes, maxMinutes),
          true,
          false,
          shift,
        ),
        keyboard: true,
        riseOnHover: true,
        zIndexOffset: markerZ("azienda"),
      })
        .on("click", () => setChosen({ kind: "company", point: c }))
        .addTo(group)
      m.getElement()?.setAttribute("aria-label", companyLabel(c))
      all.push([c.lat, c.lon])
    }
    if (!fitted.current && all.length && points.data) {
      fitted.current = true // solo la prima volta: poi la vista resta dove l'ha messa l'utente
      map.fitBounds(L.latLngBounds(all), { padding: [32, 32], maxZoom: 12 })
    }
  }, [places, companies, maxMinutes, selectedId, points.data])

  const place =
    chosen?.kind === "place"
      ? places.find((p) => p.key === chosen.key)
      : undefined

  if (points.error)
    return (
      <PageError
        what="la mappa"
        error={points.error}
        onRetry={() => points.refetch()}
      />
    )
  return (
    <section aria-label="Mappa degli annunci" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] text-foreground-secondary">
        <ul
          aria-label="Legenda"
          className="flex flex-wrap items-center gap-x-4 gap-y-1"
        >
          {(Object.keys(labels) as Band[]).map((b) => (
            <li key={b} className="flex items-center gap-1.5">
              <span
                aria-hidden
                className={`inline-block size-3 rounded-full ${BAND_CLASS[b]}`}
              />
              {labels[b]}
            </li>
          ))}
          <li className="flex items-center gap-1.5">
            <span
              aria-hidden
              className="inline-block size-3 rounded-[2px] border border-border-strong"
            />
            quadrato = azienda
          </li>
        </ul>
        <label className="ml-auto flex items-center gap-2">
          <input
            type="checkbox"
            checked={showCompanies}
            onChange={(e) => setShowCompanies(e.target.checked)}
          />
          Mostra le aziende
        </label>
      </div>
      <div
        ref={box}
        data-testid="mappa-annunci"
        className="h-[420px] overflow-hidden rounded-[10px] border bg-card lg:h-[calc(100dvh-320px)]"
      />
      <p className="text-[13px] text-muted-foreground" aria-live="polite">
        {points.isPending
          ? "Carico le posizioni…"
          : `${places.reduce((n, p) => n + p.jobs.length, 0)} annunci sulla mappa` +
            (missing
              ? ` · ${missing} senza posizione (da remoto o comune non riconosciuto)`
              : "") +
            ". Le tessere arrivano da OpenStreetMap, che riceve solo la zona che guardi."}
      </p>
      {place && (
        <div className="rounded-[10px] border bg-card p-3">
          <p className="mb-2 font-medium">
            {place.jobs.length} annunci a {place.place} ·{" "}
            {minutesText(place.minutes)}
          </p>
          <ul className="flex flex-col">
            {place.jobs.map((j) => (
              <li key={j.job.id}>
                <Button
                  variant="ghost"
                  className="w-full justify-start"
                  aria-pressed={j.job.id === selectedId}
                  onClick={() => select.current(j.job.id ?? "")}
                >
                  {titleOf(j)}
                  {(j.job.data as Posting | undefined)?.company
                    ? ` · ${(j.job.data as Posting).company}`
                    : ""}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {chosen?.kind === "company" && (
        <div className="flex flex-wrap items-center gap-3 rounded-[10px] border bg-card p-3">
          <span className="font-medium">{chosen.point.name || "Azienda"}</span>
          <span className="text-[13px] text-foreground-secondary">
            {[chosen.point.place, minutesText(chosen.point.minutes)]
              .filter(Boolean)
              .join(" · ")}
          </span>
          <Button asChild variant="link" className="ml-auto">
            <Link to="/aziende">Apri Aziende</Link>
          </Button>
        </div>
      )}
    </section>
  )
}
