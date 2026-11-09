import {
  Briefcase,
  Building2,
  Cloud,
  Cpu,
  Factory,
  Globe,
  type LucideIcon,
  Mail,
  MapPin,
  Monitor,
  Plug,
  Puzzle,
  Server,
  Shield,
  Tag,
} from "lucide-react"

// Nomi delle icone usati nei file `catalog/*.yaml` e nei cataloghi del backend.
const ICONS: Record<string, LucideIcon> = {
  briefcase: Briefcase,
  building: Building2,
  cloud: Cloud,
  cpu: Cpu,
  factory: Factory,
  globe: Globe,
  mail: Mail,
  "map-pin": MapPin,
  monitor: Monitor,
  plug: Plug,
  puzzle: Puzzle,
  server: Server,
  shield: Shield,
}

export default function CatalogIcon({ name }: { name?: string | null }) {
  const Icon = (name && ICONS[name]) || Tag
  return <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
}
