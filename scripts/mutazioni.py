#!/usr/bin/env python3
"""Prove di mutazione che girano da sé (`check.sh`): per ogni guardia in elenco si toglie la difesa e il suo test
deve fallire; se resta verde, era verde per il motivo sbagliato (errori 8, 48, 642). Il file torna sempre com'era.

Una guardia di sicurezza o di privacy nuova si aggiunge a GUARDS nella stessa PR (la controlla `revisore-pr`).
Uso: cd backend && uv run python ../scripts/mutazioni.py        (mai insieme a un altro pytest sullo stesso albero)
"""
import os
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

BACKEND = Path(__file__).resolve().parents[1] / "backend"


class Guard(NamedTuple):
    errors: str  # numeri del registro
    file: str  # relativo a backend/
    original: str  # deve comparire una volta sola
    mutated: str
    test: str  # argomento di pytest: deve passare sull'originale e fallire sul mutato


GUARDS = [
    # «Andamento» (funzioni T10b): lista consentita verso l'AI e testo che non cambia i fatti
    Guard("T10b", 'searchjob/insights/advice.py', '"consigli": [c.text for c in consigli],',
          '"consigli": [fill(c.text, report) for c in consigli],',
          'tests/insights/test_andamento.py::test_restricted_numbers_never_leave_and_are_filled_locally'),
    Guard("T10b", 'searchjob/insights/advice.py', 'return key if key.removeprefix("spontanea · ") in FINDERS else "spontanea"',
          'return key', 'tests/insights/test_andamento.py::test_restricted_numbers_never_leave_and_are_filled_locally'),
    Guard("T10b", 'searchjob/insights/advice.py', ' or not all(map(_faithful, templates, lines, strict=True)):', ':',
          'tests/insights/test_andamento.py::test_ai_text_that_changes_facts_is_dropped'),
    Guard("T10b", 'searchjob/insights/advice.py', 'and NAME.findall(source) == NAME.findall(written)', 'and True',
          'tests/insights/test_andamento.py::test_ai_text_that_changes_facts_is_dropped'),
    Guard("T10b", 'searchjob/insights/weekly.py', ' if c.key not in PAGE_ONLY]', ']',
          'tests/insights/test_weekly.py::test_page_only_advice_stays_out_of_the_digest'),
    # tempo del capo: proprietà della candidatura e tetti (funzioni T10a)
    Guard("T10a", 'searchjob/api/routes/applications.py', '    if app.profile_id != body.profile_id:\n',
          '    if False:\n', 'tests/applications/test_active_time.py::test_route_404_for_another_profile'),
    Guard("T10a", 'searchjob/applications/active_time.py', 'min(seconds, MAX_PER_REQUEST, MAX_PER_DAY - done)',
          'min(seconds, MAX_PER_DAY - done)', 'tests/applications/test_active_time.py::test_two_hours_per_request'),
    Guard("T10a", 'searchjob/applications/active_time.py', 'min(seconds, MAX_PER_REQUEST, MAX_PER_DAY - done)',
          'min(seconds, MAX_PER_REQUEST)', 'tests/applications/test_active_time.py::test_eight_hours_per_day'),
    # «Da solo» riletto fino all'invio e profilo vuoto fermato prima di preparare (revisione I11)
    Guard("I11", 'searchjob/applications/send.py',
          '    if is_auto(user_email) and not gate.auto_send_for(session, profile):', '    if False:',
          'tests/applications/test_auto_apply.py::test_switched_off_while_the_selector_reads_no_email_leaves'),
    Guard("I11", 'searchjob/applications/followup.py', '    if auto and not gate.auto_send_for(session, profile):\n',
          '    if False:\n', 'tests/applications/test_followup_auto.py::test_switched_off_while_drafting_sends_nothing'),
    Guard("I11", 'searchjob/applications/followup.py', '    if auto and gate.empty_profile(profile):\n',
          '    if False:\n', 'tests/applications/test_followup_auto.py::test_empty_profile_sends_no_followup_by_itself'),
    Guard("I11", 'searchjob/applications/gate.py', 'and bool(live_settings(session).auto_apply)',
          'and bool(get_settings(session).auto_apply)',
          'tests/applications/test_auto_send_switch.py::test_switch_off_from_another_request_is_read_fresh'),
    Guard("I11", 'searchjob/applications/gate.py', '    if empty_profile(profile):\n', '    if False:\n',
          'tests/applications/test_auto_send_switch.py::test_an_empty_profile_is_stopped_before_preparing'),
    Guard("I11", 'searchjob/applications/auto_apply.py', '    if gate.empty_profile(profile):  #', '    if False:  #',
          'tests/applications/test_auto_send_switch.py::test_an_empty_profile_is_stopped_before_preparing'),
    # sollecito unico, tetto e informativa (tappa I9)
    Guard("I9", 'searchjob/applications/followup.py', '    if not gate.auto_send_enabled(session) or not gate.in_hours(',
          '    if not gate.in_hours(', 'tests/applications/test_followup_auto.py::test_switch_off_sends_nothing'),
    Guard("I9", 'searchjob/applications/followup.py', 'if any(mail.asks_not_to_contact(',
          'if False and any(mail.asks_not_to_contact(', 'tests/applications/test_followup_auto.py::test_asks_not_to_contact_blocks_manual_and_auto'),
    Guard("I9", 'searchjob/applications/followup.py', '    if app.channel != "email":\n',
          '    if False:\n', 'tests/applications/test_followup_auto.py::test_form_application_with_email_in_the_ad_never_sends'),
    Guard("I9", 'searchjob/applications/followup.py', 'if reason := blocked_reason(session, profile.id, email=to):',
          'if reason := None:', 'tests/applications/test_followup_auto.py::test_excluded_company_and_blocked_contact'),
    Guard("I9", 'searchjob/applications/followup.py', '        if companies.preferred(session, profile, company):\n',
          '        if False:\n', 'tests/applications/test_followup_auto.py::test_preferred_and_scam_rechecked_right_before_sending'),
    Guard("I9", 'searchjob/applications/followup.py', '        if match is not None and match.scam_flags:\n',
          '        if False:\n', 'tests/applications/test_followup_auto.py::test_preferred_and_scam_rechecked_right_before_sending'),
    Guard("I9", 'searchjob/applications/followup.py', '            or _too_soon(session, profile.id, to):',
          '            or False:', 'tests/applications/test_followup_auto.py::test_pace_per_site'),
    Guard("I9", 'searchjob/applications/followup.py', '        if sent >= AUTO_PER_ROUND:\n',
          '        if False:\n', 'tests/applications/test_followup_auto.py::test_at_most_three_per_round'),
    Guard("I9", 'searchjob/applications/followup.py', '    except mailer_mod.DeliveryUncertain:',
          '    except ZeroDivisionError:', 'tests/applications/test_followup_auto.py::test_uncertain_delivery_is_never_repeated'),
    Guard("I9", 'searchjob/applications/gate.py', 'min(cfg.auto_apply_daily_cap or DEFAULT_LIMITS.daily_cap, MAX_DAILY_CAP)',
          'cfg.auto_apply_daily_cap', 'tests/insights/test_learning.py::test_daily_cap_stays_within_five'),
    Guard("I9", 'searchjob/applications/selector.py', '    body, note = privacy_note.split_note(body, note_line)',
          '    note = ""', 'tests/applications/test_selector.py::test_privacy_note_stays_with_the_signature_not_with_the_facts'),
    Guard("I10", "searchjob/applications/sent_outcome.py", "col(Application.outcome) == UNCERTAIN,",
          "col(Application.id).is_not(None),", "tests/api/routes/test_auto_send.py::test_boss_says_it_left"),
    Guard("I10", "searchjob/api/routes/auto_send.py",
          "if not body.sent and sent_outcome.email_arrived(session, app):", "if False:",
          "tests/api/routes/test_auto_send.py::test_no_second_send_if_the_company_replied"),
    Guard("I10", "searchjob/api/routes/app_settings.py", "Field(ge=20, le=1440)", "Field(ge=1, le=1440)",
          "tests/applications/test_i10_settings.py::test_settings_outside_the_limits_are_refused"),
    Guard("I10", "searchjob/applications/export.py", "        if blocked():  # cartella", "        if False:  # cartella",
          "tests/applications/test_i10_settings.py::test_desktop_redirected_into_onedrive_gets_no_export"),
    Guard("I10", "searchjob/applications/export.py",
          '            files.delete_file(f"{profile.id}/esportazioni/candidature.xlsx")\n', "",
          "tests/applications/test_i10_settings.py::test_a_synced_data_folder_removes_the_automatic_file_already_written"),
    Guard("I10", "searchjob/api/routes/app_settings.py",
          "and not saved.export_after_run:\n        remove_exports(session)", "and False:\n        remove_exports(session)",
          "tests/applications/test_i10_settings.py::test_turning_export_off_deletes_the_automatic_file"),
    Guard("I10", "searchjob/core/synced.py", "    real = path.resolve()\n", "    real = path\n",
          "tests/applications/test_i10_settings.py::test_a_link_into_a_sync_root_is_synced"),
    Guard("I10", "searchjob/core/synced.py", "(?:Folders|FoldersWithPlaceholders|Multifolders)", "Folders",
          "tests/applications/test_i10_settings.py::test_nextcloud_root_in_every_folder_group"),
    Guard("I10", "searchjob/core/synced.py", " + _drivefs_mounts()", "",
          "tests/applications/test_i10_settings.py::test_google_drive_streaming_drive_from_the_registry"),
    Guard("I10", "searchjob/core/synced.py",
          '        paths += _sqlite_paths(drivefs, "SELECT last_mount_point FROM media WHERE fs_type = 10")\n', "",
          "tests/applications/test_i10_settings.py::test_google_drive_streaming_drive_from_its_database"),
    Guard("I10", "searchjob/core/synced.py", "FROM media WHERE fs_type = 10", "FROM media",
          "tests/applications/test_i10_settings.py::test_google_drive_streaming_drive_from_its_database"),
    Guard("I10", "searchjob/core/synced.py", 'r"(?:[ \\-(].*)?", re.IGNORECASE)', 'r".*", re.IGNORECASE)',
          "tests/applications/test_i10_settings.py::test_a_profile_folder_that_only_starts_like_a_cloud_is_not_synced"),
    # cartelle sincronizzate: solo radici vere (regola di Carlo del 07/12/2026)
    Guard("I10", "searchjob/core/synced.py", "found = [os.environ.get(k, \"\") for k in _ENV_ROOTS]", "found = []",
          "tests/applications/test_i10_settings.py::test_onedrive_variable_outside_the_profile"),
    Guard("I10", "searchjob/core/synced.py", "found += _dropbox(home) + ", "found += ",
          "tests/applications/test_i10_settings.py::test_dropbox_root_from_its_configuration"),
    Guard("I10", "searchjob/core/synced.py", "_google_drive(home) + _nextcloud(home)", "_nextcloud(home)",
          "tests/applications/test_i10_settings.py::test_google_drive_root_from_its_configuration"),
    Guard("I10", "searchjob/core/synced.py", " + _nextcloud(home)", "",
          "tests/applications/test_i10_settings.py::test_nextcloud_root_from_its_configuration"),
    Guard("I10", "searchjob/core/synced.py", "_PROFILE_NAME.fullmatch(d.name)]", "False]",
          "tests/applications/test_i10_settings.py::test_sync_folder_right_under_the_profile"),
    Guard("I10", "searchjob/core/synced.py", " and Path(p).is_absolute()]", "]",
          "tests/applications/test_i10_settings.py::test_unreadable_configuration_is_skipped"),
    # privacy I0: al cloud mai le chiavi di CLOUD_EXCLUDED_BASICS (nascita, cittadinanza, albi, indirizzo…)
    Guard("I0", "searchjob/ai/runner.py", "source = drop_excluded(source) if masked else source", "source = source",
          "tests/privacy/test_cloud_excluded.py::test_run_role_drops_excluded_keys_before_the_cloud"),
    # lettura del contratto (T4): identità e proprietà del documento, cifra del giudizio nella frase citata
    Guard("T4-2", "searchjob/documents/ingest.py",
          "dedicated = bool(doc.purpose) and consent.identity_type(doc) is None", "dedicated = bool(doc.purpose)",
          "tests/documents/test_contract_upload.py::test_identity_uploaded_as_contract_is_archived_without_ai"),
    Guard("T4", "searchjob/offers/contract.py", "if why := refusal(doc):", "if why := None:",
          "tests/offers/test_contract.py::test_identity_and_health_documents_are_refused_without_any_call"),
    Guard("T4", "searchjob/offers/contract.py",
          "data = Data.IDENTITY_TEXT if sensitivity(doc) else Data.PERSONAL_TEXT", "data = Data.PERSONAL_TEXT",
          "tests/offers/test_contract.py::test_doubtful_scan_needs_consent_then_loses_personal_fields"),
    Guard("T4", "searchjob/offers/contract.py", "if doc is None or doc.profile_id != app.profile_id:",
          "if doc is None:", "tests/offers/test_contract.py::test_not_ready_other_profile_and_empty_profile"),
    Guard("T4-3", "searchjob/offers/contract_rules.py", "and not figure_quoted(entry, quote):", "and False:",
          "tests/offers/test_contract_figures.py::test_figure_missing_from_the_quote_is_not_judged"),
    Guard("T4-3", "searchjob/offers/contract_rules.py", "or not quoted(quote, text):", ":",
          "tests/offers/test_contract_rules.py::test_invented_quote_is_not_verifiable"),
    # lo stesso filtro sulle uscite del server MCP (il client è un'AI cloud)
    Guard("I0", "searchjob/api/mcp_server/context.py", "value = drop_excluded(value)", "value = value",
          "tests/privacy/test_cloud_excluded.py::test_mcp_outputs_drop_excluded_keys_and_mask_known_values"),
    # I0 rifiniture: un luogo in minuscolo si maschera (salvo le parole comuni fuori da «a …», «presso …»)
    Guard("I0", "searchjob/privacy/recognizers.py", "and m.group(0) in _COMMON_WORD_PLACES", "",
          "tests/privacy/test_cloud_excluded.py::test_place_written_lowercase_is_masked"),
    Guard("I0", "searchjob/privacy/recognizers.py",
          "and not _PLACE_MARKER_RE.search(folded, max(0, m.start() - 20), m.start())", "and True",
          "tests/privacy/test_cloud_excluded.py::test_lowercase_common_word_place_masked_after_a_place_marker"),
    # I0 rifiniture: «Grazie!» salta il taglio solo in apertura e con un altro commiato più giù
    Guard("I0", "searchjob/mail/replies.py", "or not _opening(text, s.start())", "",
          "tests/mail/test_reply_body.py::test_thanks_sign_off_before_the_signature_still_cuts"),
    Guard("I0", "searchjob/mail/replies.py", 'f.group(0).strip() != "--"', "f",
          "tests/mail/test_reply_body.py::test_opening_thanks_without_another_sign_off_still_cuts"),
    # privacy I0: allo Smistatore il corpo senza firma, citazioni, referenti e contatti
    Guard("I0", "searchjob/mail/replies.py", '"testo": ai_body(text)}', '"testo": text[:AI_TEXT]}',
          "tests/mail/test_replies.py::test_signature_and_people_never_reach_the_sorter"),
    # Concorsi T9: numero d'albo nei valori noti (seconda difesa), bandi di altri profili, PDF oltre il tetto
    Guard("T9-1", "searchjob/ai/runner.py", 'forms[f"albo_numero_{i}"] = numero', "pass",
          "tests/privacy/test_concorsi_privacy.py::test_known_values_have_albo_number_and_name_with_province"),
    Guard("T9-1", "searchjob/ai/runner.py", '("n°", "nº", "nr.", "numero")', "()",
          "tests/privacy/test_concorsi_privacy.py::test_short_albo_number_only_with_its_mark"),
    Guard("T9", "searchjob/jobs/concorsi.py", "if job is None or job.profile_id != profile.id or",
          "if job is None or", "tests/jobs/test_concorsi_view.py::test_other_profile_job_not_found"),
    Guard("T9", "searchjob/api/routes/concorsi.py", "if len(data) > MAX_PDF:", "if False:",
          "tests/api/routes/test_concorsi_routes.py::test_pdf_too_large_is_refused"),
    Guard("T9", "searchjob/jobs/concorsi.py", "text = strip_people(sanitize_external(raw)[0])[:MAX_TEXT]",
          "text = raw[:MAX_TEXT]",
          "tests/jobs/test_concorsi_view.py::test_read_with_ai_masks_the_officials_and_cleans_the_title"),
    Guard("T9", "searchjob/assistant/interview_sim.py",
          "posting = posting_for_ai(job.data if job else None, max_description=4000)",
          "posting = dict(job.data or {}) if job else {}",
          "tests/assistant/test_interview_sim.py::test_local_data_of_the_posting_never_reach_the_ai"),
    # «Da solo» invia senza chiedere: spento di serie, con voto minimo e tetto obbligatori
    Guard("R10i", "searchjob/applications/auto_apply.py",
          "return bool(cfg.auto_apply and cfg.auto_apply_min_vote and cfg.auto_apply_daily_cap)", "return True",
          "tests/applications/test_auto_apply.py::test_acceso_con_voto_o_tetto_a_zero_non_invia_nulla"),
    Guard("R10i", "searchjob/applications/auto_apply.py", "if room <= 0 or auto_cap_reached(session):",
          "if room <= 0:", "tests/applications/test_auto_apply.py::test_tetto_della_spesa_ai_ferma_tutto"),
    Guard("R10i", "searchjob/applications/quick_apply.py", "if match and match.scam_flags and not accept_risk:",
          "if False:", "tests/applications/test_quick_apply.py::test_scam_flag_requires_confirmation"),
    Guard("R10i", "searchjob/applications/gate.py", "    if _identity(job, shown):\n", "    if False:\n",
          "tests/applications/test_auto_apply.py::test_mai_documenti_d_identita_in_allegato"),
    # cancello dell'invio automatico (spec dell'invio §6.1, §6.3; tappa I1a)
    Guard("I1a", "searchjob/applications/auto_apply.py", "    if not gate.auto_send_for(session, profile):\n", "    if False:\n",
          "tests/applications/test_auto_apply.py::test_with_a_missing_piece_nothing_is_prepared_or_sent"),
    Guard("I1a", "searchjob/applications/auto_apply.py", "    if not gate.in_hours(limits):\n", "    if False:\n",
          "tests/applications/test_auto_apply.py::test_outside_allowed_hours_nothing_starts"),
    Guard("I1a", "searchjob/applications/auto_apply.py", "            if not gate.may_send(verdict):\n",
          "            if False:\n",  # la preferita ha il suo ramo (I1c, sotto): qui un «no» del Selezionatore
          "tests/applications/test_auto_apply.py::test_selezionatore_dice_no_due_volte_resta_in_conferma"),
    Guard("I1a", "searchjob/applications/auto_apply.py",
          "        if job is None or verdict is not None:\n", "        if job is None:\n",
          "tests/applications/test_auto_apply.py::test_skipped_before_preparing_without_mark_or_tokens"),
    Guard("I1a", "searchjob/applications/auto_apply.py", "verdict is not None and verdict.code in HAND_OVER:",
          "verdict is not None and False:",
          "tests/applications/test_auto_apply.py::test_sospetto_di_truffa_non_invia_e_resta_in_conferma"),
    Guard("I1a", "searchjob/applications/auto_apply.py", "if sent.status not in IN_PROGRESS and not _maybe_sent(",
          "if not _maybe_sent(", "tests/applications/test_auto_apply.py::test_a_form_still_being_filled_keeps_the_company"),
    Guard("I1a", "searchjob/applications/claims.py", '        conn.exec_driver_sql("BEGIN IMMEDIATE")', "        pass",
          "tests/applications/test_gate_pre.py::test_two_processes_take_the_company_once"),
    Guard("I1a", "searchjob/applications/gate.py", "    if missing_pieces():  #", "    if False:  #",
          "tests/applications/test_gate_pre.py::test_missing_piece_never_gives_the_go_ahead"),
    Guard("I1a", "searchjob/applications/claims.py", "        if _occupied(session,", "        if False and _occupied(session,",
          "tests/applications/test_gate_pre.py::test_same_company_twice_in_one_round_sends_once"),
    Guard("I1a", "searchjob/applications/quick_apply.py", '== "approvazione" and not auto)', '== "approvazione")',
          "tests/applications/test_auto_apply.py::test_by_itself_a_form_always_takes_the_preview"),
    # aziende preferite: mai un invio senza conferma (spec dell'invio §6.6; tappa I1c)
    Guard("I1c", "searchjob/applications/gate.py", "    if companies.preferred(session, profile, company):  #",
          "    if False:  #", "tests/applications/test_preferred_never_alone.py::test_pre_itself_asks_for_the_boss"),
    Guard("I1c", "searchjob/applications/gate.py", "    if auto and (company := _company(session, profile, job)) is not None",
          "    if False and (company := _company(session, profile, job)) is not None",
          "tests/applications/test_preferred_never_alone.py::test_form_is_never_compiled"),
    Guard("I1c", "searchjob/companies/outreach.py", "        if not item.confirmed and preferred(session, profile, company):",
          "        if False:",
          "tests/applications/test_preferred_never_alone.py::test_spontaneous_by_itself_waits_for_the_boss"),
    # in `send_due` la preferita aspetta il capo (avviso «pronta», fuori dal tetto), non «serve intervento» (§6.6)
    Guard("I1c", "searchjob/applications/auto_apply.py", '            if verdict.code == "azienda_preferita":',
          "            if False:",
          "tests/applications/test_preferred_never_alone.py::test_email_waits_for_the_boss_then_leaves_on_confirm"),
    # canale ed email incerta (spec dell'invio §4.2, §4.6; tappa I3)
    Guard("I3", "searchjob/applications/channel.py", "    if auto and not gate.auto_send_enabled(session):\n        return \"a_mano\"",
          "    if False:\n        return \"a_mano\"", "tests/applications/test_channel.py::test_auto_send_off_never_sends_by_itself"),
    Guard("I3", "searchjob/applications/channel.py", " and jobs.apply_by_hand(posting.apply_url) is None", "",
          "tests/applications/test_channel.py::test_form_on_a_site_by_hand"),
    Guard("I3", "searchjob/applications/mailer.py", "if isinstance(server, _Smtp) and server.data_started:", "if False:",
          "tests/applications/test_mail_uncertain.py::test_lost_after_data_is_uncertain"),
    Guard("I3", "searchjob/applications/quick_apply.py", "    except mailer_mod.DeliveryUncertain:", "    except ZeroDivisionError:",
          "tests/applications/test_mail_uncertain.py::test_uncertain_send_keeps_the_marker_and_never_sends_twice"),
    Guard("I3", "searchjob/applications/quick_apply.py", '        if route == "a_mano":', "        if False:",
          "tests/applications/test_channel_send.py::test_site_by_hand_stops_before_preparing"),
    Guard("R10i", "searchjob/applications/auto_apply.py", "    with _lock:\n        return _send_due", "    if True:\n        return _send_due",
          "tests/applications/test_auto_apply.py::test_il_tetto_vale_anche_con_passate_concorrenti"),
    Guard("R10i", "searchjob/applications/auto_apply.py", "if not _allowed(cfg) or _handled_today(session, profile.id) >=",
          "if False and _handled_today(session, profile.id) >=",
          "tests/applications/test_auto_apply.py::test_spegnere_a_meta_passata_ferma_gli_invii_seguenti"),
    # audit dell'invio: sempre «Amministratore», mai l'email dell'utente
    Guard("R10a", "searchjob/applications/quick_apply.py", 'audit.record(session, "Amministratore", "candidatura_email"',
          'audit.record(session, user_email, "candidatura_email"',
          "tests/applications/test_quick_apply.py::test_audit_candidatura_email_senza_indirizzo_email"),
    # conferma dalla posta: un solo evento per candidatura segnata a mano
    Guard("R10a", "searchjob/mail/replies.py", "    if done is None:\n", "    if True:\n",
          "tests/mail/test_replies.py::test_outside_application_confirmed_by_mail_once"),
    # spegnimento automatico di una fonte: solo con una soglia impostata (vuoto o 0 = mai)
    Guard("R9c2", "searchjob/jobs/source_failures.py", "if cfg.source_off_after and streak >= cfg.source_off_after:",
          "if streak >= (cfg.source_off_after or 0):",
          "tests/jobs/test_source_failures.py::test_empty_or_zero_values_do_nothing"),
    Guard("R9b", "searchjob/api/routes/ai_cloud_log.py", "where(Profile.owner_id == user.id)",
          "where(Profile.owner_id.is_not(None))",
          "tests/ai/test_cloud_log.py::test_each_user_sees_only_the_sends_of_their_own_profiles"),
    Guard("R9b", "searchjob/core/logs.py", "h.setFormatter(ScrubbedConsole(h.formatter or logging.Formatter()))",
          "h.setFormatter(h.formatter or logging.Formatter())",
          "tests/core/test_logs.py::test_console_handlers_of_uvicorn_never_print_a_key"),
    Guard("R9b", "searchjob/settings/changes.py", "if key in INTERNAL_FIELDS or key not in SECTION_OF:", "if False:",
          "tests/settings/test_changes.py::test_import_skips_internal_and_unknown_entries"),
    # copia personale: data/ e .env (anche Data/, .ENV) non si copiano né si spostano mai (spec pulizia §2)
    Guard("pulizia-1", "../scripts/pulizia_copia.py",
          'return low.split("/", 1)[0] in ("data", ".env", ".git") or low == INDEX', "return low == INDEX",
          "tests/scripts/test_pulizia_sostituzione.py::test_an_index_that_lists_data_or_env_is_refused"),
    Guard("errori-monitor-m2", "searchjob/api/main.py",
          'if settings.FASTAPI_ENV == "development":', "if True:",
          "tests/monitor/test_demo.py::test_demo_exists_only_in_development"),
    Guard("8 642", "searchjob/privacy/destination.py",
          'if data in IDENTITY and "identita" not in consents:',
          'if data is Data.IDENTITY_TEXT and "identita" not in consents:',
          "tests/documents/test_vision_policy.py::test_document_photos_never_reach_the_cloud_without_consent"),
    Guard("642", "searchjob/documents/ingest.py",
          "image_kind = Data.IDENTITY_IMAGE if sensitive else Data.PERSONAL_IMAGE",
          "image_kind = Data.PERSONAL_IMAGE",
          "tests/documents/test_identity_first.py"),
    Guard("8", "searchjob/ai/runner.py",
          "content = _mask(source, pii, plan.known) if masked else payload", "content = payload",
          "tests/ai/test_runner.py::test_cloud_provider_never_receives_known_pii"),
    Guard("8", "searchjob/ai/runner.py",  # difetto 1 della prova P5: campi d'identità al cloud
          "source = _strings(payload, strip_identity) if masked and data in IDENTITY else payload",
          "source = payload", "tests/documents/test_identity_masking.py"),
    # difetto 9 della prova P5: due date affiancate non sono un telefono, il telefono dopo una data sì
    Guard("errori-difetti-p5-d1 n.2", "searchjob/privacy/recognizers.py", "if date_end is not None:", "if False:",
          "tests/privacy/test_phone_recognizer.py::test_dates_side_by_side_are_not_phones"),
    Guard("errori-difetti-p5-d1 n.2", "searchjob/privacy/recognizers.py", "            pos = date_end",
          "            pos = m.end()", "tests/privacy/test_phone_recognizer.py::test_phone_next_to_a_date_is_still_masked"),
    Guard("errori-difetti-p5-d9 n.2", "searchjob/privacy/recognizers.py", "and not upper <= _DOC_HEADING_WORDS:",
          "and not upper & _DOC_HEADING_WORDS:",
          "tests/privacy/test_phone_recognizer.py::test_real_name_in_heading_is_still_masked"),
    # R8: foto solo sul PC senza conferma (R8-7), anteprima citata, bozze, data futura, «fuori» fuori dagli annunci
    Guard("R8-7", "searchjob/documents/vision.py",
          "    if not available(session, profile_id, Data.IDENTITY_IMAGE):",
          "    if not available(session, profile_id, Data.PUBLIC_IMAGE):",
          "tests/jobs/test_job_photo.py::test_photo_without_confirmation_makes_no_cloud_call"),
    Guard("R8", "searchjob/api/routes/applications.py", "    if shown.id != body.preview_id:", "    if False:",
          "tests/applications/test_r8_candidature.py::test_edit_with_an_old_preview_id_is_refused"),
    Guard("R8", "searchjob/api/routes/applications.py",
          "    if shown is None or app.sent_at is not None:", "    if False:",
          "tests/applications/test_r8_candidature.py::test_edit_refuses_an_empty_letter_and_a_sent_application"),
    Guard("R8", "searchjob/api/routes/applications.py",
          "    if app.sent_at is not None or app.status not in outside.DRAFT_STATUSES:", "    if False:",
          "tests/applications/test_r8_candidature.py::test_delete_refuses_sent_and_running_applications"),
    Guard("R8", "searchjob/applications/outside.py", "    if day > clock.today_rome():", "    if False:",
          "tests/applications/test_r8_candidature.py::test_outside_application_needs_a_known_channel_and_no_future_day"),
    Guard("R8", "searchjob/jobs/models.py", 'col(Job.source) != "fuori")', 'col(Job.source) != "fuori_")',
          "tests/jobs/test_listing_filter.py::test_helper_keeps_only_real_listings"),
    Guard("R8", "searchjob/applications/followup.py", 'not_like("fuori:%")', 'not_like("zz:%")',
          "tests/applications/test_followup.py::test_outside_applications_never_get_a_followup"),
    Guard("8", "searchjob/jobs/webpolicy.py",
          "return (ip.is_private or ip.is_loopback", "return False and (ip.is_private or ip.is_loopback",
          "tests/jobs/test_phase2_debt.py"),
    Guard("8", "searchjob/profiles/models.py",
          "(profile.owner_id != user.id and not user.is_superuser)", "False",
          "tests/api/routes/test_profiles.py::test_user_cannot_read_other_users_profile"),
    Guard("errori-ridisegno R7", "searchjob/profiles/models.py",  # nascondi/ripristina un suggerimento altrui
          "(profile.owner_id != user.id and not user.is_superuser)", "False",
          "tests/profiles/test_improvements.py::test_via_route_empty_profile_and_dismiss"),
    Guard("errori-ridisegno R7b", "searchjob/profiles/proposals.py",  # durata, esito, numero: solo se scritti nel file
          "if k in LITERAL_FIELDS and not (isinstance(v, str) and grounded(v, text)):", "if False:",
          "tests/profiles/test_proposals.py::test_attestato_campi_nuovi_solo_se_scritti_nel_documento"),
    Guard("errori-ridisegno R7b", "searchjob/profiles/proposals.py",  # «4 ore» non è «14 ore»: parole intere
          "return any(have[i:i + len(wanted)] == wanted for i in range(len(have) - len(wanted) + 1))",
          'return " ".join(wanted) in " ".join(have)',
          "tests/profiles/test_proposals.py::test_grounded_parole_intere_non_sottostringa"),
    Guard("errori-ridisegno R7b", "searchjob/api/routes/documents.py",  # parole e pagina di un documento altrui
          "get_owned_profile(session, user, doc.profile_id)", "None",
          "tests/api/routes/test_documents_manage.py::test_reading_and_page_image_hidden_from_other_users"),
    Guard("48", "searchjob/jobs/salary.py",
          "if exempt and income <= exempt:", "income -= exempt\n    if exempt and income <= 0:",
          "tests/jobs/test_salary.py::test_comune_rate_and_previous_year_fallback"),
    Guard("8 695", "searchjob/actions/investigate.py",
          'return same_request and user_id is not None and match is not None and match["user"] == str(user_id)',
          "return same_request",
          "tests/actions/test_investigate_log.py::test_normal_user_gets_only_own_lines_of_that_request"),
    Guard("8 695", "searchjob/api/routes/actions.py", "superuser=user.is_superuser", "superuser=True",
          "tests/actions/test_investigate_log.py::test_api_investigate_as_normal_user_or_admin"),
    Guard("8 695", "searchjob/core/actor.py", "set_actor(None)", "None",
          "tests/core/test_logs.py::test_each_request_starts_without_the_previous_user"),
    # monitor (M1): solo l'amministratore legge il flusso; eventi rivalidati; nomi delle fonti ripuliti
    Guard("errori-monitor-m1", "searchjob/api/routes/monitor.py",
          "get_current_active_superuser(get_current_user(session, token))", "get_current_user(session, token)",
          "tests/monitor/test_api.py::test_normal_user_403"),
    Guard("errori-monitor-m1", "searchjob/monitor/schemas.py",
          ', frozen=True, revalidate_instances="always")', ")",
          "tests/monitor/test_bus.py::test_event_built_without_validation_is_not_published"),
    Guard("errori-monitor-m1", "searchjob/monitor/clean.py",
          "return _join(_LONG_NUMBER.sub(\" \", _BARE_ADDRESS.sub(r\"\\1\", _base(text))), NAME_MAX)",
          "return _join(text, NAME_MAX)",
          "tests/monitor/test_schemas.py"),
    # monitor (M3): nomi ripuliti fino al flusso HTTP; mai il percorso della richiesta; il monitor non ferma i lavori
    Guard("errori-monitor-m3", "searchjob/monitor/clean.py",
          "SourceName = Annotated[str, AfterValidator(clean_name)]", "SourceName = Annotated[str, AfterValidator(str)]",
          "tests/monitor/test_privacy_flow.py"),
    Guard("errori-monitor-m3", "searchjob/monitor/middleware.py",
          'template = getattr(scope.get("route"), "path_format", None)', 'template = scope.get("path")',
          "tests/monitor/test_middleware.py"),
    Guard("errori-monitor-m3", "searchjob/core/tasks.py",
          "except Exception:  # noqa: BLE001 - il monitor non ferma mai un lavoro",
          "except ZeroDivisionError:  # noqa: BLE001",
          "tests/monitor/test_emit_tasks.py"),
    Guard("errori-monitor-m3", "searchjob/monitor/safe.py",
          "except Exception:  # noqa: BLE001 - il monitor non fa mai fallire chi lo usa",
          "except ZeroDivisionError:  # noqa: BLE001",
          "tests/monitor/test_emit_ai.py"),
    # Transitous (fonti-mappa F1): solo centroidi arrotondati; una lettura (GET) non chiama mai la rete
    Guard("fonti-mappa F1", "searchjob/commute/transit.py",
          "f\"{c['lat']:.3f},{c['lon']:.3f}\"", "f\"{c['lat']},{c['lon']}\"",
          "tests/commute/test_transit.py::test_only_rounded_centroids_user_agent_and_departure_are_sent"),
    Guard("fonti-mappa F1", "searchjob/commute/routing.py",
          "        if _transit_wanted(session, a, b, row):\n            return True",
          "        if False:\n            return True",
          "tests/commute/test_transit.py::test_cache_expires_after_ninety_days"),
    Guard("fonti-mappa F1", "searchjob/commute/service.py", "client=client, offline=read_only)", "client=client)",
          "tests/commute/test_transit.py::test_read_only_never_reaches_the_network"),
    # difetti P5 D10: all'indagatore la riga tecnica, ma senza cartella dell'utente, credenziali negli indirizzi e
    # chiavi; all'utente il testo dell'AI senza nomi di eccezioni
    Guard("errori-difetti-p5-d10", "searchjob/actions/service.py",
          'return _scrub(" ".join(_HOME.sub("~", text).split()))', 'return _scrub(" ".join(text.split()))',
          "tests/actions/test_messages.py"),
    Guard("errori-difetti-p5-d10", "searchjob/actions/service.py",
          '+ r"(?![\\w.-])", re.I)', '+ r"(?![\\w.-])")', "tests/actions/test_messages.py"),
    Guard("errori-difetti-p5-d10", "searchjob/core/db.py",
          "hide_parameters=True,", "hide_parameters=False,", "tests/actions/test_messages.py"),
    Guard("errori-difetti-p5-d10", "searchjob/actions/service.py",
          'text = _SQL_VALUES.sub("[parameters: •••]", text)', "text = text", "tests/actions/test_messages.py"),
    Guard("errori-difetti-p5-d10", "searchjob/actions/service.py",
          '|IMAP4(?:_SSL)?\\.(?:error|abort|readonly)|gaierror|herror)")', ')")', "tests/actions/test_messages.py"),
    Guard("errori-difetti-p5-d10", "searchjob/actions/service.py",
          '_EMAIL.sub("<EMAIL>", redact(_URL_USER.sub(r"\\1•••@", text)))', '_EMAIL.sub("<EMAIL>", text)',
          "tests/actions/test_messages.py"),
    Guard("errori-difetti-p5-d10", "searchjob/actions/investigate.py",
          "out[key] = without_exception_names(out[key])", "out[key] = out[key]",
          "tests/actions/test_investigate_log.py"),
    # rifiniture fonti-mappa: tetto di Transitous (filtro delle 24 ore sui tempi salvati e i due lock)
    Guard("errori-fonti-mappa", "searchjob/commute/routing.py",
          ", col(RouteCache.computed_at) > transit.window_start()", "",
          "tests/commute/test_transit_guards.py::test_saved_times_query_keeps_only_the_last_24_hours"),
    Guard("errori-fonti-mappa", "searchjob/commute/transit.py",
          "with _cap_lock:\n        if _count(saved) >= DAILY_CAP:",
          "if True:\n        if _count(saved) >= DAILY_CAP:",
          "tests/commute/test_transit_guards.py::test_second_request_waits_for_the_cap_count"),
    Guard("errori-fonti-mappa", "searchjob/commute/transit.py", "with _gap_lock:", "if True:",
          "tests/commute/test_transit_guards.py::test_second_request_does_not_overlap_the_one_second_gap"),
    # collaudo C0c: nessun invio senza «Conferma» sull'anteprima mostrata (errori-collaudo 1 e 2)
    Guard("errori-collaudo 1", "searchjob/applications/send.py", "if shown.id != preview_id:", "if False:",
          "tests/applications/test_send_confirmation.py::test_a_send_needs_the_preview_that_was_shown"),
    Guard("errori-collaudo 1", "searchjob/applications/quick_apply.py",
          "if existing.status == preview_mod.KIND and prepared is None:", "if False:",
          "tests/applications/test_send_confirmation.py::test_a_apply_route_never_sends_the_email_without_a_confirmation"),
    Guard("errori-collaudo 1", "searchjob/applications/quick_apply.py", "if not send_now:  #", "if False:  #",
          "tests/applications/test_send_confirmation.py::test_a_apply_route_never_sends_the_email_without_a_confirmation"),
    Guard("errori-collaudo 2", "searchjob/applications/send.py", "submit=True, url=shown.recipient,", "submit=True,",
          "tests/applications/test_send_confirmation.py::test_b_send_opens_the_form_page_shown_in_the_preview"),
    Guard("errori-collaudo 2", "searchjob/applications/forms/run.py", "url = url or JobPosting", "url = JobPosting",
          "tests/applications/test_send_confirmation.py::test_b_form_task_opens_the_url_it_was_given"),
    # regola 165 (ripetuta in 724 e 727): i filtri riconoscono ogni eccezione caricata, non solo un elenco di suffissi;
    # l'errore di uno strumento arriva al modello dell'assistente senza nomi da ripetere all'utente
    Guard("165 727", "searchjob/actions/service.py",
          'text = name.sub(lambda m: "" if m[0].endswith(":") else "errore", paren.sub("", text))', "text = text",
          "tests/test_error_rules_165.py"),
    Guard("165 727", "searchjob/actions/service.py",
          "    if match := lead.match(text):", "    if match := None:", "tests/test_error_rules_165.py"),
    Guard("724", "searchjob/assistant/tools.py",
          "{without_exception_names(str(exc))[:200]}", "{str(exc)[:200]}", "tests/assistant/test_status_tool.py"),
    # finestra del collaudo F2: chiave locale, colonna del server, testi nascosti allo script, percorsi
    Guard("finestra-collaudo-f2", "searchjob/collaudo/key.py", " or host != LOCAL_HOST:", ":",
          "tests/collaudo/test_api.py::test_key_wrong_or_from_other_host"),
    Guard("finestra-collaudo-f2", "searchjob/collaudo/key.py", 'settings.COLLAUDO_COLONNA != "carlo" or ', "",
          "tests/collaudo/test_api.py::test_key_never_valid_on_capo_server"),
    Guard("finestra-collaudo-f2", "searchjob/api/routes/collaudo.py",
          "if column != settings.COLLAUDO_COLONNA:", "if False:", "tests/collaudo/test_api.py::test_other_column_403"),
    Guard("finestra-collaudo-f2", "searchjob/api/routes/collaudo.py",
          '"carlo": _without_text(s.carlo), "capo": _without_text(s.capo)', '"carlo": s.carlo, "capo": s.capo',
          "tests/collaudo/test_api.py::test_stato_with_key_hides_notes_and_titles"),
    Guard("finestra-collaudo-f2", "searchjob/api/routes/collaudo.py",
          'return r.model_copy(update={"nota": None}) if by_key else r', "return r",
          "tests/collaudo/test_privacy.py::test_spy_strings_stay_in_registry"),
    # missioni del collaudo T2: con la chiave niente titolo del difetto né nota del verdetto
    Guard("missioni-t2", "searchjob/api/routes/collaudo.py",
          's.model_copy(update={"titolo": None}) for s in m.passi', "s for s in m.passi",
          "tests/collaudo/test_api_missions.py::test_key_hides_titles_and_notes"),
    Guard("missioni-t2", "searchjob/api/routes/collaudo.py",
          't.verdetto and t.verdetto.model_copy(update={"nota": None})', "t.verdetto",
          "tests/collaudo/test_api_missions.py::test_key_hides_titles_and_notes"),
    Guard("missioni-t2", "searchjob/api/routes/collaudo.py",
          'return row.model_copy(update={"nota": None}) if by_key else row', "return row",
          "tests/collaudo/test_api_missions.py::test_key_hides_titles_and_notes"),
    Guard("missioni-t2", "searchjob/api/routes/collaudo.py", 'for k, v in e.items() if k != "input"}',
          "for k, v in e.items()}", "tests/collaudo/test_api_missions.py::test_refusals_cite_only_ids"),
    Guard("missioni-t2", "searchjob/collaudo/view.py", "if len({e.id for e in entries}) != len(entries):",
          "if False:", "tests/collaudo/test_missions.py::test_duplicate_ids_make_the_repo_file_invalid"),
    Guard("finestra-collaudo-f2", "searchjob/collaudo/shots.py",
          "not path.is_relative_to(store.registry().resolve()) or ", "",
          "tests/collaudo/test_shots.py::test_link_out_of_registry_rejected"),
    Guard("finestra-collaudo-f4", "../scripts/collaudo.py",
          "not f.name.startswith(KEY_FILE)", "True",
          "tests/scripts/test_collaudo_cli.py::test_copia_zip_without_key"),
    Guard("finestra-collaudo-f4", "../scripts/collaudo.py",
          '"nota": "",', '"nota": str(((st or {}).get("carlo") or {}).get("nota") or ""),',
          "tests/scripts/test_collaudo_cli.py::test_pubblica_schema_and_no_spy"),
    # R6: Duplica ed Elimina solo sulle versioni del proprio profilo; «Rendi più concreto» non inventa fatti
    Guard("errori-r6", "searchjob/cv/versions.py",
          "return cv if cv is not None and cv.profile_id == profile.id else None", "return cv",
          "tests/api/routes/test_cv_versions.py::test_version_of_another_profile_is_not_found"),
    Guard("errori-r6", "searchjob/cv/enrich.py",
          "if any(p.search(text) and not p.search(source) for p in _FACTS):", "if False:",
          "tests/cv/test_enrich.py::test_concrete_point_with_invented_words_is_not_written"),
    Guard("errori-r6", "searchjob/cv/enrich.py", "            if word not in said:", "            if False:",
          "tests/cv/test_enrich.py::test_concrete_point_with_invented_words_is_not_written"),
    # R4: l'età dell'utente non entra nei «gaps» (viaggiano con il resto dell'analisi)
    Guard("errori-r4", "searchjob/jobs/age_limit.py", "controlla il limite d'età indicato.\"",
          "controlla il limite d'età indicato (ne hai {age}).\"",
          "tests/jobs/test_vote_api.py::test_age_limit_note_never_contains_the_users_age"),
    # R5: gli eventi della ricerca sono solo del proprietario del profilo (il flusso parte dopo il controllo)
    Guard("errori-r5", "searchjob/api/routes/search_estimate.py", "dependencies=[Depends(_owner_check)])", ")",
          "tests/jobs/test_ricerche_r5.py::test_events_stream_in_order_resume_and_stay_private"),
    # T6 feed ICS: la rotta senza accesso serve solo il profilo del token giusto, e mai di un utente disattivato
    Guard("funzioni-t6", "searchjob/applications/calendar_token.py", "owner is not None and owner.is_active",
          "owner is not None", "tests/applications/test_calendar_feed.py::test_inactive_owner_gets_404"),
    Guard("funzioni-t6", "searchjob/applications/calendar_token.py",
          ".where(CalendarToken.token_hash == _digest(token))", "",
          "tests/applications/test_calendar_feed.py::test_route_token_wrong_regenerate_and_off"),
    # T6 «Aggiungi al calendario» di un concorso: solo la scadenza di un annuncio del proprio profilo
    Guard("funzioni-t6", "searchjob/applications/calendar_feed.py",
          "if job is None or job.profile_id != profile.id:", "if job is None:",
          "tests/applications/test_calendar_feed.py::test_one_deadline_without_date_or_of_another_profile"),
    # T6 feed ICS: i solleciti sono solo quelli delle candidature del profilo del calendario
    Guard("funzioni-t6", "searchjob/applications/calendar_feed.py",
          'Application.profile_id == profile_id, Application.status == "inviata"', 'Application.status == "inviata"',
          "tests/applications/test_calendar_feed.py::test_two_profiles_two_tokens_each_sees_its_own"),
    # T8: i cataloghi di corsi `solo_link` non si leggono mai
    Guard("T8", "searchjob/jobs/limits.py", "return delicate + links +", "return delicate +",
          "tests/courses/test_su_misura.py::test_coursera_edx_never_read_even_with_lists_off"),
    # T8: le proposte settimanali partono solo con l'interruttore acceso
    Guard("T8", "searchjob/courses/suggest.py",
          "not in done and Preferences.model_validate(p.preferences or {}).courses_weekly]", "not in done]",
          "tests/courses/test_su_misura.py::test_weekly_is_off_by_default_and_once_a_week"),
    # T7: la partita IVA si controlla solo sull'annuncio del proprio profilo; un numero sbagliato non esce
    Guard("funzioni-t7", "searchjob/api/routes/jobs.py",
          'raise HTTPException(404, "Annuncio non trovato")\n    posting = JobPosting.model_validate',
          'pass\n    posting = JobPosting.model_validate',
          "tests/api/routes/test_job_company.py::test_company_route"),
    Guard("funzioni-t7", "searchjob/jobs/vat.py", "if not _valid(vat):", "if False:",
          "tests/jobs/test_vat.py::test_wrong_number_never_leaves"),
    # Indagine N3: una prova in cui il nome della persona resta (nell'estratto o nel sito) non parte verso l'AI
    Guard("978", "searchjob/inquiry/synthesis.py", "if excerpt is None or site is None:", "if False:",
          "tests/inquiry/test_synthesis.py::test_excerpt_where_the_name_survives_does_not_leave"),
    # Indagine N3: le rotte dell'indagine solo per il proprietario del profilo dell'annuncio
    Guard("978", "searchjob/api/routes/inquiry.py", "    get_owned_profile(session, user, job.profile_id)",
          "    pass", "tests/api/routes/test_inquiry.py::test_other_users_get_404"),
    # Indagine N3: con la conferma del costo accesa il primo avvio non fa richieste né lavori
    Guard("978", "searchjob/inquiry/service.py",
          "if get_settings(session).confirm_ai_cost and not confirmed:", "if False:",
          "tests/inquiry/test_service.py::test_cost_confirmation_waits_with_the_estimate_and_no_network"),
    # Indagine N1: la persona solo con ddgs, il privato scartato nel raccoglitore, mai il nome alle API
    Guard("indagine-n1", "searchjob/inquiry/collectors/person.py", "run_queries(ctx.search_person,",
          "run_queries(ctx.search,",
          "tests/inquiry/test_collectors_engines.py::test_person_uses_only_ddgs_with_a_professional_term"),
    Guard("indagine-n1", "searchjob/inquiry/collectors/person.py", "return screen(subject, found), statuses",
          "return found, statuses",
          "tests/inquiry/test_collectors_engines.py::test_person_private_and_social_results_never_leave_the_collector"),
    Guard("indagine-n1", "searchjob/inquiry/relevance.py", "or _private()[1].search(_without(text, names)):", ":",
          "tests/inquiry/test_relevance.py::test_person_private_life_is_dropped"),
    Guard("indagine-n1", "searchjob/inquiry/collectors/common.py",
          'return subject.kind in ("azienda", "agenzia") and bool(query_name(subject.name))',
          "return bool(query_name(subject.name))",
          "tests/inquiry/test_collectors_apis.py::test_person_name_never_reaches_reddit_gdelt_or_hn"),
    Guard("indagine-n1", "searchjob/inquiry/collectors/search.py",
          'if subject.kind not in ("azienda", "agenzia") or not name:', "if not name:",
          "tests/inquiry/test_collectors_engines.py::test_agency_has_eight_queries_and_the_person_none"),
    # Indagine N2: blocco senza secondo tentativo, contesto vuoto, mai la persona né LinkedIn in pagina, robots con
    # l'interruttore, nessuna azione sulla pagina mentre si aspetta il capo, un sito alla volta, quota di Places
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py", "self.ctx.blocked.add(url, why)", "None",
          "tests/inquiry/test_collectors_pages.py::test_a_block_stops_the_site_and_the_other_sites_go_on"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py",
          "            if url in self.ctx.blocked:\n                return Outcome(\"blocked\", url, "
          "reason=self.ctx.blocked.reason(url))\n            if not ok:", "            if not ok:",
          "tests/inquiry/test_collectors_pages.py::test_the_reader_checks_the_blocked_sites_inside_the_slot"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py", "            if not robots_allow(url, ctx):",
          "            if False:",
          "tests/inquiry/test_collectors_pages.py::test_robots_counts_for_every_page_not_only_the_first"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py",
          "        if stopped is not None:\n            ctx.handoffs.append(",
          "        if stopped is not None:\n            self._resume(subject, ctx, walk, link, stopped)\n"
          "            ctx.handoffs.append(",
          "tests/inquiry/test_handoff.py::test_the_automatic_collection_never_waits_for_the_boss"),
    Guard("indagine-n2", "searchjob/inquiry/service.py", "handed = _hand_over(run, progress)", "handed = []",
          "tests/inquiry/test_service.py::test_boss_handoffs_run_after_the_automatic_collection"),
    Guard("indagine-n2", "searchjob/core/browser.py",
          'return browser.new_page(service_workers="block", accept_downloads=False)',
          'return browser.new_page(service_workers="block", accept_downloads=False, storage_state="stato.json")',
          "tests/inquiry/test_collectors_pages.py::test_trustpilot_with_the_domain_reads_the_review_page"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py", "if not wants_company(subject):",
          "if not query_name(subject.name):",
          "tests/inquiry/test_collectors_pages.py::test_never_the_person_and_never_an_empty_name"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py", "if not direct_read_allowed(first):", "if False:",
          "tests/inquiry/test_collectors_pages.py::test_linkedin_is_never_read_in_page"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/pages.py", "if not respects_robots():", "if True:",
          "tests/inquiry/test_collectors_pages.py::test_robots_switch_on_skips_a_forbidding_site"),
    Guard("indagine-n2", "searchjob/inquiry/handoff.py", "hit, _why = blocked(current, html, page=self._page)",
          'self._page.evaluate("1")\n                hit, _why = blocked(current, html, page=self._page)',
          "tests/inquiry/test_handoff.py::test_once_the_boss_solves_it_the_reading_goes_on_alone"),
    Guard("indagine-n2", "searchjob/inquiry/handoff.py", "current = self._status()",
          "current = None",
          "tests/inquiry/test_handoff.py::test_a_plain_error_page_that_never_changes_is_never_unblocked"),
    Guard("indagine-n2", "searchjob/inquiry/handoff.py", "if not ONE_AT_A_TIME.acquire(blocking=False):",
          "if not ONE_AT_A_TIME.acquire(timeout=2):",
          "tests/inquiry/test_handoff.py::test_another_open_window_means_busy_at_once"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/places.py", "if not wants_company(subject):", "if False:",
          "tests/inquiry/test_collectors_official.py::test_agency_gets_the_albo_link_and_the_person_nothing"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/places.py", 'if not self._quota.take(key.get("_id")):',
          "if False:", "tests/inquiry/test_collectors_official.py::test_places_quota_over_or_key_refused"),
    Guard("indagine-n2", "searchjob/settings/places_quota.py", "with _lock, Session(db.engine) as session:",
          "with Session(db.engine) as session:",
          "tests/inquiry/test_collectors_official.py::test_places_quota_is_one_step_for_parallel_subjects"),
    Guard("indagine-n2", "searchjob/inquiry/collectors/official.py", "if not wants_company(subject):", "if False:",
          "tests/inquiry/test_collectors_official.py::test_agency_gets_the_albo_link_and_the_person_nothing"),
    # I4a: nella ricetta del modulo non entra un valore del profilo né un riferimento dello snapshot
    Guard("I4a", "searchjob/applications/forms/recipe.py",
          'return [loc for loc in locators if not any(rx.search(f"{loc.value} {loc.name}") for rx in patterns)]',
          "return list(locators)",
          "tests/applications/test_form_recipe.py::test_values_and_refs_of_the_profile_never_enter_the_recipe_json"),
    Guard("I4a", "searchjob/applications/forms/recipe.py", "if _REF.search(v):", "if False:",
          "tests/applications/test_form_recipe.py::test_snapshot_refs_are_never_saved"),
    # I4a: i valori noti si tolgono solo come parole intere («Ada» non mangia «Adatto»)
    Guard("I4a", "searchjob/applications/forms/drift.py", 'rf"(?<!\\w){re.escape(v)}(?!\\w)"', "re.escape(v)",
          "tests/applications/test_form_drift.py::test_known_value_inside_a_word_is_not_removed"),
    # I7: in automatico niente somiglianza; campi riservati mai; alias solo su risposte del proprio profilo
    Guard("I7", "searchjob/profiles/answers.py", "    if auto:\n", "    if False:\n",
          "tests/profiles/test_answers_resolve.py::test_find_answer_is_never_called_in_auto_mode"),
    Guard("I7", "searchjob/profiles/answers.py", "if kind in _NEVER or _RESERVED_TEXT.search(question):", "if False:",
          "tests/profiles/test_answers_resolve.py::test_forbidden_kinds_are_never_answered"),
    Guard("I7", "searchjob/profiles/answers.py", "not _usable(session.get(Answer, answer_id), profile_id)", "False",
          "tests/profiles/test_answers_resolve.py::test_alias_cannot_point_to_another_profile_or_to_a_pending_question"),
    # I7: la risposta aperta dice solo i fatti della lettera
    Guard("I7", "searchjob/applications/letter.py", " or facts_beyond(sheet, answer, text):", ":",
          "tests/applications/test_open_answer.py::test_an_unfaithful_or_long_answer_is_missing"),
    # I7 + I2: la lettera citata si verifica sulle sue voci, e il cancello riconosce il `ref` della banca di `resolve`
    Guard("I7", "searchjob/applications/letter.py", "items = align(text, cited) if cited else",
          "items = [] if cited else",
          "tests/applications/test_open_answer.py::test_letter_of_the_copywriter_is_checked_on_its_cited_entries"),
    Guard("I7", "searchjob/profiles/__init__.py", 'uuid.UUID(answer_id.removeprefix("answer:"))',
          "uuid.UUID(answer_id)",
          "tests/applications/test_gate_final.py::test_the_ref_given_by_resolve_keeps_who_wrote_the_answer"),
    # I7 (revisione): la risposta dalla lettera si verifica solo sulla stessa lettera, verificata, senza fatti in più
    Guard("I7", "searchjob/applications/final_check.py", "if item.ref != letter_ref(paragraphs):", "if False:",
          "tests/applications/test_gate_final.py::test_an_answer_from_another_or_unverified_letter_blocks"),
    Guard("I7", "searchjob/applications/final_check.py",
          "if unsupported(provenance(sheet, align(body, shown.cited), words)):", "if False:",
          "tests/applications/test_gate_final.py::test_an_answer_from_another_or_unverified_letter_blocks"),
    Guard("I7", "searchjob/applications/final_check.py", 'return not facts_beyond(sheet, item.text, "\\n".join(paragraphs))',
          "return True", "tests/applications/test_gate_final.py::test_an_answer_that_adds_facts_to_the_saved_letter_blocks"),
    Guard("I7", "searchjob/applications/forms/run.py", "        except (VaultLocked, OSError):\n            logger.warning(\"Immagini",
          "        except ZeroDivisionError:\n            logger.warning(\"Immagini",
          "tests/applications/test_form_run_replay.py::test_screenshots_that_cannot_be_saved_never_leave_a_sent_form_in_progress"),
    # «Impara un sito» PR3, correzione a mano: login su un altro dominio solo https e solo con l'indirizzo visto
    Guard("R9d-pr3", "searchjob/api/routes/sources_learn_ctl.py",
          'if not same_site(body.login_url, source.config.get("url") or ""):', "if False:",
          "tests/api/routes/test_sources_learn_ctl.py::test_correct_login_url_other_domain_asks_with_the_full_address"),
    Guard("R9d-pr3", "searchjob/api/routes/sources_learn_ctl.py",
          "if not (body.confirm_login and body.confirm_login_url == body.login_url):",
          "if not body.confirm_login:",
          "tests/api/routes/test_sources_learn_ctl.py::test_correct_login_confirmation_is_for_the_address_the_user_saw"),
    Guard("R9d-pr3", "searchjob/api/routes/sources_learn_ctl.py",
          'if not body.login_url.lower().startswith("https://"):', "if False:",
          "tests/api/routes/test_sources_learn_ctl.py::test_correct_login_on_another_site_must_be_https"),
    Guard("R9d-pr3", "searchjob/api/routes/sources_learn_ctl.py",
          'model_config = ConfigDict(extra="forbid")\n    list_item: str | None',
          'model_config = ConfigDict(extra="ignore")\n    list_item: str | None',
          "tests/api/routes/test_sources_learn_ctl.py::test_correct_refuses_the_start_url_even_next_to_valid_fields"),
    # «Rivedi da capo» usa l'AI: il «sì» al costo del primo giro non si riusa
    Guard("R9d-pr3", "searchjob/api/routes/sources_learn_ctl.py", "confirmed=bool(body and body.confirmed))",
          "confirmed=True)", "tests/api/routes/test_sources_learn_ctl.py::test_review_never_reuses_the_old_cost_yes"),
    # R10a Aziende e CV: referente dalla propria rubrica; agenzia, CV inviato e blocco azienda solo del proprio profilo
    Guard("R10a", "searchjob/api/routes/agencies.py", "if contact is None or contact.profile_id != profile_id:",
          "if contact is None:", "tests/companies/test_agencies.py::test_referent_of_another_profile_is_refused"),
    Guard("R10a", "searchjob/api/routes/agencies.py", "    get_owned_profile(session, user, row.profile_id)\n    return row\n",
          "    return row\n", "tests/companies/test_agencies.py::test_other_users_get_404"),
    Guard("R10a", "searchjob/api/routes/applications.py",
          "    get_owned_profile(session, user, app.profile_id)\n    return app\n", "    return app\n",
          "tests/applications/test_r10_snapshot.py::test_cv_of_another_user_is_404"),
    Guard("R10a", "searchjob/api/routes/companies.py",
          "    return get_owned_profile(session, user, company.profile_id), company\n", "    return None, company\n",
          "tests/companies/test_overview.py::test_other_users_get_404_and_empty_note_clears"),
    # «Rivedi» rilegge il sito per l'AI: il referente della pagina non arriva mai al cloud
    Guard("R10a", "searchjob/jobs/recipe_learn.py", '"html": strip_people(reduced)', '"html": reduced',
          "tests/jobs/test_site_learn.py::test_review_never_sends_third_party_people_to_the_cloud"),
    # C0: l'invio da solo resta spento finché manca un pezzo, anche con «Da solo» acceso (spec dell'invio §6.3)
    Guard("C0", "searchjob/applications/gate.py",
          "return not missing_pieces() and bool(live_settings(session).auto_apply)",
          "return bool(live_settings(session).auto_apply)",
          "tests/applications/test_invio_contratti.py::test_auto_send_stays_off_while_a_piece_is_missing"),
    # C0: in «Da solo» vale solo una risposta con provenienza esatta e citata (spec dell'invio §4.5)
    Guard("C0", "searchjob/profiles/answers.py", "return found.source in AUTO_SOURCES and bool(found.ref)",
          "return bool(found.ref)",
          "tests/profiles/test_answers_resolve.py::test_resolved_without_ref_is_not_usable_in_auto_mode"),
    # I2 (decisione tecnica di Carlo del 07/12/2026): ogni fatto sta nella voce citata dal Copywriter (spec §6.5)
    Guard("I2", "searchjob/cv/fidelity.py", "if parts is None or not _backed(key, parts))", "if parts is None)",
          "tests/cv/test_provenance.py::test_a_fact_missing_from_the_cited_entry_blocks"),
    # I2: una frase cita al massimo una voce di lavoro o di studio
    Guard("I2", "searchjob/cv/fidelity.py", "sum(p.startswith(_MAIN) for p in parts) > 1",
          "sum(p.startswith(_MAIN) for p in parts) > 9",
          "tests/cv/test_provenance.py::test_a_fact_missing_from_the_cited_entry_blocks"),
    # I2: un requisito dell'annuncio in una frase che cita una voce deve stare in quella voce
    Guard("I2", "searchjob/cv/fidelity.py", "elif (_keyword(low) and _near(stem, ad.asks)",
          "elif (False and _near(stem, ad.asks)",
          "tests/cv/test_provenance.py::test_a_fact_missing_from_the_cited_entry_blocks"),
    # I2 (revisione #241): cortesie e chiusure dell'annuncio non sono parole chiave
    Guard("I2", "searchjob/cv/fidelity.py", "and not _near(_stem(low), _GENERIC_STEMS)", "",
          "tests/cv/test_provenance.py::test_a_true_letter_passes_against_a_realistic_ad"),
    # I2 (revisione #241): senza riferimento le parole chiave dell'annuncio sono fatti, il titolo no
    Guard("I2", "searchjob/cv/fidelity.py", "and (cited or not _near(stem, ad.title))):", "and cited):",
          "tests/cv/test_provenance.py::test_a_fact_without_reference_is_a_fact_without_origin"),
    # I2: un segno `[[…]]` scritto male non parte mai e la frase resta senza voce
    Guard("I2", "searchjob/applications/letter.py", "if clean != chunk:  # mai", "if False:  # mai",
          "tests/applications/test_letter.py::test_a_malformed_reference_never_reaches_the_text_and_counts_as_none"),
    # I2: tutta la scheda vale solo per le risposte nate dalla scheda (`seed_from_sheet`)
    Guard("I2", "searchjob/applications/final_check.py", "return WHOLE_SHEET if from_sheet else None",
          "return WHOLE_SHEET",
          "tests/applications/test_gate_final.py::test_only_answers_born_from_the_sheet_are_checked_on_the_whole_sheet"),
    # I2: ruoli e competenze del profilo sono fatti anche in minuscolo
    Guard("I2", "searchjob/cv/fidelity.py", "and (cited or not set(p.split()) <= ad.title)", "and False",
          "tests/cv/test_provenance.py"),
    # I2: la lettera si verifica in `gate.pre`, e i fatti senza voce la fanno rifare una volta
    Guard("I2", "searchjob/applications/gate.py",
          "if invented := cv.unsupported(cv.provenance(sheet, cv.align(letter, shown.cited), final_check.ad_words(job))):",
          "if invented := []:", "tests/applications/test_gate_pre_material.py"),
    Guard("I2", "searchjob/applications/auto_apply.py", "if verdict.code in gate.REWRITE:",
          'if verdict.code == "selezionatore":', "tests/applications/test_auto_apply.py"),
    # I1b: in `gate.final` all'AI vanno solo i segnaposti dei campi del profilo e il testo filtrato per tipo (§6.1)
    Guard("I1b", "searchjob/applications/final_check.py", "tokens.append(token)", "tokens.append(f.text)",
          "tests/applications/test_gate_final.py"),
    Guard("I1b", "searchjob/applications/final_check.py", '"testo": redact.redact(f.text, known)', '"testo": f.text',
          "tests/applications/test_gate_final.py"),
    Guard("I1b", "searchjob/applications/final_check.py", "if redact.differs(token):", "if False:",
          "tests/applications/test_gate_final.py"),
    Guard("I1b", "searchjob/applications/final_check.py", "if auto and (loose", "if False and (loose",
          "tests/applications/test_gate_final.py"),
    # I1b: senza il sì del cancello il modulo non clicca «Invia»
    Guard("I1b", "searchjob/applications/forms/agent.py", "before_submit(list(items.values()))) is not None:",
          "before_submit(list(items.values()))) is not None and False:", "tests/applications/test_before_submit.py"),
    # I1b (revisione #253): «Da solo» arriva fino al lavoro del modulo; nessun invio senza il cancello; le risposte
    # non scritte dal capo passano fedeltà e filtro dell'AI
    Guard("I1b", "searchjob/applications/send.py", "auto=is_auto(user_email))", "auto=False)",
          "tests/applications/test_form_final_gate.py"),
    Guard("I1b", "searchjob/applications/forms/agent.py", "    if submit and before_submit is None:",
          "    if False:", "tests/applications/test_before_submit.py"),
    Guard("I1b", "searchjob/applications/final_check.py", "for f in (f for f in free if not _by_the_boss(",
          "for f in (f for f in free if False and not _by_the_boss(", "tests/applications/test_gate_final.py"),
    # I1b: il Selezionatore ferma la lettera in `gate.pre`; firma e saluto con un nome non vanno all'AI
    Guard("I1b", "searchjob/applications/gate.py", "return None if judgement.passes else",
          "return None if True else", "tests/applications/test_gate_pre_material.py"),
    Guard("I1b", "searchjob/applications/selector.py", 'return _GREETING.sub("", letter, count=1)', "return letter",
          "tests/applications/test_gate_pre_material.py"),
    # I4b: mai due invii (un «Avanti» prudente superato blocca ogni nuova corsa), ritmo prima del browser,
    # riesecuzione solo con l'interruttore acceso, un solo tentativo del task, claim tenuto se qualcosa può essere partito
    Guard("I4b", "searchjob/applications/forms/run.py", 'STARTED = ("invio_in_corso", "percorso_avviato")',
          'STARTED = ("invio_in_corso",)',
          "tests/applications/test_form_run_replay.py::test_crash_after_a_committing_step_never_runs_again"),
    Guard("I4b", "searchjob/applications/forms/run.py", "if auto and submit and (wait := claims.pace_wait(",
          "if False and (wait := claims.pace_wait(",
          "tests/applications/test_form_run_replay.py::test_pace_per_site_defers_before_opening_the_browser"),
    Guard("I4b", "searchjob/applications/forms/run.py", "if auto and submit and gate.auto_send_enabled(session) else",
          "if auto and submit else",
          "tests/applications/test_form_run_replay.py::test_switched_off_while_checking_the_pace_never_replays"),
    Guard("I4b", "searchjob/applications/forms/run.py", 'lane="interactive", max_attempts=1)', 'lane="interactive")',
          "tests/core/test_tasks.py::test_the_form_task_has_a_single_attempt"),
    Guard("I4b", "searchjob/applications/forms/run.py",
          'if app.status not in ("inviata", "in_compilazione") and not _submit_started(session, app):',
          'if app.status not in ("inviata", "in_compilazione"):',
          "tests/applications/test_form_run_replay.py::test_failure_after_a_committing_step_is_uncertain_and_never_retried"),
    Guard("I4b", "searchjob/applications/quick_apply.py", 'in_(("invio_in_corso", "percorso_avviato"))',
          'in_(("invio_in_corso",))', "tests/applications/test_quick_apply.py::test_maybe_sent_needs_explicit_resend"),
    # I4b (revisione #256): il cancello prima di ogni «Avanti» prudente, un solo task valido dopo un rinvio,
    # scritture dubbie che tengono prudente il passo, fase presa alla partenza della richiesta
    Guard("I4b", "searchjob/applications/forms/agent.py",
          "if before_advance and (block := before_advance(list(items.values()))) is not None:",
          "if before_advance and (block := before_advance(list(items.values()))) is not None and False:",
          "tests/applications/test_before_submit.py"),
    Guard("I4b", "searchjob/applications/forms/replay.py",
          "block := before_advance(list(filled))) is not None:",
          "block := before_advance(list(filled))) is not None and False:",
          "tests/applications/test_form_replay.py::test_a_committing_next_asks_the_gate_first_and_a_no_stays_on_the_step"),
    Guard("I4b", "searchjob/applications/forms/run.py", "return bool(deferred) and turn == str(deferred[-1].id)",
          "return True", "tests/applications/test_form_run_replay.py::test_a_task_with_a_turn_that_is_not_the_last_one_never_runs"),
    Guard("I4b", "searchjob/applications/forms/run.py", "        return not deferred\n", "        return True\n",
          "tests/applications/test_form_run_replay.py::test_a_deferred_form_runs_only_from_its_own_task"),
    Guard("I4b", "searchjob/applications/forms/run.py",
          "asked = filled if free - approved else [f for f in filled if f not in free]", "asked = filled",
          "tests/applications/test_form_run_replay.py::test_the_selector_reads_only_when_a_free_answer_is_new"),
    Guard("I4b", "searchjob/applications/forms/network.py", "or site in ANALYTICS_SITES:",
          "or site in ANALYTICS_SITES or site not in self.sites:", "tests/applications/test_form_network.py"),
    Guard("I4b", "searchjob/applications/forms/network.py",
          "phase = self._started.pop(id(request), (request, self.phase))[1]", "phase = self.phase",
          "tests/applications/test_form_network.py"),
    # I5: mai reimparare dopo un passo che registra, i campi dell'AI chiedono il capo, nessun dato al mappatore,
    # la pagina ferma non si impara come passo nuovo
    Guard("I5", "searchjob/applications/forms/run.py",
          'if result.submitted or result.code != "altro" or _submit_started(session, app):',
          'if result.submitted or result.code != "altro":',
          "tests/applications/test_form_run_replay.py::test_never_relearns_after_a_started_path_or_a_send"),
    Guard("I5", "searchjob/applications/forms/run.py", "if pending := recipes.pending_mapping(adapted.row):",
          "if pending := []:",
          "tests/applications/test_form_run_replay.py::test_fields_linked_by_the_ai_ask_the_capo_before_running_again"),
    Guard("I5", "searchjob/applications/forms/relearn.py", 'text = rx.sub(" ", text)', "pass",
          "tests/applications/test_form_relearn.py::test_no_profile_value_or_contact_reaches_the_mapper_prompt"),
    Guard("I5", "searchjob/applications/forms/relearn.py", "return Adapted(note=STUCK)", "pass",
          "tests/applications/test_form_relearn.py::test_a_stuck_page_is_not_learned_as_the_next_step"),
    # I5: un nome simile non porta mai un campo vietato, un altro canonico o la risposta di una domanda vecchia
    Guard("I5", "searchjob/applications/forms/relearn.py",
          'if kind not in ("sconosciuta", _kind_of(prior)):', "if False:",
          "tests/applications/test_form_relearn.py::test_a_similar_name_never_carries_a_wrong_or_stale_answer"),
    Guard("I5", "searchjob/applications/forms/relearn.py", 'return prior.model_copy(update={"canonical": f.label})',
          "return prior",
          "tests/applications/test_form_relearn.py::test_a_similar_name_never_carries_a_wrong_or_stale_answer"),
    # T5: avvisi del sistema operativo, testo mai nello script e mai dati di altri utenti o riservati fuori dall'app
    Guard("T5", "searchjob/notifications/system.py", "([exe, *_POWERSHELL_ARGS], {**env, **texts})",
          "([exe, *_POWERSHELL_ARGS, title], {**env, **texts})",
          "tests/notifications/test_system.py::test_malicious_title_never_enters_the_script"),
    Guard("T5", "searchjob/notifications/system.py",
          "return {k: v for k in ENV_ALLOWED if (v := os.environ.get(k)) is not None}", "return dict(os.environ)",
          "tests/notifications/test_system.py::test_environment_is_an_allow_list"),
    Guard("T5", "searchjob/notifications/system.py", '"--app-name=SearchJob", "--", title, body]',
          '"--app-name=SearchJob", title, body]',
          "tests/notifications/test_system.py::test_option_like_text_is_never_read_as_an_option"),
    Guard("T5", "searchjob/notifications/system.py", 'f" {out[: limit - 1]}" if out.startswith("-") else out', "out",
          "tests/notifications/test_system.py::test_option_like_text_is_never_read_as_an_option"),
    Guard("T5", "searchjob/notifications/system.py", '_LOCAL_PATH = re.compile(r"/(?!/)[A-Za-z0-9/_.\\-?=&#]*")',
          '_LOCAL_PATH = re.compile(r".*")', "tests/notifications/test_system.py::test_link_only_a_local_path"),
    Guard("T5", "searchjob/notifications/service.py",
          "return owner is not None and owner.email.lower() == settings.FIRST_SUPERUSER.lower()", "return True",
          "tests/notifications/test_reminders.py::test_other_users_never_reach_the_pc"),
    Guard("T5", "searchjob/notifications/service.py", "return title if kind in SAFE_TITLE else",
          "return title if True else", "tests/notifications/test_reminders.py::test_outside_title_only_for_safe_kinds"),
    Guard("T5", "searchjob/notifications/reminders.py", "to_system=sent < DEADLINE_TOASTS", "to_system=True",
          "tests/notifications/test_reminders.py::test_many_deadlines_make_two_toasts_and_a_summary"),
    # I8: un invio non è mai «confermato» da un solo segnale (spec dell'invio §4.6)
    Guard("I8", "searchjob/applications/forms/outcome.py", "if e.email or (e.page and e.request):",
          "if e.email or e.page or e.request:",
          "tests/applications/test_form_outcome.py::test_verdict_needs_two_signals_or_the_email"),
    # I8: GraphQL risponde 200 anche quando rifiuta l'invio: `errors` nel JSON non è una prova
    Guard("I8", "searchjob/applications/forms/outcome.py", "(status >= 300 or not _has_errors(response))", "True",
          "tests/applications/test_form_outcome.py::test_a_failed_first_request_is_no_signal"),
    # I8 (seconda parte): un esito incerto blocca ogni nuovo invio automatico, prima del browser e prima del clic
    Guard("I8", "searchjob/applications/sent_outcome.py", "return app.outcome == UNCERTAIN", "return False",
          "tests/applications/test_form_outcome_run.py::test_no_signal_after_the_click_is_uncertain_and_never_retried"),
    Guard("I8", "searchjob/applications/forms/run.py", "if auto and submit and sent_outcome.blocks_auto(app):",
          "if False:",
          "tests/applications/test_form_outcome_run.py::test_no_signal_after_the_click_is_uncertain_and_never_retried"),
    Guard("I8", "searchjob/applications/gate.py", "if auto and sent_outcome.blocks_auto(app):", "if False:",
          "tests/applications/test_sent_outcome.py::test_uncertain_blocks_every_new_automatic_send"),
    Guard("I8", "searchjob/applications/stops.py", 'if code == "esito_incerto":', "if False:",
          "tests/applications/test_sent_outcome.py::test_a_stop_for_an_uncertain_outcome_marks_the_application"),
    # I8: «inviata» = clic fatto; l'esito si salva anche dal modulo compilato, mai dal solo testo
    Guard("I8", "searchjob/applications/forms/run.py",
          "        sent_outcome.record(session, app, result.evidence or NO_EVIDENCE)\n        if result.evidence",
          "        if result.evidence", "tests/applications/test_form_outcome_run.py"),
    Guard("I8", "searchjob/applications/gate.py", "    if sent_outcome.blocks_auto(app):  # un invio",
          "    if False:  # un invio", "tests/applications/test_sent_outcome.py::test_uncertain_blocks_every_new_automatic_send"),
    # I8 (revisione #243): sfida o crash dopo il clic → incerto e `sent_at` per il tetto
    Guard("I8", "searchjob/applications/forms/run.py", '    app.outcome = "incerto"\n    sent_outcome.mark_clicked',
          "    sent_outcome.mark_clicked",
          "tests/applications/test_form_outcome_run.py::test_a_challenge_opened_by_the_click_is_uncertain"),
    Guard("I8", "searchjob/applications/sent_outcome.py", "    if app.sent_at is None and (marks",
          "    if False and (marks", "tests/applications/test_form_outcome_run.py"),
    # I8: conta l'ora di arrivo della mail, non quella della lettura
    Guard("I8", "searchjob/mail/replies.py", "_reply_like(msg, session.get(Job, app.job_id)), received=msg.date)",
          "_reply_like(msg, session.get(Job, app.job_id)))",
          "tests/mail/test_replies.py::test_the_reply_event_keeps_the_arrival_time_of_the_email"),
    # I8: l'email di conferma vale solo se arrivata dopo il clic
    Guard("I8", "searchjob/applications/sent_outcome.py", "return any(_aware(r) >= since for r in replies)",
          "return bool(replies)", "tests/applications/test_sent_outcome.py"),
    # I8 (chiusura della pila): un «Avanti» di `fill_form` lascia `percorso_avviato`, l'anteprima non lo clicca
    Guard("I8", "searchjob/applications/forms/agent.py", "            if not submit:  # anteprima",
          "            if False:  # anteprima", "tests/applications/test_before_submit.py::test_a_preview_never_clicks_next"),
    Guard("I8", "searchjob/applications/forms/run.py",
          '            _event(session, app, "percorso_avviato", "Passo senza ricetta")\n', "",
          "tests/applications/test_form_run_replay.py::test_a_next_passed_by_the_agent_is_never_run_again"),
    # I5b con I8: la prima ricetta nasce solo da un clic confermato dalla pagina, mai dalla sola richiesta
    Guard("I5b", "searchjob/applications/forms/run.py",
          "        if result.evidence is not None and result.evidence.page:  # confermato",
          "        if True:  # confermato",
          "tests/applications/test_form_run_replay.py::test_a_click_not_confirmed_by_the_page_saves_no_recipe"),
    # aggancio dell'invio: la risposta dalla lettera solo in «Da solo», i dati riservati mai nella banca né compilati
    Guard("aggancio", "searchjob/applications/forms/run.py",
          'if auto and isinstance(found, Missing) and kind == "aperta"', 'if isinstance(found, Missing) and kind == "aperta"',
          "tests/applications/test_form_answers.py::test_with_the_boss_confirming_an_open_question_stays_to_the_boss"),
    Guard("aggancio", "searchjob/applications/forms/replay.py", "in BANK and not reserved else None",
          "in BANK else None", "tests/applications/test_form_answers.py::test_a_reserved_question_never_goes_to_the_bank_queue"),
    Guard("aggancio", "searchjob/applications/forms/replay.py", "if (kind := _kind(rule)) in NEVER:",
          "if (kind := _kind(rule)) in ():",
          "tests/applications/test_form_answers.py::test_a_reserved_question_in_the_replay_is_left_to_the_boss_and_never_asked"),
    # aggancio: il cancello controlla l'opzione riletta dalla pagina, mai una diversa dal piano
    Guard("aggancio", "searchjob/applications/forms/agent.py", "(None, shown) if same_choice(value, shown) else",
          "(None, shown) if True else",
          "tests/applications/test_before_submit.py::test_an_option_other_than_the_plan_stops_before_the_click"),
    Guard("aggancio", "searchjob/applications/forms/replay.py", "                if not same_choice(text, shown",
          "                if False and not same_choice(text, shown",
          "tests/applications/test_form_answers.py::test_replay_stops_when_the_page_shows_another_option"),
    # aggancio: un nome di campo riservato vince sul `canonical` noto
    Guard("aggancio", "searchjob/applications/forms/replay.py", "named := classify(FormField(ref=\"\", role=rule.role, "
          "label=rule.name))) in RESERVED:", "named := classify(FormField(ref=\"\", role=rule.role, "
          "label=rule.name))) in ():",
          "tests/applications/test_form_answers.py::test_a_reserved_name_stops_as_sensitive_even_with_a_known_canonical"),
    # T1: recapiti e rete LinkedIn al client MCP solo con il sì dell'utente; nomi dei contatti sempre mascherati
    Guard("T1-1", "searchjob/api/mcp_server/read_tools.py", "if (con_recapiti or rete_linkedin) and not confirm:",
          "if False:", "tests/mcp_server/test_mcp_tools.py::test_contact_details_only_after_the_user_says_yes"),
    Guard("T1-1", "searchjob/api/mcp_server/read_tools.py", "        text = _masker(c, flags)",
          "        text = lambda v, f=flags: clean(v, f)  # noqa: E731",
          "tests/mcp_server/test_mcp_tools.py::test_every_contact_name_is_masked_and_search_skips_details"),
    # T1: la rete LinkedIn importata resta nascosta nella rubrica e nella ricerca veloce
    Guard("T1", "searchjob/api/routes/contacts.py", "    if not rete_linkedin:\n", "    if False:\n",
          "tests/contacts/test_linkedin_network.py::test_import_writes_hidden_network_and_list_shows_it_only_on_request"),
    Guard("T1", "searchjob/quicksearch/service.py", "AND contact.origin != 'linkedin' ", "",
          "tests/quicksearch/test_quicksearch.py::test_at_most_eight_per_kind_and_few_queries"),
    # T1: il nome del contatto entra nei valori noti della chiamata all'AI (un `motivo` che lo cita esce mascherato)
    Guard("T1", "searchjob/ai/runner.py", "known_values(session, profile_id) | (known_extra or {})",
          "known_values(session, profile_id)",
          "tests/contacts/test_linkedin_network.py::test_free_reason_citing_the_contact_goes_out_masked"),
    # T1 (revisione): testo di terzi ripulito, contatti nati altrove non riempiti, URL breve tra i valori noti
    Guard("T1-7", "searchjob/contacts/actions.py", "return sanitize_external(text)[0] if text else text", "return text",
          "tests/contacts/test_linkedin_network.py::test_role_and_company_from_the_csv_are_sanitized"),
    Guard("T1-8", "searchjob/contacts/linkedin_import.py", "_FIELDS if contact.origin == LINKEDIN else ()", "_FIELDS",
          "tests/contacts/test_linkedin_import.py::test_remove_network_deletes_only_the_linkedin_contacts"),
    Guard("T1-9", "searchjob/contacts/linkedin_import.py", "session.expire_on_commit = False", "pass",
          "tests/contacts/test_linkedin_import.py::test_second_import_does_not_reload_contacts_one_by_one"),
    Guard("T1-10", "searchjob/contacts/service.py", '"contatto_url_breve":', '"contatto_url_corto":',
          "tests/contacts/test_linkedin_import.py::test_contact_known_has_the_url_without_scheme_and_www"),
    # T1-3: «non contattare» vale anche per un contatto senza email né telefono
    Guard("T1-3", "searchjob/contacts/service.py", '    if contact.status == "do_not_contact":\n        return "Ha chiesto',
          '    if False:\n        return "Ha chiesto',
          "tests/contacts/test_linkedin_network.py::test_do_not_contact_blocks_a_contact_without_email"),
    # accensione (tappa I11): l'interruttore vale fino al clic, solo per i profili dell'amministratore; profilo vuoto
    Guard("I11-1", "searchjob/applications/gate.py", "    if auto and not auto_send_enabled(session):",
          "    if False:", "tests/applications/test_auto_send_switch.py::"
          "test_final_stops_the_click_when_the_boss_switches_off_after_queueing"),
    Guard("I11-1", "searchjob/applications/gate.py", "    if auto and not owner_is_admin(session, profile):",
          "    if False:", "tests/applications/test_auto_send_switch.py::"
          "test_final_never_clicks_by_itself_for_a_profile_of_another_user"),
    Guard("I11-1", "searchjob/applications/gate.py", "    if auto and empty_profile(profile):", "    if False:",
          "tests/applications/test_invio_contratti.py::test_final_lets_a_profile_with_data_through_the_empty_profile_rule"),
    Guard("I11-1", "searchjob/applications/gate.py", "    if empty_profile(profile):  # profilo vuoto",
          "    if False:  # profilo vuoto",
          "tests/applications/test_auto_send_switch.py::test_pre_stops_an_empty_profile_before_the_selector"),
    Guard("I11-1", "searchjob/applications/gate.py",
          "return owner is not None and owner.is_active and owner.is_superuser", "return owner is not None",
          "tests/applications/test_auto_send_switch.py::test_send_due_skips_the_profiles_of_other_users"),
    Guard("I11-1", "searchjob/applications/forms/run.py",
          "    if auto and submit and not gate.auto_send_for(session, profile):", "    if False:",
          "tests/applications/test_auto_send_switch.py::test_queued_form_task_switched_off_never_opens_the_browser"),
    Guard("I11-1", "searchjob/applications/auto_apply.py", "            if gate.owner_is_admin(session, profile):",
          "            if True:",
          "tests/applications/test_auto_send_switch.py::test_the_hourly_round_queues_only_the_admin_profiles"),
    Guard("I11-1", "searchjob/applications/followup.py",
          "if profile is None or not gate.owner_is_admin(session, profile):", "if profile is None:",
          "tests/applications/test_auto_send_switch.py::test_automatic_followups_skip_the_profiles_of_other_users"),
    # I11-7: la ricetta spunta il consenso obbligatorio con la regola fissa della prima corsa, solo se obbligatorio
    Guard("I11-7", "searchjob/applications/forms/replay.py", 'if _kind(rule) == "privacy_consenso":', "if False:",
          "tests/applications/test_form_fields.py::test_a_learned_recipe_answers_the_consent_with_the_same_fixed_rule"),
    Guard("I11-7", "searchjob/applications/forms/replay.py",
          "consent_choice(rule.kind, rule.options) if rule.required else None", "consent_choice(rule.kind, rule.options)",
          "tests/applications/test_form_fields.py::test_a_learned_recipe_answers_the_consent_with_the_same_fixed_rule"),
    # Consensi: terzi, marketing e newsletter mai spuntati da soli; obbligatorio o già spuntato → «altro», decide il capo
    Guard("Consensi", "searchjob/applications/forms/agent.py", "        if plan.consents:", "        if False:",
          "tests/applications/test_form_consents.py::test_the_form_stops_with_altro_and_leaves_the_consents_alone"),
    Guard("Consensi", "searchjob/applications/forms/fields.py",
          "if consent.beyond_application(f.kind, f.label, f.options, f.near):", "if False:",
          "tests/applications/test_form_consents.py::test_plan_stops_on_a_required_consent_beyond_the_application"),
    Guard("Consensi", "searchjob/applications/forms/replay.py", "        if _beyond(rule, now):", "        if False:",
          "tests/applications/test_form_consents.py::test_replay_stops_with_altro_on_a_required_consent_of_an_old_recipe"),
    Guard("Consensi", "searchjob/applications/forms/replay.py", "if preset := next(", "if preset := None and next(",
          "tests/applications/test_form_consents.py::test_replay_stops_on_a_box_ticked_by_the_site_outside_the_recipe"),
]


