// Testi delle missioni: solo grassetto e codice, mai HTML (spec «Contratto»).
export default function Rich({ text }: { text: string }) {
  let at = 0
  return (
    <>
      {text.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((piece) => {
        const key = at
        at += piece.length
        if (piece.startsWith("**") && piece.endsWith("**"))
          return <strong key={key}>{piece.slice(2, -2)}</strong>
        if (piece.startsWith("`") && piece.endsWith("`") && piece.length > 1)
          return <code key={key}>{piece.slice(1, -1)}</code>
        return piece
      })}
    </>
  )
}
