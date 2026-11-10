# Termini d'uso degli abbonamenti AI (verifica del 10/11/2026)

## Claude (Pro/Max) — CONSENTITO solo con il binario `claude -p`; VIETATO con Agent SDK + OAuth dell'abbonamento
- https://code.claude.com/docs/en/legal-and-compliance:
  «Anthropic does not permit third-party developers to offer Claude.ai login into their own applications, or to
  route requests through Free, Pro, Max, or Ultra plan credentials on behalf of their users… developers may not
  collect, store, or intermediate Claude.ai credentials or session tokens». Eccezione: «Nor does it prevent an end
  user from signing in to the unmodified Claude Code binary with their own Claude subscription». Prodotti con
  l'Agent SDK «should use API key authentication». Limiti pensati per «ordinary, individual usage»; applicabili
  «without prior notice».
- https://support.claude.com/articles/15036540 (15/06 e 07/10/2026): «Claude Agent SDK, `claude -p`, and
  third-party app usage still draw from your subscription limits».
- Conseguenze per SearchJob: si lancia il binario ufficiale non modificato; il login lo fa l'utente nel flusso di
  Anthropic (`claude` nel terminale); l'app non legge, non salva e non inoltra token; uso personale di un solo
  utente (l'amministratore che ha fatto il login), mai per conto di altri utenti dell'istanza.

## Codex CLI (ChatGPT) — INCERTO
- https://learn.chatgpt.com/docs/auth: «API keys are still the recommended default for automation»; access token
  «intended for trusted scripts, schedulers, and private CI runners». Le app di terzi usano «Sign in with ChatGPT»
  con client ID richiesto (https://developers.openai.com/siwc/token-sharing-open-source/codex-app-server).
  Terms of Use completi non letti (403). Non implementato.

## Gemini CLI / Antigravity CLI — INCERTO, rischio alto
- https://geminicli.com/docs/resources/tos-privacy (10/04/2026): «Directly accessing the services powering Gemini
  CLI… using third-party software, tools, or services (for example, using OpenClaw with Gemini CLI OAuth) is a
  violation… may be grounds for suspension or termination of your account». Gemini CLI sostituito da Antigravity
  CLI il 18/06/2026 per gli utenti gratuiti e Google One; segnalazioni di sospensioni. Non implementato.