def _pytest(root: Path, tests: list[str]) -> int:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}  # niente .pyc del file mutato
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests], cwd=root,
                          env=env, capture_output=True, timeout=600, check=False).returncode


def _backup(path: Path) -> Path:
    return path.with_name(path.name + ".mutazione")


def _restore(path: Path) -> None:
    _backup(path).replace(path)


def _recover(guards: list[Guard], root: Path) -> list[str]:
    """Una copia rimasta vuol dire che un giro è stato interrotto: il file torna com'era, a meno che nel frattempo
    sia stato cambiato (allora non si sovrascrive e si segnala)."""
    found = []
    for file in dict.fromkeys(g.file for g in guards):
        path = root / file
        if not _backup(path).is_file():
            continue
        saved = _backup(path).read_bytes().decode("utf-8")
        current = path.read_bytes().decode("utf-8")
        mutated = {saved.replace(g.original, g.mutated) for g in guards if g.file == file}
        if current == saved or current in mutated:
            _backup(path).replace(path)
            sys.stderr.write(f"mutazioni: ripristinato {file} dopo un giro interrotto\n")
        else:
            found.append(f"{file}: è rimasta la copia {_backup(path).name} ma il file è cambiato: controlla a mano")
    return found


def run(guards: list[Guard], root: Path = BACKEND) -> list[str]:
    """I problemi trovati; elenco vuoto = ogni mutazione è rilevata."""
    if stale := _recover(guards, root):
        return stale
    # prima sugli originali: un test rotto o inesistente farebbe sembrare «rilevata» ogni mutazione
    if _pytest(root, sorted({g.test for g in guards})) != 0:
        return ["i test delle guardie falliscono già sul codice originale"]
    found = []
    for guard in guards:
        path = root / guard.file
        source = path.read_bytes()
        text = source.decode("utf-8")
        if text.count(guard.original) != 1:
            found.append(f"{guard.file} (errori {guard.errors}): il testo originale non compare una volta sola")
            continue
        _backup(path).write_bytes(source)  # su disco prima di mutare: sopravvive a un processo ucciso
        try:
            path.write_bytes(text.replace(guard.original, guard.mutated).encode("utf-8"))
            code = _pytest(root, [guard.test])
        finally:
            _restore(path)
        if code != 1:  # 1 = test falliti; 0 = verde senza la guardia; altro = il test non è partito
            found.append(f"{guard.file} (errori {guard.errors}): mutazione NON rilevata da {guard.test} "
                         f"(pytest {code})")
    return found


def part(guards: list[Guard], value: str) -> list[Guard]:
    """`MUTAZIONI_PARTE=2/3`: le guardie a turno (la CI le divide in job paralleli); vuoto = tutte."""
    if not value:
        return guards
    i, n = (int(x) for x in value.split("/"))
    if not 1 <= i <= n:
        raise ValueError(f"MUTAZIONI_PARTE fuori intervallo: {value!r}")
    return guards[i - 1::n]


def main() -> int:
    guards = part(GUARDS, os.environ.get("MUTAZIONI_PARTE", ""))
    found = run(guards)
    for problem in found:
        sys.stderr.write(problem + "\n")
    if not found:
        sys.stdout.write(f"mutazioni: {len(guards)} guardie su {len(guards)} rilevate\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
