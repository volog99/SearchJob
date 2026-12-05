"""Link agli allegati nella pagina di un annuncio (spec JS e formati §6). Pagine finte, nessuna rete."""

from searchjob.documents.attachments import MAX_LINKS, find_links

PAGE = """<!doctype html><html><head><meta charset="utf-8"></head><body>
<a href="/bandi/Bando%20magazziniere.PDF">Scarica il <b>bando</b></a>
<a href="https://cdn.ente-finto.it/doc/domanda.docx#pagina2">Modulo di domanda</a>
<a href="scarica.php?id=7&file=allegato%20A.odt">Allegato A</a>
<a href="/bandi/Bando%20magazziniere.PDF">di nuovo lo stesso</a>
<a href="/setup.exe">Programma</a><a href="/archivio.zip">Tutto</a><a href="/pagina.html">Altro</a>
<a href="mailto:hr@ditta-finta.it?subject=cv.pdf">Scrivi</a><a href="javascript:apri('x.pdf')">Apri</a>
<a href="ftp://ente-finto.it/vecchio.pdf">FTP</a><a>senza link</a>
<a href="/foto/locandina.jpg"></a>
<a href="/doc/..%5C..%5Cnome:strano?.pdf">Strano</a>
</body></html>"""


def test_only_allowed_document_links_with_clean_names() -> None:
    links = find_links(PAGE, "https://ente-finto.it/annunci/42")
    assert [(link.url, link.name, link.label) for link in links] == [
        ("https://ente-finto.it/bandi/Bando%20magazziniere.PDF", "Bando magazziniere.pdf", "Scarica il bando"),
        ("https://cdn.ente-finto.it/doc/domanda.docx", "domanda.docx", "Modulo di domanda"),
        ("https://ente-finto.it/annunci/scarica.php?id=7&file=allegato%20A.odt", "allegato A.odt", "Allegato A"),
        ("https://ente-finto.it/foto/locandina.jpg", "locandina.jpg", "locandina.jpg"),
    ]


def test_names_never_carry_paths_or_reserved_characters() -> None:
    links = find_links('<a href="/d/x%2F..%2F..%2Fcfg%3A1%3F.pdf">x</a><a href="/d/%00.rtf">y</a>',
                       "https://ente-finto.it/")
    assert [link.name for link in links] == ["cfg 1.pdf", "allegato.rtf"]


def test_empty_or_broken_pages_and_the_cap() -> None:
    assert find_links("", "https://ente-finto.it/") == []
    assert find_links("<a href='/a.pdf'>non chiuso", "https://ente-finto.it/")[0].name == "a.pdf"
    many = "".join(f'<a href="/f{i}.pdf">{i}</a>' for i in range(50))
    assert len(find_links(many, "https://ente-finto.it/")) == MAX_LINKS
