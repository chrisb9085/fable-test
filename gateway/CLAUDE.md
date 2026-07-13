# Gateway — scope

**Status: scoping only. No code exists here yet.** This document defines what the
gateway is for before anything gets built, so implementation stays inside these
lines rather than growing into something bigger.

## Why this exists

The desktop app's AI features normally require the user to bring their own
Anthropic or OpenAI API key. We want a free, zero-setup tier backed by a
self-hosted open-source model instead. That model runs on a GPU inference
endpoint we control — but the desktop app is a distributed binary, and anything
shipped inside it (a secret key, an unauthenticated endpoint URL) can be
extracted and abused by non-users, running up our cloud bill. The gateway is
the thin layer that sits between the app and the real inference endpoint so
that never happens.

See `/root/.claude/plans/help-me-come-up-abstract-fiddle.md` for the full
design this fits into (model choice, serving stack, hosting, fine-tuning plan).
This doc only scopes the gateway piece.

## Responsibilities (and only these)

1. **Issue short-lived tokens per install.** On first run, the desktop app
   generates a random install ID locally (no login, no email — the "zero
   setup" pitch depends on this). The gateway exchanges that ID for a
   short-lived signed token (e.g. a 1-hour token) the app then uses to call
   the model.
2. **Enforce rate limits and quota.** Per-install-ID limits (so revoking one
   abusive install doesn't affect anyone else) and per-IP limits (so a single
   IP can't mint unlimited install IDs to route around the first limit).
   Quota shape (hard daily cap? soft cap with a "bring your own key" upsell
   prompt?) is an open question — see below, not decided here.
3. **Forward authorized requests to the real inference endpoint,** injecting
   the actual inference credential server-side. The credential is never
   returned to the client, logged in a client-visible way, or embedded in any
   response the app can inspect.

Nothing else. If a proposed feature doesn't fit one of these three bullets,
it doesn't belong in the gateway.

## Non-goals

- **Not a user account system.** No login, no email collection, no persistent
  user identity beyond the ephemeral install ID.
- **Not where model-serving or fine-tuning logic lives.** The gateway doesn't
  know what model it's forwarding to beyond an endpoint URL — vLLM, RunPod,
  and everything model-specific live entirely on the inference side.
- **Not a place for app business logic.** Categories, transaction parsing,
  spreadsheet-column mapping, financial calculations — none of that touches
  the gateway. It only ever sees opaque chat/tool-call request and response
  bodies passing through.
- **Not a data store for user financial data.** The gateway should be
  stateless with respect to request *content* — it can log metadata for rate
  limiting (install ID, timestamp, request count) but should not persist
  transaction contents, chat history, or anything else from inside the
  forwarded payloads.

## Client-side contract (what the desktop app expects)

- The app calls the gateway, not the inference endpoint directly.
- The gateway's response shape matches what `OpenAIProvider` in
  `src/ai/provider.py` already expects (OpenAI-compatible chat completions
  with tool calling), since the plan is to point the existing provider
  abstraction at the gateway's `base_url` rather than write a new client.
- On any gateway failure (unreachable, rate-limited, token rejected), the
  app must be able to fail closed gracefully — falling back to "AI features
  disabled," exactly like the existing behavior when no API key is set. The
  gateway doesn't need to soften this; the client already handles a `None`
  provider today.

## Consent

Using the free tier means transaction data leaves the user's device and goes
to a hosted service (via this gateway to the inference endpoint), which is
different from local-only use with no AI features at all, and different from
bringing your own Anthropic/OpenAI key (where data goes directly to that
provider under their own terms). The app needs a one-time, clear disclosure
of this before first use. This doc doesn't specify the disclosure UI/copy —
that's an app-side (`src/ui/`) concern — but the gateway's existence is the
reason the disclosure is needed, so it's noted here as a dependency.

## Open questions to resolve before implementation begins

These are intentionally unresolved — implementation shouldn't start until
they have answers:

- **Quota shape.** Hard daily/monthly cap per install, with no exceptions? Or
  a soft cap that prompts the user to add their own API key once exceeded?
  This is a product decision, not a technical one.
- **Tech stack.** Likely a small stateless service (e.g. a Cloudflare Worker
  + KV for rate-limit counters, or a minimal FastAPI service backed by
  Redis) — not decided here. Whatever it is, it should stay small enough
  that "stateless auth + rate limit + forward" remains true.
- **Where this lives long-term.** This directory sits inside the `fable-test`
  repo for now. That's fine while it's scoping-only and, later, a small
  single-service implementation. If it grows its own deploy pipeline,
  environment-specific secrets, or a separate release cadence from the
  desktop app, it should be extracted into its own repository at that point
  — nothing about keeping it here now prevents that split later.
