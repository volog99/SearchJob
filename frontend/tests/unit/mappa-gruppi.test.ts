// La copia di Leaflet.markercluster (src/vendor) funziona con la copia di Leaflet: punti vicini in un gruppo con
// etichetta nostra, punto lontano da solo, tutti separati dallo zoom scelto.
import { afterAll, expect, test } from "bun:test"

import { CLUSTER_OPTIONS } from "../../src/lib/jobMap"
import { registerDom, unregisterDom } from "./dom"

afterAll(unregisterDom)

test("i punti vicini fanno gruppo da lontano e si separano da vicino", async () => {
  registerDom()
  const L = await import("../../src/vendor/leaflet/leaflet-src.esm.js")
  const { MarkerClusterGroup } = await import(
    "../../src/vendor/leaflet.markercluster/leaflet.markercluster.js"
  )
  const box = document.createElement("div")
  Object.defineProperty(box, "clientWidth", { value: 600 })
  Object.defineProperty(box, "clientHeight", { value: 400 })
  document.body.appendChild(box)
  const map = L.map(box)
  L.tileLayer("data:,{z}{x}{y}", { maxZoom: 19 }).addTo(map)
  map.setView([45.55, 9.25], 6)
  const group = new MarkerClusterGroup({
    ...CLUSTER_OPTIONS,
    clusterLabel: (c) => `Gruppo di ${c.getAllChildMarkers().length}`,
  })
  group.addTo(map)
  const markers = [
    L.marker([45.58, 9.27]),
    L.marker([45.53, 9.23]),
    L.marker([45.55, 12.5]),
  ]
  for (const m of markers) m.addTo(group)

  const near = () =>
    markers.slice(0, 2).map((m) => Boolean(m.getElement()?.isConnected))
  expect(box.querySelector('[aria-label="Gruppo di 2"]')).not.toBeNull()
  expect(near()).toEqual([false, false])

  // clic sul gruppo, anche se i due punti non si separano prima dello zoom limite: si ingrandisce
  box
    .querySelector<HTMLElement>('[aria-label="Gruppo di 2"]')
    ?.dispatchEvent(new MouseEvent("click", { bubbles: true }))
  await new Promise((r) => setTimeout(r, 400))
  expect(map.getZoom()).toBeGreaterThanOrEqual(10)
  expect(box.querySelector('[aria-label^="Gruppo"]')).toBeNull()
  expect(near()).toEqual([true, true])
  map.remove()
})
