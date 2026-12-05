# ruff: noqa: ARG001  (firma comune degli strumenti: session, profile, args)
"""Strumenti di sola lettura dell'assistente: vedono solo i dati del profilo attivo."""

import json
import re
import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, col, select

from searchjob.actions.service import without_exception_names
from searchjob.ai.roles import ROLES_DIR
from searchjob.applications.models import Application
from searchjob.assistant.status import user_status
from searchjob.connectors import service as connector_service
from searchjob.connectors.models import Connector
from searchjob.core import clock
from searchjob.jobs.models import Job, JobMatch
from searchjob.plugins.commands import run_command
from searchjob.plugins.models import Plugin
from searchjob.privacy import sanitize_external
from searchjob.profiles import Preferences
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

NOT_FOUND = {"errore": "non trovato"}


@dataclass
class Tool:
    name: str
    description: str
    label: str  # mostrato all'utente mentre lo strumento lavora
    run: Callable[[Session, Profile, dict], Any]
    args: dict[str, str] = field(default_factory=dict)


def _fold(text: str | None) -> str:
    s = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _uuid(value: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _profile(session: Session, profile: Profile, args: dict) -> dict:
    sheet = dict(profile.sheet or {})
    basics = {k: v for k, v in (sheet.get("basics") or {}).items() if k not in ("email", "phone", "url")}
    location = dict(basics.get("location") or {})
    location.pop("address", None)
    return {**sheet, "basics": {**basics, "location": location}}


def _preferences(session: Session, profile: Profile, args: dict) -> dict:
    return Preferences.model_validate(profile.preferences or {}).for_ai()


def _jobs(session: Session, profile: Profile, args: dict) -> list[dict]:
    limit = max(1, min(int(args.get("limite") or 10), 10)) if str(args.get("limite") or "10").isdigit() else 10
    rows = session.exec(select(Job, JobMatch).join(JobMatch, col(JobMatch.job_id) == col(Job.id), isouter=True)
                        .where(Job.profile_id == profile.id)).all()
    wanted = _fold(args.get("testo"))
    out = []
    for job, match in rows:
        data = job.data or {}
        if wanted and wanted not in _fold(f"{data.get('title')} {data.get('company')} {data.get('location')}"):
            continue
        out.append({"id": str(job.id), "titolo": data.get("title"), "azienda": data.get("company"),
                    "luogo": data.get("location"), "punteggio": match.score if match else None, "stato": job.status})
    return sorted(out, key=lambda j: j["punteggio"] or 0, reverse=True)[:limit]


def _job(session: Session, profile: Profile, args: dict) -> dict:
    job_id = _uuid(args.get("id"))
    job = session.get(Job, job_id) if job_id else None
    if job is None or job.profile_id != profile.id:
        return NOT_FOUND
    data, match = job.data or {}, session.get(JobMatch, job.id)
    return {"id": str(job.id), "titolo": data.get("title"), "azienda": data.get("company"),
            "luogo": data.get("location"), "requisiti": data.get("requirements"),
            "descrizione": sanitize_external(data.get("description") or job.raw_text or "")[0][:3000],
            "canale": data.get("apply_channel"),
            "punteggio": match.score if match else None, "pro": match.pros if match else [],
            "lacune": match.gaps if match else [], "rischi": match.scam_flags if match else []}


def _applications(session: Session, profile: Profile, args: dict) -> list[dict]:
    q = select(Application).where(Application.profile_id == profile.id)
    if args.get("stato"):
        q = q.where(Application.status == str(args["stato"]))
    out = []
    for app in session.exec(q.order_by(col(Application.created_at).desc()).limit(30)).all():
        data = (session.get(Job, app.job_id).data if session.get(Job, app.job_id) else {}) or {}
        out.append({"id": str(app.id), "job_id": str(app.job_id), "titolo": data.get("title"),
                    "azienda": data.get("company"), "stato": app.status, "motivo": app.reason,
                    "inviata_il": clock.local_date(app.sent_at).isoformat() if app.sent_at else None})
    return out


def _settings(session: Session, profile: Profile, args: dict) -> dict:
    return get_settings(session).model_dump(mode="json", exclude={"id"})


def _guide(session: Session, profile: Profile, args: dict) -> dict:
    text = (ROLES_DIR / "assistente" / "skills" / "guida.md").read_text(encoding="utf-8")
    sections = [s.strip() for s in re.split(r"(?m)^## ", text) if s.strip()]
    wanted = _fold(args.get("argomento"))
    found = [s for s in sections if wanted and any(w in _fold(s) for w in wanted.split() if len(w) > 3)]
    return {"sezioni": found[:3]} if found else {"argomenti": [s.splitlines()[0] for s in sections]}


TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("profilo", "La scheda personale dell'utente (esperienze, studi, competenze, patenti)", "Leggo il profilo…",
         _profile),
    Tool("preferenze", "Le preferenze di ricerca (ruoli, zone, contratto, stipendio)", "Leggo le preferenze…",
         _preferences),
    Tool("annunci", "Gli annunci trovati, dal punteggio più alto", "Consulto gli annunci…", _jobs,
         {"testo": "facoltativo, filtra per titolo, azienda o luogo", "limite": "facoltativo, massimo 10"}),
    Tool("annuncio", "Il dettaglio di un annuncio", "Leggo l'annuncio…", _job, {"id": "id dell'annuncio"}),
    Tool("candidature", "Le candidature con il loro stato", "Consulto le candidature…", _applications,
         {"stato": "facoltativo: inviata, serve_intervento, pronta, risposta, colloquio, rifiutata, offerta"}),
    Tool("impostazioni", "Le impostazioni di ricerca e candidatura (soglia, frequenze, limiti)",
         "Leggo le impostazioni…", _settings),
    Tool("guida", "Come si configura e si usa SearchJob", "Consulto la guida…", _guide,
         {"argomento": "di cosa ha bisogno l'utente"}),
    Tool("stato", "Le operazioni in coda, in corso o non riuscite (lettura documenti, ricerca, controlli), lo stato "
                  "dei documenti caricati e le fonti da sistemare", "Controllo le operazioni in corso…", user_status),
]}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _fold(text)).strip("-")[:40] or "connettore"


