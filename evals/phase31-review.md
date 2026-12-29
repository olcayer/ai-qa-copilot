# Phase 3.1 grounding evaluation

## What changed

Phase 3 checked the response schema and whether cited IDs came from retrieval. It offered all nine generated drafts for human approval. None was actually saved. Phase 3.1 separately checks the content and blocks every classification except evidence-supported. The original nine are development examples, not a held-out test.

## Offline replay

The reference judgments come from [the original review](phase3-live-review.md). Replaying [the unchanged messages](phase3-live.jsonl) produced the following decisions.

| Requirement | Proposal | Decision | Evidence or issue |
| --- | --- | --- | --- |
| Lockout | Login after timeout | Potential duplicate | TC-005 and the other timeout draft |
| Lockout | Invalid credentials during lockout | Requires clarification | TC-003 uses valid credentials. No counter or extension policy |
| Lockout | Exact expiry | Potential duplicate | TC-005. Exact transition semantics still need confirmation |
| Roles | Assign several roles | Requires clarification | TC-017 demonstrates a single change |
| Roles | Invalid role | Requires clarification | No supported input path or error contract |
| Roles | Downgrade without refresh | Unsupported or contradictory | Continued access conflicts with immediate enforcement |
| Password | 64-character maximum | Requires clarification | TC-028 establishes an eight-character example only |
| Password | Reject special characters | Requires clarification | No character policy |
| Password | Seven characters | Potential duplicate | TC-027 has the same boundary |

All nine retained valid citation IDs. Three overlaps, five questions and one contradiction were blocked. This measures regression behavior on known failures. It does not measure general detection accuracy.

## Live evaluation

Three authorized EURI gpt-4.1-mini calls used cached requirement vectors. Each allowed at most 1,800 output tokens. No retries, new embeddings or saves. The [unaltered responses and contexts](phase31-live.jsonl) contain seven drafts. Account lockout was repeated. Team invitations and email validation were held out from the original generation review, although their cases were already in the catalog. Each expected outcome below was manually compared with the cited test, including actions and preconditions.

| Topic | Cited cases | Gate | Human assessment |
| --- | --- | --- | --- |
| Lockout | TC-001 + TC-003 | Supported | Useful threshold and denial checks. Reset state between them. |
| Lockout | TC-002 + TC-004 | Supported | Useful success and counter-reset pairing. |
| Lockout | TC-001 + TC-005 | Supported | Existing lock and recovery checks. Overlaps the earlier timeout idea. |
| Invitations | TC-014 + TC-015 | Potential duplicate | Reuses the send steps and compresses the retry. The stored procedure should be reviewed. |
| Invitations | TC-014 + TC-016 | Requires clarification | Both procedures and outcomes match. The extra explanation in the recommendation caused a conservative false rejection. |
| Email | TC-024 + TC-026 | Supported | Malformed and alias examples together. The model labeled this mixed pair positive. |
| Email | TC-026 + TC-025 | Supported | Aliases and trimming are independent. This does not test an alias with whitespace. |

## Comparison and limitations

| Measure | Phase 3 original | Phase 3.1 replay | Phase 3.1 new live run |
| --- | ---: | ---: | ---: |
| Drafts | 9 | 9 | 7 |
| In-scope citations | 11/11 | 11/11 | 14/14 |
| Topically relevant (manual) | 9/9 | 9/9 | 7/7 |
| Approval eligible | 9 | 0 | 5 |
| Duplicate warnings | 0 | 3 | 1 |
| Contradiction warnings | 0 | 1 | 0 |
| Requires clarification | 0 | 5 | 1 |
| Approved or saved | 0 | 0 | 0 |

**Grounding and factual correctness.** Six original drafts had unresolved extensions or conflicts beyond the three overlaps. The new seven all copied their 14 expected results accurately. Six also preserved the exact combined steps. No new numerical rule was asserted. This establishes fidelity to synthetic evidence only. No application behavior was executed or independently verified.

**Duplication and usefulness.** All seven live drafts reuse existing coverage. The five eligible pairs are useful as grouped regression checks only. None demonstrates a novel gap. All seven were labeled positive and medium risk by the model. Those labels are advisory and do not capture mixed or negative cases reliably. The stricter prompt trades novelty for traceability. A duplicate warning counts overlap detected by the rules, not every reused component.

**Scope.** The samples differ, so compare validation on the unchanged replay and treat generation quality as descriptive. The offline semantic matcher uses a small QA concept vocabulary, not embeddings for generated text. It can miss paraphrases and overflag neighboring cases. Contradiction checks cover common action polarity and timing conflicts only. Exact evidence matching can reject valid paraphrases. A human should decide whether a pair is worth saving.
