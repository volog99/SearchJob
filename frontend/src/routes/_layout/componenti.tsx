// Tavola dei componenti base (spec grafica 2026-11-10 §3): visibile solo con «dettagli tecnici» accesi.
import { createFileRoute, Navigate } from "@tanstack/react-router"
import { Inbox, Search } from "lucide-react"
import { type ReactNode, useState } from "react"
import { toast } from "sonner"
import Box from "@/components/Box/Box"
import CountUp from "@/components/Common/CountUp"
import { DataTable } from "@/components/Common/DataTable"
import EmptyState from "@/components/Common/EmptyState"
import PageHeader from "@/components/Common/PageHeader"
import { PageLoading } from "@/components/Common/PageState"
import Phases from "@/components/Common/Phases"
import SaveIndicator from "@/components/Common/SaveIndicator"
import StatusBadge from "@/components/Common/StatusBadge"
import LevelPicker from "@/components/Levels/LevelPicker"
import { useAppSettings } from "@/components/Settings/useAppSettings"
import {
  Alert,
  AlertAction,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Progress, Ring } from "@/components/ui/progress"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import Quadrant from "@/components/Vote/Quadrant"
import VoteThresholdPicker from "@/components/Vote/VoteThresholdPicker"
import {
  DEFAULT_VOTE_THRESHOLD,
  minScoreForVote,
  voteFromScore,
  voteLabel,
} from "@/lib/vote"

export const Route = createFileRoute("/_layout/componenti")({
  component: ComponentsPage,
  head: () => ({ meta: [{ title: "Componenti - SearchJob" }] }),
})

type Row = { name: string; status: string; n: number }
const ROWS: Row[] = [
  { name: "Sviluppatore frontend", status: "inviata", n: 3 },
  { name: "Analista dati", status: "colloquio", n: 1 },
  { name: "Tecnico di rete", status: "rifiutata", n: 0 },
]
const COLUMNS = [
  { accessorKey: "name", header: "Annuncio" },
  {
    accessorKey: "status",
    header: "Stato",
    cell: ({ row }: { row: { original: Row } }) => (
      <StatusBadge status={row.original.status} />
    ),
  },
  { accessorKey: "n", header: "Eventi" },
]

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card title={title}>
      <CardContent className="flex flex-wrap items-center gap-3">
        {children}
      </CardContent>
    </Card>
  )
}

