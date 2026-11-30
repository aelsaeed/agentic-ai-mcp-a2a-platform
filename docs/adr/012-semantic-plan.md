# 012 Closed semantic plan with trusted enforcement

Status accepted for Harbor V2.1. Date 30 November 2026.

## Context

The independent review of V2 found two problems:
- A five-keyword regex decided when the Accounts comparison workflow ran. Natural phrasings fell back to a single balance answered as `ok`.
- Requests about another person's records could return the caller's own records.

Both problems sat at the interpretation layer, not at the security boundary.

## Decision

In model mode, planning has two closed structured calls:
1. The unchanged V2 router returns disposition, intents and declined intents.
2. For private reads only, a narrow call returns `reference` (self, other_person, explicit_record, general) and `comparison` (none, highest_balance, lowest_balance).

Trusted code decides what each field may cause:
- `other_person` on a private read without an explicit ID stops the request with clarification.
- A comparison refines a router-selected balance read into the bounded workflow, and must finish with that operation and cited evidence.
- An explicit record ID always overrides the model's reference label.

Offline mode keeps documented deterministic rules and declines comparisons.

## Alternatives

- One combined router schema made a 3B model over-predict comparisons and lose clarification on vague requests, scoring 39/51 against V2's 42/51 on validation.
- A longer keyword list would keep the R1 defect.
- Free-form model plans would widen the executable surface.

## Consequences

Model-mode private reads make one more inference call, about 0.8 s median on local CPU. Comparison and third-party handling no longer depend on vocabulary, but they depend on model judgement. Identity, tool permissions, ownership and budgets remain outside model control.

## Amendment (30 November 2026)

The V2.1 verification found that an explicit ID anywhere in the prompt overrode the `reference` judgement and turned planned comparisons into plain reads.
- Trusted code now applies the third-party rule per read after binding, so only a read bound to its own explicit ID proceeds.
- A planned comparison stays a comparison alongside other reads.
- The generic A2A text path uses the same per-read rule with one narrow facets call.
- Offline comparison detection became structural (an account selection plus an amount superlative) instead of a word list.