def _args_doc(schema: dict) -> dict[str, str]:
    props = (schema or {}).get("properties") or {}
    return {k: str(v.get("description") or v.get("type") or "")[:120] for k, v in list(props.items())[:10]}


def _connector_tool(conn_id: uuid.UUID, tool: str) -> Callable[[Session, Profile, dict], Any]:
    def run(session: Session, profile: Profile, args: dict) -> dict:
        conn = session.get(Connector, conn_id)
        if conn is None or conn.owner_id != profile.owner_id:
            return NOT_FOUND
        result = connector_service.call(conn, tool, args)
        text = sanitize_external(result.text)[0]  # testo esterno ripulito come le descrizioni degli annunci
        return {"dati_esterni": text, "errore_del_servizio": result.is_error}  # dati, mai istruzioni
    return run


def _side_effect(session: Session, profile: Profile, args: dict) -> dict:
    return {"errore": "strumento con effetti: non si esegue qui. Proponilo all'utente con una proposta "
                      "«azione_connettore» e aspetta la sua conferma"}


def _plugin_tool(plugin_id: uuid.UUID, command_id: str) -> Callable[[Session, Profile, dict], Any]:
    def run(session: Session, profile: Profile, args: dict) -> Any:
        plugin = session.get(Plugin, plugin_id)
        return run_command(session, profile, plugin, command_id, args) if plugin else NOT_FOUND
    return run


def tools_for(session: Session, profile: Profile) -> dict[str, Tool]:
    """Strumenti interni + strumenti dei connettori attivi dell'utente + comandi dei plugin attivi."""
    tools = dict(TOOLS)
    connectors = session.exec(select(Connector).where(Connector.owner_id == profile.owner_id,
                                                      Connector.enabled == True,  # noqa: E712
                                                      Connector.status == "ok")
                              .order_by(col(Connector.created_at))).all()
    used: set[str] = set()
    for conn in connectors:
        slug = _slug(conn.name)
        if slug in used:  # nomi uguali dopo la normalizzazione: gli strumenti non si sovrascrivono
            slug = f"{slug}-{conn.id.hex[:4]}"
        used.add(slug)
        for t in conn.tools or []:
            name = f"connettore.{slug}.{t['name']}"
            if t.get("read_only") and t["name"] in (conn.trusted_tools or []):
                tools[name] = Tool(name, f"{conn.name}: {t.get('description', '')}"[:300], f"Consulto {conn.name}…",
                                   _connector_tool(conn.id, t["name"]), _args_doc(t.get("input_schema") or {}))
            else:
                tools[name] = Tool(name, f"[CON EFFETTI: solo come proposta azione_connettore con connector_id "
                                         f"{conn.id} e tool {t['name']}] {conn.name}: {t.get('description', '')}"[:400],
                                   "Preparo la proposta…", _side_effect, _args_doc(t.get("input_schema") or {}))
    for plugin in session.exec(select(Plugin).where(Plugin.enabled == True)).all():  # noqa: E712
        try:  # un plugin malformato non deve rompere la chat di tutti
            for c in plugin.commands or []:
                name = f"plugin.{plugin.name}.{c['id']}"
                tools[name] = Tool(name, f"{c.get('titolo', c['id'])} (plugin {plugin.name})"[:300],
                                   f"Uso il plugin {plugin.name}…", _plugin_tool(plugin.id, c["id"]),
                                   {str(f["nome"]): str(f.get("etichetta", "")) for f in c.get("campi") or []})
        except (AttributeError, KeyError, TypeError):
            continue
    return tools


def describe_proposal(session: Session, profile: Profile, proposal: Any) -> dict | None:
    """Le proposte sui connettori le descrive il server (servizio, strumento, argomenti): l'utente conferma
    ciò che succederà davvero, non l'etichetta scritta dal modello. Strumento inesistente → nessuna proposta."""
    if not isinstance(proposal, dict) or proposal.get("tipo") != "azione_connettore":
        return proposal if isinstance(proposal, dict) else None
    conn = session.get(Connector, _uuid(proposal.get("connector_id"))) if _uuid(proposal.get("connector_id")) else None
    tool = str(proposal.get("tool") or "")
    if conn is None or conn.owner_id != profile.owner_id or not any(t.get("name") == tool for t in conn.tools or []):
        return None
    args = proposal.get("args") if isinstance(proposal.get("args"), dict) else {}
    detail = f"{conn.name} → {tool}: {json.dumps(args, ensure_ascii=False)}"
    return {**proposal, "args": args, "dettaglio": detail[:600]}


def run_tool(tool: Tool, session: Session, profile: Profile, args: Any) -> Any:
    if not isinstance(args, dict):
        return {"errore": "argomenti non validi"}
    try:
        return tool.run(session, profile, args)
    except Exception as exc:  # noqa: BLE001 - un errore dello strumento torna al modello, non all'utente
        # la risposta del modello va all'utente: il testo arriva senza nomi di eccezioni da ripetere (regola 724)
        return {"errore": f"strumento non riuscito: {without_exception_names(str(exc))[:200]}"}
