// Voci del contratto letto: stato, dato, frase citata dal documento, regola con la fonte. Il consiglio finale
// (CAF, sindacato, consulente del lavoro) si vede sempre.
import type { ContractReview } from "@/client"
import { Badge } from "@/components/ui/badge"
import { formatDate } from "@/lib/dates"
import { countLine, STATUS, sortedItems } from "./contractRows"

export default function ContractItems({ review }: { review: ContractReview }) {
  const items = sortedItems(review.items)
  return (
    <div className="grid gap-3">
      <p className="text-[13px] text-muted-foreground">
        «{review.document_name}», letto il {formatDate(review.created_at)}
        {review.analyzed_on === "pc"
          ? " sul PC"
          : review.analyzed_on === "cloud"
            ? " con l'AI in cloud (dati personali nascosti)"
            : ""}
        {" · "}
        {countLine(review.items)}
      </p>
      {review.truncated && (
        <p className="rounded-md border border-warning bg-warning-soft p-3 text-[13px]">
          Il documento è molto lungo: ho letto solo la prima parte. Le voci che
          non trovo lì sono «Da controllare»: cercale nel resto del testo.
        </p>
      )}
      <ul className="divide-y divide-row-divider rounded-md border">
        {items.map((item) => (
          <li
            key={item.name}
            data-status={item.status}
            className="grid gap-1 px-3 py-2"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{item.label}</span>
              <Badge tone={STATUS[item.status].tone}>
                {STATUS[item.status].label}
              </Badge>
              {item.value && (
                <span className="text-sm text-foreground-secondary">
                  {item.value}
                </span>
              )}
            </div>
            {item.quote && (
              <blockquote className="border-l-2 pl-2 text-[13px] italic text-muted-foreground">
                «{item.quote}»
              </blockquote>
            )}
            <p className="text-[13px] text-foreground-secondary">
              {item.rule}
              {item.source && (
                <>
                  {" · "}
                  {item.url ? (
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="underline underline-offset-4"
                    >
                      {item.source}
                    </a>
                  ) : (
                    item.source
                  )}
                </>
              )}
            </p>
          </li>
        ))}
      </ul>
      <p className="text-sm font-medium">{review.advice}</p>
    </div>
  )
}
