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
  projects: "Progetti",
  volunteer: "Volontariato",
  publications: "Pubblicazioni",
  interests: "Interessi",
  references: "Referenze",
  custom: "Sezione libera",
}

function Row({
  id,
  shown,
  current,
  onSelect,
  onToggle,
}: {
  id: string
  shown: boolean
  current: boolean
  onSelect: () => void
  onToggle: (on: boolean) => void
}) {
  const { attributes, listeners, setNodeRef, transform, transition } =
    useSortable({ id })
  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`flex min-h-9 touch:min-h-11 items-center gap-2 rounded-md border px-2 text-sm ${current ? "border-primary bg-accent" : "bg-background"}`}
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
      <button
        type="button"
        className="min-h-9 touch:min-h-11 flex-1 text-left"
        aria-current={current ? "true" : undefined}
        onClick={onSelect}
      >
        {SECTION_LABEL[id]}
      </button>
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
  current,
  onSelect,
  onChange,
}: {
  order: string[]
  hidden: string[]
  current: string
  onSelect: (id: string) => void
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
      autoScroll={false} // dodici voci: lo scorrimento automatico farebbe saltare il punto di rilascio
      onDragEnd={end}
    >
      <SortableContext items={order} strategy={verticalListSortingStrategy}>
        <ul className="flex flex-col gap-1">
          {order.map((id) => (
            <Row
              key={id}
              id={id}
              shown={!hidden.includes(id)}
              current={id === current}
              onSelect={() => onSelect(id)}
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
