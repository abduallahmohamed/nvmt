# How we wrote it

Two people and a team of AI agents wrote this book. The authors chose the subject, set the direction, gave feedback on each
version and made the decisions. The agents drafted text, wrote and ran code, drew figures, checked claims and citations, and
reviewed each other's work. Chapters 14 and 15 discuss this way of working, including where it failed.

## The team

One **orchestrator**, called Maestro, reads the authors' instructions, plans the work and hands it out. It does not write chapters.
Fourteen **specialists** do the work, each with its own file in [`.claude/agents/`](.claude/agents):

| Group | Agents |
|---|---|
| Subject experts | inertial sensors, navigation and GPS, sensor fusion, motion tracking, machine learning, simulation |
| Makers | editor, coder, figure artist, LaTeX builder |
| Checkers | citation verifier, style guardian, figure reviewer, chapter assessor |

## The rules

- [`agent-system/AGENTS.md`](agent-system/AGENTS.md): how the team fits together
- [`agent-system/RULES.md`](agent-system/RULES.md): what every agent must and must not do
- [`agent-system/CHAPTER-PLAYBOOK.md`](agent-system/CHAPTER-PLAYBOOK.md): the recipe for a chapter
- [`agent-system/RUBRIC.md`](agent-system/RUBRIC.md): how a chapter is scored before the authors read it
- [`.claude/skills/maestro/SKILL.md`](.claude/skills/maestro/SKILL.md): the orchestrator

## Lessons we would pass on

1. **A model should not be the only judge of its own work.** We had different models score passages without knowing which version
   was which.
2. **Check the text against the data, not against memory.** Late in the project we compared every chapter with its stored results
   and found statements that had drifted from them. Reading alone had not caught these.
3. **Make a check for every kind of mistake, not a fix for one case.** Most of our rules started as an error that got through.
4. **Keep the source of every number next to the number.** Each stored result names the script and data that made it.

## What is not here

The authors' voice notes, private messages, the agents' working memory and the book's LaTeX source are not published. Some files
above mention them, or scripts that are not included. These files show how we worked; they will not rebuild the book on their own.
