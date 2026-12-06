// Portali di cui SearchJob riconosce gli avvisi email (chiavi = `portale` di `email_alert.SENDERS`).
export const EMAIL_PORTALS: Record<string, string> = {
  linkedin: "LinkedIn",
  indeed: "Indeed",
  subito: "Subito",
  jobrapido: "Jobrapido",
}

export const EMAIL_AGENCIES: Record<string, string> = {
  randstad: "Randstad",
  adecco: "Adecco",
  gigroup: "Gi Group",
  manpower: "Manpower",
}

const list = (names: string[]) =>
  names.length < 2
    ? names.join("")
    : `${names.slice(0, -1).join(", ")} e ${names[names.length - 1]}`

export const portalsSentence = () =>
  `${list(Object.values(EMAIL_PORTALS))} e delle agenzie ${list(Object.values(EMAIL_AGENCIES))}`
