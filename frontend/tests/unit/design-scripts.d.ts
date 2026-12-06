// Tipi dei script di scripts/design/*.mjs importati dai test unitari.
declare module "*/design/contrasti.mjs" {
  export type Riga = {
    label: string
    a: string
    b: string
    r: number
    min: number
    ok: boolean
  }
  export const PAIRS: [string, string, string, number][]
  export function readTokens(css: string): Record<string, string>
  export function misura(
    tokens: Record<string, string>,
    pairs?: [string, string, string, number][],
  ): { missing: string[]; rows: Riga[]; bad: number }
}
declare module "*/design/colori.mjs" {
  export function scan(srcDir: string): {
    violations: { file: string; line: number; regola: string; testo: string }[]
    exceptions: { file: string; line: number; motivo: string }[]
  }
  export function nuove<T extends { file: string; regola: string }>(
    violations: T[],
    base: string[],
  ): T[]
}
