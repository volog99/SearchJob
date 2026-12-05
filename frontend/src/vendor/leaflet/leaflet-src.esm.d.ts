// Tipi minimi scritti a mano per la parte di Leaflet 1.9.4 usata dalla mappa degli annunci (niente @types/leaflet:
// nessuna dipendenza nuova). Si aggiungono qui solo le funzioni che il progetto chiama davvero.
export type LatLngTuple = [number, number]

export interface LatLngBounds {
  isValid(): boolean
}

export interface Layer {
  addTo(target: Map | LayerGroup): this
  remove(): this
}

export interface Map {
  setView(center: LatLngTuple, zoom: number): this
  fitBounds(bounds: LatLngBounds, options?: { padding?: [number, number]; maxZoom?: number; animate?: boolean }): this
  invalidateSize(): this
  getZoom(): number
  remove(): this
  attributionControl: { setPrefix(prefix: string | false): unknown }
}

export interface LayerGroup extends Layer {
  clearLayers(): this
}

export interface DivIcon {
  readonly options: unknown
}

export interface Marker extends Layer {
  on(event: "click" | "add", fn: () => void): this
  getElement(): HTMLElement | undefined
}

export interface TileLayerOptions {
  attribution?: string
  maxZoom?: number
  minZoom?: number
  referrerPolicy?: ReferrerPolicy | false
}

export function map(
  element: HTMLElement,
  options?: { zoomControl?: boolean; attributionControl?: boolean; scrollWheelZoom?: boolean },
): Map
export function tileLayer(url: string, options?: TileLayerOptions): Layer
export function layerGroup(): LayerGroup
export function marker(
  at: LatLngTuple,
  options?: { icon?: DivIcon; keyboard?: boolean; title?: string; riseOnHover?: boolean; zIndexOffset?: number },
): Marker
export function divIcon(options: {
  className?: string
  html?: string
  iconSize?: [number, number]
  iconAnchor?: [number, number]
}): DivIcon
export function latLngBounds(points: LatLngTuple[]): LatLngBounds
