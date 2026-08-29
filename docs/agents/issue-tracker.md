# Issue tracker

This repo has **two** surfaces, and they must not be conflated:

- **Agent work** — Gitea, `minder/novitus-noviapi`, via `tea`. Everything the skills
  *create* lands here: specs, tickets, wayfinder maps.
- **Intake** — GitHub, `dekoza/novitus-noviapi`, via `gh`. Where humans and community
  file issues against the public package. Read and triaged; **never** written to by a
  skill creating new work.

The standing rule: **agents never open work tickets on the intake tracker.** A
user-reported GitHub issue stays on GitHub; the work it spawns goes to Gitea, with a
link back to the GitHub issue in the body.

## Agent work — Gitea

Issues, specs, and wayfinder maps for this repo live as Gitea issues. Use the `tea`
CLI for all operations.

### Conventions

`tea` infers the repo and login from the git remote when run inside a clone. **This
repo has two remotes**, and `origin` points at GitHub — so pass
`--repo minder/novitus-noviapi` or `--remote gitea` explicitly on every `tea` call
rather than trusting inference.

- **Create an issue**: `tea issues create --repo minder/novitus-noviapi --title "..." --description "..."`.
  Note it is `--description` / `-d`, **not** `--body` — the `gh` habit fails here.
- **Read an issue**: `tea issues <index> --comments`
- **List issues**: `tea issues list --state open --labels "..." --fields index,title,state,labels,assignees`
- **Comment**: `tea comments add <index> "..."` (the shorthand `tea comment <index> "..."` also works)
- **Apply / remove labels**: `tea issues edit <index> --add-labels "..."` / `--remove-labels "..."`
- **Assign**: `tea issues edit <index> --add-assignees <user>`
- **Close**: `tea issues close <index>`
- **Anything without a CLI verb**: `tea api` makes an authenticated request, e.g.
  `tea api /repos/minder/novitus-noviapi/issues/<index>`

Labels must exist before they can be applied — `tea labels create --name "..." --color "..."`.
Manage them with `tea labels list`. This tracker currently has **no labels**; see
`docs/agents/triage-labels.md`.

Use the `tea` CLI for all Gitea work — never a Gitea MCP server.

### PRs as a request surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats incoming PRs as
feature requests; `/triage` reads this flag.)_

When set to `yes`, PRs run through the same roles and states as issues, via
`tea pulls`. Gitea shares one index space across issues and PRs, so a bare `#42` may
be either — resolve with `tea pulls <n>` and fall back to `tea issues <n>`.

## Intake — GitHub

Community-reported issues live as GitHub issues on the public repo. Use the `gh` CLI.
`gh` resolves `origin`, which is the GitHub remote, so no `--repo` flag is needed.

GitHub is the **intake** surface only: humans and community file here, and skills read
and triage these issues but never open new work tickets on them. New specs, tickets,
and maps go to the agent work tracker above.

### Conventions

- **Read an issue**: `gh issue view <number> --comments`
- **List issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'`
  with `--label` / `--state` filters as needed.
- **Comment**: `gh issue comment <number> --body "..."`
- **Apply / remove labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Close**: `gh issue close <number> --comment "..."`
- **Create an issue**: `gh issue create` — reserved for the human maintainer. A skill
  that wants to record work creates it on Gitea instead.

### PRs as a request surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as
feature requests; `/triage` reads this flag.)_

When set to `yes`, PRs run through the same labels and states as issues, using the
`gh pr` equivalents:

- **Read a PR**: `gh pr view <number> --comments`, plus `gh pr diff <number>`.
- **List external PRs for triage**: `gh pr list --state open --json number,title,body,labels,author,authorAssociation,comments`,
  then keep only `authorAssociation` of `CONTRIBUTOR`, `FIRST_TIME_CONTRIBUTOR`, or
  `NONE` (drop `OWNER` / `MEMBER` / `COLLABORATOR`). That filter is what "external"
  means for this repo.
- **Comment / label / close**: `gh pr comment`, `gh pr edit --add-label` / `--remove-label`, `gh pr close`.

GitHub shares one number space across issues and PRs, so a bare `#42` may be either —
resolve with `gh pr view 42` and fall back to `gh issue view 42`.

## Conventions

Both trackers are in play; which one you touch depends on whether you are *creating*
work or *reading* a report. See "Agent work — Gitea → Conventions" for the commands
that create and drive tickets, and "Intake — GitHub → Conventions" for reading and
triaging community reports.

Disambiguating a bare `#<n>`: it means a **Gitea** index unless the surrounding text
says GitHub. When referring to an intake issue from a Gitea ticket, write the full URL
(`https://github.com/dekoza/novitus-noviapi/issues/<n>`) so the two number spaces
never collide.

## When a skill says "publish to the issue tracker"

Create a **Gitea** issue: `tea issues create --repo minder/novitus-noviapi --title "..." --description "..."`.
Never create the issue on GitHub. If the work originated from an intake report,
include the GitHub issue URL in the body.

## When a skill says "fetch the relevant ticket"

Run `tea issues <index> --comments`. If the ticket in question is an intake report —
the skill is triaging community input, or the reference is an explicit GitHub URL —
run `gh issue view <number> --comments` instead.

## Wayfinding operations

Used by `/wayfinder`. Wayfinder runs entirely on the **agent work tracker (Gitea)**;
never create a map or a decision ticket on GitHub. The **map** is one issue;
**tickets** are issues linked to it.

- **Map**: an issue labelled `wayfinder:map`, holding the Destination / Notes /
  Decisions-so-far / Fog body.
  `tea issues create --repo minder/novitus-noviapi --labels wayfinder:map --title "..." --description "..."`
- **Child ticket**: Gitea has **no sub-issue API**, so parentage is expressed in the
  body — put `Part of #<map>` at the top of each ticket, and keep a task list of
  children in the map body. Label each ticket `wayfinder:<type>`
  (`research` / `prototype` / `grilling` / `task`).
- **Blocking**: Gitea has **native issue dependencies**, which render the frontier in
  the web UI. Add an edge with:

  ```sh
  tea api --method POST /repos/minder/novitus-noviapi/issues/<blocked>/dependencies \
    --data '{"index": <blocker>}'
  ```

  The endpoint takes the plain issue **index** — no numeric database id, unlike
  GitHub. Semantics: the issue in the URL becomes blocked by the issue in the body.
  `GET` on the same path lists everything blocking an issue; `DELETE` removes an edge.
  A ticket is unblocked when every blocker is closed.
- **Frontier query**: list the map's open children, drop any that still have an open
  blocker (`GET .../dependencies`) or an assignee; first in map order wins.
- **Claim**: `tea issues edit <index> --add-assignees minder` — the session's first write.
- **Resolve**: `tea comments add <index> "<answer>"`, then `tea issues close <index>`,
  then append a one-line gist plus link to the map's Decisions-so-far.
