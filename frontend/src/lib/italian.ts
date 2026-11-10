// Testi in italiano comuni alle pagine: plurali (date e orari in lib/dates.ts).

/** «1 contatto», «2 contatti», «0 contatti». */
export const plural = (n: number, one: string, many: string) =>
  `${n} ${n === 1 ? one : many}`
