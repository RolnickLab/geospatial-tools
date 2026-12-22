# Agents

This folder holds agent-related project files (Claude Code, Codex, Gemini, etc.).

- [KNOWLEDGE.md](KNOWLEDGE.md): project-specific tribal knowledge (library quirks, architectural decisions). Agents consult and extend it.
- [planning](planning/): plans, specs and task documents produced by agents. Create one sub folder per PR and/or task.

## Agent instructions and skills

The recommended setup for this template is [lab-starter-skills](https://github.com/RolnickLab/lab-starter-skills), the lab's shared agent instructions and skills. It has two parts, installed at different levels:

| Part                | Content                                                                                                                                           | Installed in                                                                    |
| :------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------ | :------------------------------------------------------------------------------ |
| Skills              | `planning`, `software-dev`, `strict-review`, `root-cause-analysis`, `project-overview`, `teach-me`, `appropriate-terminology`, `ml`, `geospatial` | this project, `.claude/skills/`, [prefixed](#prefix-the-skill-names) by default |
| `example_CLAUDE.md` | Personal preferences: communication style, workflow and approval gates, Python conventions                                                        | your user, `~/.claude/CLAUDE.md`                                                |

Skills load automatically when a task matches their description. They can also be invoked explicitly, e.g. `/planning`, or `/my-project-planning` with the prefix `my-project`.

The instructions are personal, so they belong at the user level: Claude Code loads every `CLAUDE.md` it finds (user, parent directories and project) and none overrides another, so a copy in each project would duplicate them and drift. Keep the project `CLAUDE.md` for project facts (stack, commands, paths); `/init` in Claude Code drafts one.

### Install the user-level instructions (once per machine)

Do this on each machine you work on (laptop, Mila, DRAC):

```bash
mkdir -p ~/.claude
curl -fsSL https://raw.githubusercontent.com/RolnickLab/lab-starter-skills/main/example_CLAUDE.md -o /tmp/example_CLAUDE.md
cp -n /tmp/example_CLAUDE.md ~/.claude/CLAUDE.md  # -n: never overwrites an existing file
```

If `~/.claude/CLAUDE.md` already exists, the copy is skipped: merge `/tmp/example_CLAUDE.md` into it by hand, following [Merging With an Existing Setup](https://github.com/RolnickLab/lab-starter-skills#merging-with-an-existing-setup).

### Check whether the skills are installed

If `.claude/skills/` exists at the root of the repository, the skills were imported when the project was initialized, and you can skip to the [workflow example](#workflow-example). If not, import them as described below.

### Import the skills later

From the root of the repository, run:

```bash
make import-skills-dry  # preview
make import-skills
```

The script imports the skills of the latest lab-starter-skills release, named `<package-name>-<skill>` (see [Prefix the skill names](#prefix-the-skill-names)), and prints its version. It never overwrites: a skill directory that already exists is skipped with a warning. Review and commit the result like any other change.

### Prefix the skill names

Skills in your user-level `~/.claude/skills/` take precedence over project skills with the same name: a user-level `planning` silently hides the project's `planning`. A prefix keeps the project skills reachable, so they can diverge from your user-level ones to fit the project.

The prefix is `SKILLS_PREFIX` in `Makefile.variables`. Its default is the package name (`APPLICATION_NAME`) with hyphens: `my_project` gives `my-project`. The init script asks for it and saves the answer there; `none` keeps the upstream names. To override it for one import:

```bash
make import-skills SKILLS_PREFIX=other-prefix
make import-skills SKILLS_PREFIX=none
```

Each skill is installed as `<prefix>-<name>`: its directory, its `name:` in `SKILL.md`, and explicit references between skills (`` `ml` ``, `/planning`, `ml/references/...`) are renamed. Plain-text mentions such as "the ml skill" are not: check `git diff` after the import.

If the same skills are also installed at user level, both copies load and the agent may pick either: invoke the project one explicitly.

### Update the skills

Delete the skill directories to update, then run `make import-skills` again. Use `git diff` to review what changed.

Prefixed skills are meant to diverge from upstream, and a re-import discards local edits. To keep them, ask an agent to merge the upstream changes you want into your project skills instead.

### Notes

- Imported files belong to this project: edit them to fit it. `.claude/skills/` is excluded from pre-commit so the skills stay identical to upstream until you change them.
- Skills with the same name in your user-level `~/.claude/skills/` take precedence over the project ones; see [Prefix the skill names](#prefix-the-skill-names).
- Codex and Antigravity read skills from `.agents/skills/` instead. To share the same files, run `mkdir -p .agents && ln -s ../.claude/skills .agents/skills`.

## Workflow example

First, define **what** you want to do, **how** and **why**, in as much detail as you can. Let's call this your *preliminary design document*. A chat interface with an LLM is useful here to brainstorm, investigate starting points and compare libraries or tools.

Then:

- Use the `planning` skill
    - **Create PLAN** from your *preliminary design document*, then revise it manually
    - **Create SPEC** from the plan, then revise it manually
    - **Create TASKS** from the plan and specification, then revise them manually
    - **_CLEAR CONTEXT_**
- Use the `strict-review` skill
    - Ask the agent to review your planning documents
    - **_CLEAR CONTEXT_**
- Use the `software-dev` skill
    - Ask the agent to implement the first task of the plan
    - Review manually
    - Commit work to git
    - **_COMPRESS CONTEXT_**
    - Repeat for subsequent tasks

With a prefix, use the prefixed names, e.g. `my-project-planning`. Without lab-starter-skills, the same workflow applies with your own instructions in place of the skills.
