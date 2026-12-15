This directory is the GENERIC arm of the Ch12 A/B and is INTENTIONALLY EMPTY of
project context.

It exists so both arms have a directory to be described by, not so either has a
file to read. No context file is injected for this arm and the harness never
executes inside this directory: every call runs in a fresh temporary directory
outside the repository, because Claude Code walks UP the directory tree looking
for CLAUDE.md and from anywhere inside this book it finds the book's own project
instructions. That would put the manuscript's rules into the arm that is expected
to lose, which is the arm nobody audits.

The generic arm receives: the identical task text, the identical model, the
identical flags, the identical turn and time budget. It receives no
specialization artifact. That single difference is the experiment.
