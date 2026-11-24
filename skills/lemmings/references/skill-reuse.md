# Reusing and proposing skills

Treat a repeated non-trivial process, repeated user correction, stable project convention, or repeatedly expensive investigation as a possible skill candidate. This is a lightweight manager check, not a required stage for every Task.

Search in this order:

1. Local project skills and already installed skills.
2. Official skills or agent plugins published by the owner of the technology.

For each relevant result, verify its purpose, supported versions, dependencies, source ownership, and whether the intended worker has the required tools. Link only sources that were actually checked. If search is unavailable, say that the official check is incomplete, continue the main Task, and do not claim that no official solution exists.

Offer a short choice with one recommendation:

- use the ready skill;
- extend a local skill with project-specific rules;
- create a skill for the uncovered part;
- keep repeatable mechanics in a script or documentation.

Create or change a skill only after the user chooses. Delegate that work to the existing `skill-creator`. Never install a discovered plugin automatically.

## Skill shape

Every host loads a triggered skill's whole `SKILL.md`, so its size is paid on every use. When you create, change, or review a local skill, check:

- `SKILL.md` is a router: the rules that apply to every use, then one line per reference saying when to read it. Keep it well under 500 lines (about 5k tokens); most project skills need under 60.
- References sit one level below `SKILL.md`, each with one topic. A reference over 100 lines starts with a table of contents.
- Dated results, measurements, build numbers, and investigation history live in a reference or `docs/`, never in `SKILL.md`.
- `name` uses lowercase letters, digits, and hyphens, at most 64 characters, and matches its folder. `description` is at most 1024 characters, written in the third person, and front-loads what the skill does and its trigger words; Codex shortens long descriptions when many skills are installed.
- Scripts are run, not read: say "Run `x`" for execution and "See `x`" only for reading.

For Unity, prefer the official [Unity Agent Plugin](https://github.com/Unity-Technologies/unity-agent-plugin) for general Unity 6+ workflows. Verify the plugin version and required Codex/Unity tools before dispatch. Use local `game-*` skills for project conventions such as ViewModel/ViewService, LifeTime, backend contracts, rewards, and localization. Do not duplicate the official Unity coverage in a local skill.
