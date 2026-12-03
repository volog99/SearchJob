"""Finestre con sovrapposizione per le pagine lunghe lette da NuExtract (spec estrazione locale §4, Pagine lunghe).

Idea da Crawl4AI (Apache-2.0, `LLMExtractionStrategy`: soglia di token per pezzo e sovrapposizione in proporzione,
`overlap_rate`), riscritta senza copiare il codice né aggiungere dipendenze. Il conteggio dei token è una stima a
caratteri: per l'italiano i tokenizer di tipo Qwen (la base di NuExtract3) fanno circa 3,5–4 caratteri per token; si
usa 3,5, il valore prudente, così una finestra non supera mai il budget. Con 8.000 token di testo nel contesto da
16.384 del Modelfile restano posto per template, istruzioni, `previous_output` e risposta (20 annunci ≈ 3.000 token).
"""

CHARS_PER_TOKEN = 3.5
WINDOW_TOKENS = 8_000
OVERLAP_RATE = 0.1  # come l'esempio di Crawl4AI: un annuncio a cavallo di due finestre compare intero in una
WINDOW_CHARS = int(WINDOW_TOKENS * CHARS_PER_TOKEN)  # 28.000 caratteri
OVERLAP_CHARS = int(WINDOW_CHARS * OVERLAP_RATE)  # 2.800 caratteri


def split(text: str, size: int = WINDOW_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Finestre lunghe al massimo `size`, che si sovrappongono di circa `overlap` caratteri. Si taglia su uno spazio
    (mai a metà parola) quando ce n'è uno nell'ultimo tratto; un testo senza spazi si taglia dove capita."""
    if len(text) <= size:
        return [text]
    parts: list[str] = []
    start = 0
    while True:
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start + size - overlap, end)
            end = cut if cut > start else end
        parts.append(text[start:end])
        if end >= len(text):
            return parts
        nxt = max(end - overlap, start + 1)
        space = text.find(" ", nxt, end)
        start = space + 1 if space != -1 else nxt
