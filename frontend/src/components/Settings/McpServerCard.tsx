import { useQuery } from "@tanstack/react-query"
import { Copy } from "lucide-react"

import { McpService } from "@/client"
import { Button } from "@/components/ui/button"
import { useCopyToClipboard } from "@/hooks/useCopyToClipboard"
import { K } from "@/lib/queryKeys"

/** SearchJob come server MCP (spec connettori C §2.3): la voce da incollare in `claude_desktop_config.json`. */
export default function McpServerCard() {
  const config = useQuery({
    queryKey: [K.mcpConfig],
    queryFn: () => McpService.mcpConfig().then((r) => r.data),
    staleTime: Number.POSITIVE_INFINITY,
  })
  const [copied, copy] = useCopyToClipboard()
  const text = config.data ? JSON.stringify(config.data.config, null, 2) : ""

  return (
    <section className="flex flex-col gap-3" aria-labelledby="mcp-server">
      <h3 id="mcp-server" className="font-semibold">
        SearchJob in Claude Desktop
      </h3>
      <p className="text-muted-foreground">
        Copia questa voce in <code>claude_desktop_config.json</code> (in Claude
        Desktop: Impostazioni → Sviluppatore → Modifica configurazione) e
        riavvia Claude Desktop. I tuoi dati arrivano mascherati; candidature e
        solleciti partono solo dopo il tuo sì.
      </p>
      {text && (
        <pre className="overflow-x-auto rounded-md border bg-muted p-2 text-xs">
          {text}
        </pre>
      )}
      <Button
        className="self-start"
        disabled={!text}
        size="sm"
        variant="outline"
        onClick={() => copy(text)}
      >
        <Copy className="size-4" /> {copied ? "Copiata" : "Copia"}
      </Button>
    </section>
  )
}
