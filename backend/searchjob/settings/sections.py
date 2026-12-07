"""Sezioni delle Impostazioni (spec Selezione rapida §8.3): dove sta ogni campo e cosa ripristina ogni sezione.

«Ripristina predefiniti» tocca solo i campi della propria sezione: mai chiavi, account o connettori.
"""

import copy
from typing import Any

from sqlmodel import Session

from searchjob.ai.models import AiSettings
from searchjob.settings.models import AppSettings
from searchjob.settings.service import ensure_settings

SECTION_FIELDS: dict[str, tuple[str, ...]] = {
    "generale": ("auto_accept_proposals", "show_technical", "allow_signup", "multi_user"),  # tema e backup vivono nel browser e nei file
    # anche la pagina Sistema (l'interfaccia ripristina «sistema» come «ai»): lì c'è Manutenzione → cleanup_months
    "ai": ("system_search_monthly_cap_eur", "auto_ai_monthly_cap_eur", "cleanup_months"),  # più il livello AI (AiSettings)
    "ricerca": ("search_every_hours", "discovery_every_days", "places_monthly_cap",
                "moderate_rate", "confirm_ai_cost", "respect_robots", "blocked_list", "request_pace_seconds", "site_pace",
                "open_portals", "local_pages_per_run",
                "rendered_pages_per_run", "source_notify_after", "source_off_after", "reviews_reddit", "routing_url"),
    "valutazione": ("score_threshold", "stale_days", "stale_malus", "repost_count", "repost_malus", "requirement_cap",
                    "minimi_malus", "protected_bonus", "affinity_prefilter", "affinity_threshold",
                    "ghost_no_deadline_malus", "ghost_unstructured_malus", "ghost_gone_malus", "ghost_multicity_malus",
                    "criteria_levels", "reliability_levels"),
    "candidature": ("followup_days", "deadline_days", "daily_apply_cap", "min_apply_score", "auto_apply",
                    "auto_apply_daily_cap", "auto_apply_min_vote", "privacy_note",
                    "auto_apply_site_gap_min", "auto_apply_company_wait_days", "auto_learn_min_vote",
                    "auto_learn_max_vote", "export_after_run",
                    "portals", "keyword_cap",
                    "style_max_rewritten", "style_max_length_delta", "privacy_clause", "spont_mode",
                    "spont_auto_find", "spont_daily_cap", "spont_followup_days", "spont_recontact_months",
                    "spont_radius_km", "experiments_enabled", "exp_min_n", "exp_threshold", "exp_cap"),
    "notifiche": ("notify_above_threshold", "weekly_summary_email", "ai_weekly_comment", "notify_events"),
    "avanzate": ("dev_mode",),
}

# gestiti dalle rispettive pagine, mai mostrati nelle Impostazioni
INTERNAL_FIELDS = frozenset({"id", "onboarding_done", "spont_last_auto_find", "spont_paused_until", "places_usage", "default_variants",
                             "default_send_window"})


def reset_section(session: Session, section: str, who: str = "SearchJob") -> AppSettings:
    """Riporta ai predefiniti i campi della sezione e basta."""
    from searchjob.settings.changes import record

    current, defaults = ensure_settings(session), AppSettings()
    before = {name: copy.deepcopy(getattr(current, name)) for name in SECTION_FIELDS[section]}
    for name in SECTION_FIELDS[section]:
        value: Any = getattr(defaults, name)
        setattr(current, name, dict(value) if isinstance(value, dict) else value)
    session.add(current)
    if section == "ai":
        level = session.get(AiSettings, 1)
        if level is not None:
            level.level = AiSettings().level
            session.add(level)
    session.commit()
    session.refresh(current)
    record(session, before, current, list(before), who)
    session.refresh(current)
    return current
