import { Link } from "@tanstack/react-router"

import type { Profile } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import AnswerBank from "./AnswerBank"
import Contacts from "./Contacts"
import Findings from "./Findings"
import SheetDetails from "./SheetDetails"

export default function ProfileSheet({ profile }: { profile: Profile }) {
  const id = profile.id ?? ""
  return (
    <Card>
      <CardHeader>
        <CardTitle>Il tuo profilo</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Findings profileId={id} />
        <Contacts profileId={id} />
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted/50 p-3">
          <div className="text-sm">
            <div className="font-semibold">Preferenze di ricerca</div>
            <div className="text-muted-foreground">
              Tutte facoltative: lascia vuoto per nessun limite.
            </div>
          </div>
          <Button asChild variant="outline">
            <Link to="/preferenze">Modifica preferenze</Link>
          </Button>
        </div>
        <AnswerBank profileId={id} />
        <SheetDetails
          sheet={profile.sheet ?? {}}
          profileId={id}
          profileName={profile.name}
        />
      </CardContent>
    </Card>
  )
}
