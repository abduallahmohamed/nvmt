# Superseded transcripts

`dataset-licence` **v1**, 20 transcripts, kept and excluded from scoring.

WHY THEY ARE HERE RATHER THAN DELETED. The v1 prompt used RoNIN as the
non-licence discriminator, on the belief that RoNIN is disqualified only for
carrying no GNSS. That was false against this project's own canon and against
RoNIN's own terms ("can be used only for research purposes"), so a generic-arm
answer that disqualified RoNIN on licence grounds was **correct and was scored
zero**. The prompt therefore changed, and a changed prompt is a changed task, so
the task was re-run rather than re-scored (MAESTRO RULING CH12-R3, M2).

They stay on disk because they are the evidence for a claim the chapter makes
about its own method: that a gold answer can be wrong in the direction that
flatters the result, and that the way you find out is by having someone outside
the experiment read the transcripts. `dataset-licence__generic__claude__r1.json`
is the specific one worth reading.

`ab_core.load_records()` globs `runs/*.json` and does not recurse, so nothing in
this directory reaches the scorer, the statistics or the cache.
