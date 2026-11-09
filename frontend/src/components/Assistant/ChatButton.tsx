import { MessageCircle } from "lucide-react"

import ChatPanel from "@/components/Assistant/ChatPanel"
import { Button } from "@/components/ui/button"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"

/** Icona 💬 in basso a destra su ogni pagina (spec §9). */
export default function ChatButton() {
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button
          size="icon"
          aria-label="Apri assistente"
          className="fixed right-6 bottom-6 z-20 size-12 rounded-full shadow-lg"
        >
          <MessageCircle />
        </Button>
      </SheetTrigger>
      <SheetContent className="w-full p-4 sm:max-w-md">
        <SheetTitle className="sr-only">Assistente</SheetTitle>
        <SheetDescription className="sr-only">
          Chat di aiuto di SearchJob
        </SheetDescription>
        <ChatPanel />
      </SheetContent>
    </Sheet>
  )
}
