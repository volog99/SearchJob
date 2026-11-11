import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { AgentErrorsService } from "@/client"
import Technical from "@/components/Common/Technical"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import useCustomToast from "@/hooks/useCustomToast"
import { K } from "@/lib/queryKeys"
import { handleError } from "@/utils"

/** Riquadro «Regole attive»: per ruolo quante regole, i token aggiunti a ogni chiamata, «Disattiva». */
export default function RulesPanel({ admin }: { admin: boolean }) {
  const queryClient = useQueryClient()
  const { showErrorToast } = useCustomToast()
  const rules = useQuery({
    queryKey: [K.agentErrors, "rules"],
    queryFn: () => AgentErrorsService.listRoleRules().then((r) => r.data),
  })
  const deactivate = useMutation({
    mutationFn: (id: string) =>
      AgentErrorsService.deactivateRule({ path: { rule_id: id } }),
    onError: handleError.bind(showErrorToast),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: [K.agentErrors] }),
  })
  const roles = rules.data ?? []
  return (
    <Card data-testid="regole-attive">
      <CardHeader>
        <CardTitle>Regole attive</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        {roles.length === 0 && (
          <p className="text-muted-foreground">Nessuna regola attiva.</p>
        )}
        {roles.map((r) => (
          <div key={r.role} className="flex flex-col gap-1">
            <p className="font-medium">
              {r.role}{" "}
              <span className="font-normal text-muted-foreground">
                · {r.count} {r.count === 1 ? "regola" : "regole"}
                <Technical>
                  {" "}
                  · circa {r.tokens} token in più a ogni chiamata
                </Technical>
              </span>
            </p>
            {r.rules.map((rule) => (
              <div key={rule.id} className="flex items-start gap-2">
                <span className="flex-1">{rule.text}</span>
                {admin && (
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={deactivate.isPending}
                    onClick={() => deactivate.mutate(rule.id)}
                  >
                    Disattiva
                  </Button>
                )}
              </div>
            ))}
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
