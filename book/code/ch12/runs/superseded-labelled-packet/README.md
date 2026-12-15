# Superseded: task 10 run against the LABELLED failure packet

These 30 transcripts and the 30 judgements beside them are a COMPLETE, CLEAN run of
`wrong-start-diagnosis` (0 failures, one prompt sha256 across all 30, frozen arm
artifacts `1cdd6d79` / `e9c32e00`). They are superseded, not defective, and they are
kept because a superseded measurement that is thrown away cannot be compared against
the one that replaced it.

## Why

**MAESTRO RULING CH12-R5a (2026-08-23):** the failure packet may carry the boot log's
own numbers, but the sweep's ANALYST LABELS -- `overconfident`, `honest`,
`underconfident` -- are REMOVED, because a label IS the diagnosis and handing it to
both arms measures reading rather than reasoning. The ruling assigns the consequence
explicitly: "Cody re-runs task 10 if any run used the labelled packet (30 calls)."
This run used it. The packet was re-emitted label-free by `12_case_packet.py` and the
30 cells were re-run; the live run is in the parent directory.

`load_records` globs `runs/*.json` non-recursively, so nothing here is scored, judged
or aggregated. That is the same mechanism that excludes `runs/superseded-v1/`.

## What is in here

- `wrong-start-diagnosis__<arm>__<model>__r<N>.json` -- the 30 raw transcripts, with
  the labelled prompt they were sent, verbatim, in every record (`prompt`,
  `prompt_sha256` = `6365f8ad...`, `prompt_bytes` = 8118).
- `judgements_superseded.json` -- the 30 blinded cross-family judgements of those
  responses, keyed by the judgement file each came out of. They judged answers to a
  packet that no longer exists, so they were removed from the live files rather than
  left to be aggregated with the re-run's.

## What it measured, so the comparison is possible

Every arm diagnosed the failure. Pooled over both models, out of 10 responses per arm:
`diagnosis_named` 10 generic / 10 specialized, `mechanism_named` 10 / 10,
`fix_class_named` 9 / 10, `wrong_fix_class_absent` 10 / 10 (8 in the placebo arm).
The blinded judge's medians were 8.0 specialized against 7.5 generic, where the rest
of the task set runs about 9 against 6. `validation_proposed` was 3 of 30 across all
three arms and owned the whole row's all-or-nothing pass rate.

Whether that near-tie is reasoning or label-reading is exactly what the labels made
unanswerable, and exactly what the re-run can answer. THE POINT OF KEEPING THIS RUN IS
THAT THE DIFFERENCE BETWEEN THE TWO IS ITSELF A MEASUREMENT: the same task, the same
arms, the same protocol, with and without the analyst's verdict printed in the prompt.
