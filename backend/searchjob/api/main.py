from fastapi import APIRouter

from searchjob.affinity import api as affinity_api
from searchjob.agent_errors import api as agent_errors_api
from searchjob.api.routes import (
    actions,
    agencies,
    ai_cloud_log,
    ai_configs,
    ai_estimate,
    ai_settings,
    app_settings,
    applications,
    assistant,
    auto_send,
    backup,
    calendar_feed,
    career,
    catalog,
    catalog_setup,
    collaudo,
    companies,
    concorsi,
    connectors,
    contacts,
    contacts_crm,
    courses,
    cv,
    cv_studio,
    devmode,
    documents,
    find_sources,
    findings,
    inquiry,
    insights,
    job_attachments,
    job_compare,
    jobmap,
    jobs,
    keys,
    letters,
    login,
    maintenance,
    mcp_config,
    monitor,
    notifications,
    obligations,
    offers,
    plugins,
    private,
    profile_data,
    profile_import,
    profiles,
    proposals,
    saved_searches,
    settings_changes,
    sheet_items,
    sources,
    sources_counts,
    sources_learn,
    sources_learn_ctl,
    sources_limits,
    sources_raw,
    stories,
    tasks,
    updates,
    uploads,
    useractions,
    users,
    utils,
    vault,
)
from searchjob.core.config import settings
from searchjob.dashboard import api as dashboard_api
from searchjob.notes import api as notes_api
from searchjob.quicksearch import api as quicksearch_api

api_router = APIRouter()
for module in (actions, login, users, utils, vault, tasks, profiles, ai_settings, ai_configs, ai_cloud_log, app_settings, settings_changes, documents, uploads, ai_estimate, cv_studio, sheet_items, profile_import, proposals,
               findings, profile_data, cv, jobs, sources, notifications,
               applications, backup, assistant, connectors, plugins, devmode, sources_counts, sources_limits,
               find_sources, stories, companies, contacts, contacts_crm, courses, obligations, offers, insights, inquiry, catalog_setup, catalog, dashboard_api,
               notes_api, agent_errors_api, keys, letters, quicksearch_api, affinity_api, saved_searches, job_compare,
               job_attachments, sources_raw, sources_learn, sources_learn_ctl, agencies,
               jobmap, auto_send, maintenance, updates, mcp_config, career, monitor, collaudo, useractions, calendar_feed):
    api_router.include_router(module.router)
api_router.include_router(concorsi.router)  # T9, riga a parte: le PR in parallelo toccano l'elenco qui sopra

if settings.FASTAPI_ENV == "development":
    api_router.include_router(private.router)
