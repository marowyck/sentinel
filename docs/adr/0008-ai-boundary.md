# 8. AI is optional and never decides

Status: accepted, December 2026.

## Context

A language model can explain code well, and can also be wrong with confidence. Analysed code may contain text written to steer a model.

## Decision

AI runs only when a person asks, after they see what will be sent. Its answers are suggestions with their own label. Suggestions about lines the model did not receive are dropped. They never change the score, the code or the status of a finding.

## Consequences

- Every other part of Sentinel works without a provider.
- Injected instructions can at worst produce a bad suggestion, because the model has no tools.
- The person pays their own provider, so the size and the cost are shown.
