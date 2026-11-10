import {
  Brain,
  Briefcase,
  Building2,
  Cloud,
  Cpu,
  Factory,
  Folder,
  GitBranch,
  Globe,
  type LucideIcon,
  Mail,
  MapPin,
  Monitor,
  Plug,
  Puzzle,
  Search,
  Server,
  Shield,
  Tag,
  Wrench,
} from "lucide-react"

// Nomi delle icone usati nei file `catalog/*.yaml` e nei cataloghi del backend.
const ICONS: Record<string, LucideIcon> = {
  brain: Brain,
  briefcase: Briefcase,
  building: Building2,
  cloud: Cloud,
  cpu: Cpu,
  factory: Factory,
  folder: Folder,
  github: GitBranch,
  globe: Globe,
  mail: Mail,
  "map-pin": MapPin,
  monitor: Monitor,
  plug: Plug,
  puzzle: Puzzle,
  search: Search,
  server: Server,
  shield: Shield,
  wrench: Wrench,
}

export default function CatalogIcon({ name }: { name?: string | null }) {
  const Icon = (name && ICONS[name]) || Tag
  return <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
}