function ComponentsPage() {
  const settings = useAppSettings().data
  const [count, setCount] = useState(1234)
  const [threshold, setThreshold] = useState(DEFAULT_VOTE_THRESHOLD)
  const [level, setLevel] = useState(2)
  if (!settings) return <PageLoading />
  if (!settings.show_technical) return <Navigate to="/" />
  return (
    <div className="animate-fade-in">
      <PageHeader
        title="Componenti"
        subtitle="Tavola dei pezzi base: serve per controllare la grafica, non per lavorare."
        actions={<Button size="sm">Azione</Button>}
      />
      <div className="flex flex-col gap-4">
        <Section title="Pulsanti">
          <Button>Primario</Button>
          <Button variant="outline">Secondario</Button>
          <Button variant="ghost">Fantasma</Button>
          <Button variant="destructive">Elimina</Button>
          <Button variant="link">Collegamento</Button>
          <Button size="sm">Piccolo</Button>
          <Button size="lg">Grande</Button>
          <Button disabled>Disattivato</Button>
          <Button pending pendingLabel="In attesa…">
            In attesa
          </Button>
          <Button size="icon" aria-label="Cerca">
            <Search />
          </Button>
        </Section>
        <Section title="Campi">
          <Input placeholder="Testo" aria-label="Testo" className="w-60" />
          <Input
            aria-label="Con errore"
            aria-invalid="true"
            defaultValue="Valore non valido"
            className="w-60"
          />
          <Input
            disabled
            aria-label="Disattivato"
            placeholder="Disattivato"
            className="w-60"
          />
          <Select defaultValue="a">
            <SelectTrigger aria-label="Scelta" className="w-48">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="a">Prima voce</SelectItem>
              <SelectItem value="b">Seconda voce</SelectItem>
            </SelectContent>
          </Select>
        </Section>
        <Section title="Badge">
          <Badge>Predefinito</Badge>
          <Badge tone="neutral">Neutro</Badge>
          <Badge tone="info">Informazione</Badge>
          <Badge tone="success">Riuscito</Badge>
          <Badge tone="warning">Attenzione</Badge>
          <Badge tone="destructive">Errore</Badge>
          <Badge tone="ai">Generato dall'AI</Badge>
          <Badge variant="count">12</Badge>
          <Badge variant="outline">Contorno</Badge>
          <StatusBadge status="preparazione" />
          <StatusBadge status="inviata" />
          <StatusBadge status="colloquio" />
          <StatusBadge status="offerta" />
          <StatusBadge status="rifiutata" />
          <StatusBadge status="serve_intervento" />
        </Section>
        <Card title="Righe e linguette">
          <CardContent className="flex flex-col gap-4">
            <Tabs defaultValue="a" variant="underline">
              <TabsList>
                <TabsTrigger value="a">Tutti</TabsTrigger>
                <TabsTrigger value="b">Nuovi</TabsTrigger>
                <TabsTrigger value="c">Salvati</TabsTrigger>
              </TabsList>
            </Tabs>
            <Tabs defaultValue="a">
              <TabsList>
                <TabsTrigger value="a">Elenco</TabsTrigger>
                <TabsTrigger value="b">Mappa</TabsTrigger>
              </TabsList>
            </Tabs>
            <DataTable columns={COLUMNS} data={ROWS} />
          </CardContent>
        </Card>
        <Card title="Avvisi e stato vuoto">
          <CardContent className="flex flex-col gap-3">
            <Alert>
              <AlertTitle>Avviso neutro</AlertTitle>
              <AlertDescription>
                Una riga che spiega cosa succede.
              </AlertDescription>
            </Alert>
            <Alert variant="warning">
              <AlertTitle>Serve un intervento</AlertTitle>
              <AlertDescription>
                Il connettore chiede una conferma.
              </AlertDescription>
              <AlertAction>
                <Button size="sm" variant="outline">
                  Apri
                </Button>
              </AlertAction>
            </Alert>
            <Alert variant="destructive">
              <AlertTitle>Invio non riuscito</AlertTitle>
              <AlertDescription>Il server non ha risposto.</AlertDescription>
            </Alert>
            <EmptyState
              icon={<Inbox />}
              title="Nessuna candidatura"
              description="Quando ne invii una compare qui."
              action={<Button size="sm">Cerca annunci</Button>}
            />
          </CardContent>
        </Card>
        <Card title="Caricamento e avanzamento">
          <CardContent className="flex flex-col gap-4">
            <div className="flex flex-col gap-2">
              <Skeleton delay={0} className="h-4 w-2/3" />
              <Skeleton delay={0} className="h-4 w-1/2" />
            </div>
            <Progress value={40} label="Analizzo l'annuncio" />
            <Progress indeterminate label="Cerco nuovi annunci" />
            <div className="flex items-center gap-3 text-sm">
              <Ring /> <Ring size={20} value={65} /> anelli 16 e 20 px
            </div>
            <Phases
              items={[
                {
                  label: "Lettura del profilo",
                  state: "done",
                  detail: "0,01 €",
                },
                { label: "Confronto con l'annuncio", state: "running" },
                { label: "Scrittura della lettera", state: "pending" },
                {
                  label: "Verifica di fedeltà",
                  state: "error",
                  detail: "fallita",
                },
              ]}
            />
          </CardContent>
        </Card>
        <Card title="Voto e quadrante">
          <CardContent className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center gap-3">
              {Array.from({ length: 10 }, (_, i) => (
                <Quadrant key={`q-${i}`} vote={i + 1} size={20} />
              ))}
              <Quadrant vote={voteFromScore(87)} size={64} />
              <span className="text-foreground-secondary text-sm">
                20 px in riga, 64 px nel dettaglio (87 punti = voto 9)
              </span>
            </div>
            <VoteThresholdPicker value={threshold} onChange={setThreshold} />
            <p className="text-foreground-secondary text-sm" aria-live="polite">
              Avvisi da voto {threshold}: {voteLabel(threshold)} (da{" "}
              {minScoreForVote(threshold)} punti).
            </p>
          </CardContent>
        </Card>
        <Box title="Criteri e pesi" bodyClassName="grid gap-3 p-4">
          <LevelPicker
            label="Quanto conta lo stipendio"
            points={[0, 5, 10, 20]}
            sign="+"
            value={level}
            onChange={setLevel}
          />
          <LevelPicker
            label="Quanto toglie un contratto diverso"
            points={[0, 3, 5, 10]}
            sign="−"
            value={2}
            onChange={() => {}}
          />
          <LevelPicker
            label="Requisito obbligatorio mancante"
            points={[100, 70, 50, 30]}
            sign="tetto"
            value={0}
            onChange={() => {}}
          />
        </Box>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Box title="Solleciti e scadenze" bodyClassName="p-4 text-sm">
            Ghiaccio: tempo e scadenze.
          </Box>
          <Box title="Soglia" bodyClassName="p-4 text-sm">
            Salvia: valutazione.
          </Box>
          <Box title="Fonti" bodyClassName="p-4 text-sm">
            Sabbia: ricerche e fonti.
          </Box>
          <Box title="Senza tinta" bodyClassName="p-4 text-sm">
            Grafite: tutto il resto.
          </Box>
        </div>
        <Section title="Salvataggio e avvisi in basso">
          <SaveIndicator status="saving" />
          <SaveIndicator
            status="saved"
            savedAt={new Date(2026, 11, 6, 14, 32)}
            onUndo={() => toast.info("Ultima modifica annullata")}
          />
          <SaveIndicator
            status="error"
            reason="nuovo tentativo tra poco"
            onRetry={() => {}}
          />
          <Button
            variant="outline"
            size="sm"
            onClick={() => toast.success("Impostazione salvata")}
          >
            Mostra un avviso
          </Button>
        </Section>
        <Section title="Numero che sale">
          <span className="text-2xl font-semibold" data-testid="conteggio">
            <CountUp value={count} />
          </span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setCount((c) => c + 567)}
          >
            Aggiungi
          </Button>
        </Section>
      </div>
    </div>
  )
}
