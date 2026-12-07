// «Moduli imparati» (spec dell'invio §8): versione, stato, ultimo invio, conferma dei campi collegati dall'AI (§4.3,
// scelta 1C) e «Dimentica la ricetta». Senza moduli il riquadro non compare.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { AutoSendService, type FormRecipeOut } from "@/client"
import Box from "@/components/Box/Box"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { formatDate } from "@/lib/dates"
import { handleError } from "@/utils"

const STATUS: Record<string, string> = {
  nuova: "Nuovo",
  fidata: "Fidato",
  da_reimparare: "Da imparare di nuovo",
}

const KINDS: Record<string, string> = {
  cognome: "cognome",
  nome_completo: "nome e cognome",
  nome: "nome",
  email: "email",
  telefono: "telefono",
  citta: "città",
}

const KEY = ["form-recipes"]

function Recipe({ row }: { row: FormRecipeOut }) {
  const queryClient = useQueryClient()
  const { showErrorToast, showSuccessToast } = useCustomToast()
  const refresh = () => queryClient.invalidateQueries({ queryKey: KEY })
  const confirm = useMutation({
    mutationFn: () =>
      AutoSendService.sendConfirmFormMapping({ path: { recipe_id: row.id } }),
    onSuccess: () => showSuccessToast("Collegamenti confermati"),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const forget = useMutation({
    mutationFn: () =>
      AutoSendService.sendForgetFormRecipe({ path: { recipe_id: row.id } }),
    onSuccess: (res) => showSuccessToast(res.data.message),
    onError: handleError.bind(showErrorToast),
    onSettled: refresh,
  })
  const name = row.tenant ? `${row.ats} · ${row.tenant}` : `${row.ats} (base)`
  return (
    <li className="flex flex-col gap-2 border-b py-3 text-sm last:border-b-0">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="min-w-0 flex-1 font-medium break-all">{name}</span>
        <Badge variant="secondary">{STATUS[row.status] ?? row.status}</Badge>
        <span className="text-xs text-muted-foreground">
          versione {row.version} ·{" "}
          {row.last_ok_at
            ? `ultimo invio ${formatDate(row.last_ok_at)}`
            : "nessun invio riuscito"}
        </span>
        <Button
          size="sm"
          variant="ghost"
          disabled={forget.isPending}
          aria-label={`Dimentica la ricetta: ${name}`}
          onClick={() => forget.mutate()}
        >
          Dimentica la ricetta
        </Button>
      </div>
      {row.pending.length > 0 && (
        <div className="rounded-[10px] border border-warning p-3">
          <p className="font-medium">
            L'AI ha collegato questi campi: controllali, poi conferma.
          </p>
          <ul className="my-2 text-[13px] text-foreground-secondary">
            {row.pending.map((f) => (
              <li key={`${f.name}-${f.canonical}`}>
                «{f.name}» si compila con{" "}
                {KINDS[f.canonical] ?? f.canonical.replace(/_/g, " ")}
              </li>
            ))}
          </ul>
          <Button
            size="sm"
            disabled={confirm.isPending}
            onClick={() => confirm.mutate()}
          >
            Conferma i collegamenti
          </Button>
        </div>
      )}
    </li>
  )
}

export default function LearnedForms() {
  const recipes = useQuery({
    queryKey: KEY,
    queryFn: () => AutoSendService.sendListFormRecipes().then((r) => r.data),
  })
  if (!recipes.data?.length) return null
  return (
    <Box title="Moduli imparati" id="moduli-imparati">
      <ul className="flex flex-col px-4" data-testid="moduli-imparati">
        {recipes.data.map((row) => (
          <Recipe key={row.id} row={row} />
        ))}
      </ul>
    </Box>
  )
}
