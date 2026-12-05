// Tipi minimi scritti a mano per la parte di Leaflet.markercluster 2.0.0 usata dalla mappa degli annunci.
import type {
  DivIcon,
  LayerGroup,
  Map,
  Marker,
} from "../leaflet/leaflet-src.esm.js"

export interface MarkerCluster {
  getAllChildMarkers(): Marker[]
}

export class MarkerClusterGroup implements LayerGroup {
  constructor(options?: {
    animate?: boolean
    maxClusterRadius?: number
    disableClusteringAtZoom?: number
    showCoverageOnHover?: boolean
    spiderfyOnMaxZoom?: boolean
    iconCreateFunction?: (cluster: MarkerCluster) => DivIcon
    clusterLabel?: (cluster: MarkerCluster) => string
  })
  addTo(target: Map | LayerGroup): this
  remove(): this
  clearLayers(): this
}
