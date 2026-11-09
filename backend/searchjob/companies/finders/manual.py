"""Aziende incollate a mano: una per riga, «Nome» oppure «Nome, sito» oppure solo il sito."""

import re

from searchjob.companies.models import CompanyCandidate
from searchjob.jobs.webpolicy import host

_URL = re.compile(r"(https?://\S+|www\.\S+|\b[\w-]+\.(?:it|com|eu|net|org)\b\S*)", re.I)


def parse(text: str, comune: str | None = None) -> list[CompanyCandidate]:
    out = []
    for line in (text or "").splitlines():
        line = line.strip(" \t;")
        if not line:
            continue
        m = _URL.search(line)
        url = m.group(1) if m else None
        domain = host(url if url and "//" in url else f"https://{url}") if url else None
        name = (line.replace(url, "") if url else line).strip(" ,;-")
        out.append(CompanyCandidate(name=name or (domain or ""), domain=domain or None, municipality=comune,
                                    found_by=["manual"]))
    return out
