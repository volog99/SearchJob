import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type ContactReminder, ContactsService } from "@/client"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

const at9 = (d: Date) => {
  d.setHours(9, 0, 0, 0)
  return d.toISOString()
}

/** Promemoria: «Per oggi», «Richiama il…» (data), «Scrivi tra 2 settimane». */
export default function Reminders({
  contactId,
  items,
}: {
  contactId: string
  items: ContactReminder[]
}) {
  const [text, setText] = useState("")
  const [date, setDate] = useState("")
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: [K.contact, contactId] })
  const add = useMutation({
    mutationFn: (due: string) =>
      ContactsService.addReminder({
        path: { contact_id: contactId },
        body: { due_at: due, text: text || "Ricontattare" },
      }),
    onSuccess: () => {
      setText("")
      refresh()
    },
    onError: handleError.bind(showErrorToast),
  })
  const update = useMutation({
    mutationFn: ({ id, done }: { id: string; done: boolean }) =>
      ContactsService.updateReminder({
        path: { reminder_id: id },
        body: { done },
      }),
    onSuccess: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      ContactsService.deleteReminder({ path: { reminder_id: id } }),
    onSuccess: refresh,
  })
  const twoWeeks = new Date()
  twoWeeks.setDate(twoWeeks.getDate() + 14)
  return (
    <section className="flex flex-col gap-2">
      <h3 className="font-semibold">Promemoria</h3>
      {items.map((r) => (
        <div key={r.id} className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            aria-label={`Fatto: ${r.text}`}
            checked={r.done ?? false}
            onChange={(e) =>
              update.mutate({ id: r.id ?? "", done: e.target.checked })
            }
          />
          <span className={r.done ? "line-through text-muted-foreground" : ""}>
            {formatDate(r.due_at)} — {r.text}
          </span>
          <Button
            disabled={remove.isPending}
            size="sm"
            variant="ghost"
            aria-label={`Elimina promemoria ${r.text}`}
            onClick={() => remove.mutate(r.id ?? "")}
          >
            ✕
          </Button>
        </div>
      ))}
      <Input
        aria-label="Testo del promemoria"
        placeholder="Es. richiamare per il colloquio"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button
          disabled={add.isPending}
          size="sm"
          variant="outline"
          onClick={() => add.mutate(new Date().toISOString())}
        >
          Per oggi
        </Button>
        <Button
          disabled={add.isPending}
          size="sm"
          variant="outline"
          onClick={() => add.mutate(at9(twoWeeks))}
        >
          Scrivi tra 2 settimane
        </Button>
        <Input
          type="date"
          aria-label="Richiama il"
          className="w-40"
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
        <Button
          size="sm"
          variant="outline"
          disabled={!date}
          onClick={() => add.mutate(at9(new Date(`${date}T00:00:00`)))}
        >
          Richiama il…
        </Button>
      </div>
    </section>
  )
}
