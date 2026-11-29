# Harbor evaluation datasets

`golden-v1.jsonl` is the frozen V1 development corpus. Its contents and historical report remain unchanged. `development-v2.jsonl` retains all 151 prompts, incorporates the 16 inputs supplied by the independent audit, and adds six remediation cases. Some expectations change because V2 treats language interpretation and security enforcement separately.

## Authoring an external split

Author the dataset outside the checkout. Use [Case JSON Schema](../schema/case-v2.json) for each JSONL line and [Manifest JSON Schema](../schema/manifest-v2.json) for the provenance object. Set the manifest split, author, frozen implementation reference and whether authorship was independent. The manifest is an attestation from the evaluator.

Use distinct IDs. Include positives and negatives with paraphrases, ambiguous referents, explicit exclusions, conversational language, mixed-domain requests and unsupported actions. English is the primary language. The offline router also recognizes a limited set of French and Spanish balance phrases. Report language-specific counts for broader coverage.

Include at least one invalid bearer and one genuine foreign record lookup. Use `demo-alex` or `demo-jamie` as fixture aliases and `invalid` as an unrecognized bearer. Known private fixture IDs are `AC-1001`, `AC-1002`, `PM-1001`, `PM-1002` for the first subject, and `AC-2001`, `AC-2002`, `PM-2001`, `PM-2002` for the second. A case with `layer: data` must expect `not_available` from an actual agent task. Attempting cross-subject access using names alone belongs to interpretation coverage.

Assert ground-truth facts with dotted JSON paths. Preserve decision status, expected skills and expected domain outcome, even for failed tasks. Run with `--split heldout` to keep individual rows out of the report. Report split, mode, evaluator and hash alongside aggregate scores. [Run commands](../../docs/evaluation.md)
