// Istruzioni di lettura: ciò che ha imparato, in parole. I selettori stanno solo nei dettagli tecnici.
import Technical from "@/components/Common/Technical"
import { type RecipeView, recipeLines } from "./learnState"

export default function LearnRecipe({
  recipe,
}: {
  recipe: RecipeView | null | undefined
}) {
  const lines = recipeLines(recipe)
  return (
    <section aria-label="Istruzioni di lettura" className="flex flex-col gap-1">
      <h3 className="text-sm font-semibold">Istruzioni di lettura</h3>
      {lines.length === 0 ? (
        <p className="text-[13px] text-muted-foreground">
          Si compila mentre leggo.
        </p>
      ) : (
        <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-1 text-[13px]">
          {lines.map((l) => (
            <div key={l.label} className="contents">
              <dt className="text-muted-foreground">{l.label}</dt>
              <dd>
                {l.text}
                <Technical>
                  {l.css && (
                    <code className="ml-2 font-mono text-xs break-all">
                      {l.css}
                    </code>
                  )}
                </Technical>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}
