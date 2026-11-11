// Sessione dell'assistente tenuta nel layout (F4): chiudendo il pannello la conversazione resta.
import { useState } from "react"

export type ChatState = {
  conversation: string | null
  profileId: string | null
}

/** La conversazione aperta, solo se appartiene al profilo attivo. */
export const chatConversation = (s: ChatState, profileId?: string | null) =>
  s.conversation && s.profileId === (profileId ?? null) ? s.conversation : null

export function useChatSession() {
  const [state, setState] = useState<ChatState>({
    conversation: null,
    profileId: null,
  })
  const [draft, setDraft] = useState("") // domanda scritta e non inviata
  return { state, setState, draft, setDraft }
}

export type ChatSession = ReturnType<typeof useChatSession>
