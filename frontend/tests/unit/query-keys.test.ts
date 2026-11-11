// F1, F11: chiavi di cache in un solo modulo; refreshProfile aggiorna anche la «Scheda personale».
import { describe, expect, test } from "bun:test"
import { readdirSync, readFileSync, statSync } from "node:fs"
import { join } from "node:path"
import { QueryClient } from "@tanstack/react-query"

import {
  PROFILES_KEY,
  profileKey,
  refreshProfile,
} from "../../src/lib/queryKeys"

const files = (dir: string): string[] =>
  readdirSync(dir).flatMap((n) => {
    const p = join(dir, n)
    if (statSync(p).isDirectory()) return n === "client" ? [] : files(p)
    return /\.tsx?$/.test(n) ? [p] : []
  })

describe("chiavi di cache del profilo", () => {
  test("refreshProfile invalida l'elenco dei profili e i dati del profilo", async () => {
    const qc = new QueryClient()
    qc.setQueryData(PROFILES_KEY, [{ id: "p1" }])
    qc.setQueryData(profileKey("p1", "answers"), [])
    qc.setQueryData(profileKey("p2", "answers"), [])
    await refreshProfile(qc, "p1")
    expect(qc.getQueryState(PROFILES_KEY)?.isInvalidated).toBe(true)
    expect(qc.getQueryState(profileKey("p1", "answers"))?.isInvalidated).toBe(
      true,
    )
    expect(qc.getQueryState(profileKey("p2", "answers"))?.isInvalidated).toBe(
      false,
    )
  })

  test("profilo vuoto: refreshProfile non rompe nulla", async () => {
    const qc = new QueryClient()
    await refreshProfile(qc, "")
    await refreshProfile(qc, null)
  })

  test("nessuna chiave del profilo scritta a mano nei componenti", () => {
    const src = join(import.meta.dir, "../../src")
    const bad = files(src)
      .filter((f) => !f.endsWith("queryKeys.ts"))
      .flatMap((f) =>
        readFileSync(f, "utf8")
          .split("\n")
          .map((l, i) => [f, i + 1, l] as const)
          .filter(([, , l]) =>
            /\["profiles?"|queryKey: \["(answers|suggestions|gaps)"/.test(l),
          ),
      )
      .map(([f, n]) => `${f.replace(src, "")}:${n}`)
    expect(bad).toEqual([])
  })

  test("nessuna chiave radice scritta a mano: tutte da K (F1)", () => {
    const src = join(import.meta.dir, "../../src")
    const bad = files(src)
      .filter((f) => !f.endsWith("queryKeys.ts") && !f.includes("/client/"))
      .filter((f) =>
        /(queryKey:|QueryData(<[^>]*>)?\()\s*\[\s*"[a-z]/.test(
          readFileSync(f, "utf8"),
        ),
      )
      .map((f) => f.replace(src, ""))
    expect(bad).toEqual([])
  })
})
