// F4, F13, A2: la conversazione vive nel layout, la domanda torna se l'invio fallisce, l'area è annunciata.
import { describe, expect, test } from "bun:test"
import { readFileSync } from "node:fs"
import { join } from "node:path"

import { chatConversation } from "../../src/components/Assistant/chatSession"

const SRC = join(import.meta.dir, "../../src")
const source = (p: string) => readFileSync(join(SRC, p), "utf8")
const has = (p: string, s: string | RegExp) =>
  typeof s === "string" ? source(p).includes(s) : s.test(source(p))

describe("sessione dell'assistente", () => {
  test("la conversazione vale solo per il profilo che l'ha aperta", () => {
    const s = { conversation: "c1", profileId: "p1" }
    expect(chatConversation(s, "p1")).toBe("c1")
    expect(chatConversation(s, "p2")).toBeNull()
    expect(chatConversation({ conversation: null, profileId: null }, "")).toBe(
      null,
    )
  })

  test("lo stato sta nel layout, non nel pannello che si smonta alla chiusura", () => {
    expect(has("routes/_layout.tsx", "useChatSession()")).toBe(true)
    expect(has("routes/_layout.tsx", /<ChatPanel session=/)).toBe(true)
    expect(
      has(
        "components/Assistant/ChatPanel.tsx",
        /\[conversation, setConversation\] = useState/,
      ),
    ).toBe(false)
  })

  test("invio fallito: la domanda torna nel campo", () => {
    expect(
      has(
        "components/Assistant/ChatPanel.tsx",
        /catch[\s\S]{0,200}restore\(question\)/,
      ),
    ).toBe(true)
  })

  test("messaggi in un'area annunciata che scorre all'ultima risposta", () => {
    const f = "components/Assistant/ChatPanel.tsx"
    expect(has(f, 'role="log"')).toBe(true)
    expect(has(f, "scrollTop")).toBe(true)
  })
})
