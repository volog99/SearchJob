// Ordine delle sezioni del CV, trascinabile (dnd-kit sortable), con l'interruttore «mostrata/nascosta».
import {
  closestCenter,
  DndContext,
  type DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core"
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable"
import { CSS } from "@dnd-kit/utilities"
import { GripVertical } from "lucide-react"

import { Switch } from "@/components/ui/switch"

export const SECTION_LABEL: Record<string, string> = {
  summary: "Profilo",
  skills: "Competenze",
  work: "Esperienza professionale",
  education: "Istruzione e formazione",
  certs: "Patenti, attestati e certificazioni",
  languages: "Lingue",
}

function Row({
  id,
  shown,
  onToggle,
}: {
  id: string
  shown: boolean
  onToggle: (on: boolean) => void
}) {
  const { attributes, listeners, setNodeRef, transform, transition } =
    useSortable({ id })
  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className="flex min-h-11 items-center gap-2 rounded-md border bg-background px-2 text-sm"
      data-testid="sezione-cv"
    >
      <button
        type="button"
        className="cursor-grab text-muted-foreground"
        aria-label={`Sposta ${SECTION_LABEL[id]}`}
        {...attributes}
        {...listeners}
      >
        <GripVertical className="size-4" />
      </button>
      <span className="flex-1">{SECTION_LABEL[id]}</span>
      <Switch
        checked={shown}
        onCheckedChange={onToggle}
        aria-label={`Mostra ${SECTION_LABEL[id]}`}
      />
    </li>
  )
}

export default function SectionOrder({
  order,
  hidden,
  onChange,
}: {
  order: string[]
  hidden: string[]
  onChange: (order: string[], hidden: string[]) => void
}) {
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    }),
  )
  const end = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return
    const from = order.indexOf(String(active.id))
    const to = order.indexOf(String(over.id))
    onChange(arrayMove(order, from, to), hidden)
  }
  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      autoScroll={false} // sei voci: lo scorrimento automatico farebbe saltare il punto di rilascio
      onDragEnd={end}
    >
      <SortableContext items={order} strategy={verticalListSortingStrategy}>
        <ul className="flex flex-col gap-1">
          {order.map((id) => (
            <Row
              key={id}
              id={id}
              shown={!hidden.includes(id)}
              onToggle={(on) =>
                onChange(
                  order,
                  on ? hidden.filter((h) => h !== id) : [...hidden, id],
                )
              }
            />
          ))}
        </ul>
      </SortableContext>
    </DndContext>
  )
}
