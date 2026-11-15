---
name: code-project-audit
description: Audits a software project's source (zip, folder, or repo) — architecture, packaging/installer readiness (desktop shortcuts, code signing, version-number consistency), CI/CD maturity, real test coverage, error handling, and security/reversibility of what the app changes on a machine. Produces a pros/cons report plus "what's solid" vs "what needs polish". Trigger for "analiza este proyecto", "analyze my codebase", "is this ready to ship", "can I build an installer for this", "revisa mi proyecto", "pros y contras de lo que llevo", or strengths/weaknesses of something built — even without the word "audit". Also trigger for narrower packaging questions ("can this make a desktop shortcut", "does this need code signing") when source is available. Point-in-time whole-project snapshot, not a diff/PR review — use a code-review skill for that.
---

# Code Project Audit

Produce an honest, specific, evidence-based health check of a software project — the kind of read a sharp senior engineer would give a friend's side project: not a linter report, not a generic checklist, but "here's what's actually solid, here's what will bite you, here's what's just cosmetic."

## Why this exists

People share projects and ask "how's this doing?" far more often than they ask for a formal code review. They want to know if it's in good shape, what's genuinely well-built, what's fragile, and — very often — whether it's ready to package and hand to someone else. The value of this skill is in being **concrete**: every claim should point at a real file, a real inconsistency, a real gap — not "consider adding more tests" in the abstract.

## Step 1 — Get the source in front of you

If it's a zip, extract it into your workspace. If it's a folder path or repo, read it in place. Either way, get an actual directory listing before doing anything else — don't guess at structure from a README.

```bash
mkdir -p /tmp/audit/<project-name> && cd /tmp/audit/<project-name> && unzip -o -q <zip> -d .
find . -maxdepth 3 | head -100
```

Identify the stack (language, framework, build system) from the file extensions and project files present (`.csproj`/`.sln`, `package.json`, `pyproject.toml`, `Cargo.toml`, `pom.xml`, etc.) before reading further — it tells you which conventions and red flags are relevant.

## Step 2 — Read the story the project tells about itself

Read (don't skip) the README, CHANGELOG, and any docs folder. These aren't just context — they're a claim you're about to verify. Note anything that sounds like a stated goal, a stated guarantee ("this never touches X without confirmation", "fully reversible", "no admin required"), or a stated version number. You'll check these claims against the actual code in Step 3.

## Step 3 — Work through these dimensions systematically

Not every dimension applies to every project (a CLI tool has no "desktop shortcut" concern; a library has no "installer" concern) — use judgment on what's relevant, but don't skip a dimension just because checking it takes an extra grep.

**Architecture & separation of concerns.** Is there a legible layering (data models / business logic / services / UI, or whatever the stack's idiom is), or is everything tangled into a few huge files? Get actual line counts (`wc -l`) for the largest files — a genuinely large "god file" is worth naming specifically, not vaguely gesturing at "some files are big."

**Versioning consistency.** This is one of the highest-signal, most commonly-missed checks. Grep for every place a version number lives: the manifest/project file, an AssemblyInfo-style file, the README title, the CHANGELOG, any installer script, any CI/release workflow, any git tag defaults. It's extremely common for these to drift out of sync (a build system field says one thing while the value actually baked into the binary — e.g. because of a `GenerateAssemblyInfo=false`-style override — says another). Report every version number you find and where, so the user can see the drift at a glance.

**Packaging & distribution readiness.** Is there an installer script (Inno Setup, NSIS, a Makefile `install` target, a `Dockerfile`, a packaging config)? Does it do what the user would assume — e.g. if they ask specifically about a desktop shortcut, check literally whether that icon/shortcut block exists, don't assume. Is the packaging step wired into CI, or does it depend on a human running a manual command first? Is code signing / notarization addressed, and if the project touches sensitive OS surfaces (networking stack, drivers, power settings, the registry, elevated privileges), flag that shipping unsigned will likely trigger SmartScreen/Gatekeeper/AV friction — this matters a lot more for that category of app than for, say, a static site generator.

**CI/CD maturity.** Distinguish real validation from cosmetic validation. A workflow that only builds is weaker than one that builds, tests, and validates the actual output artifact. Check for **redundant or conflicting workflows** — two release pipelines that do almost the same thing with different flags is a real maintenance risk (which one is canonical?), not a nitpick.

**Test coverage, weighed against risk, not just count.** Don't just report "N test files exist." Identify what the project's core, riskiest logic is (the rules engine, the payment calculation, the thing that mutates system/user state) and check whether *that* is actually covered, versus only the easy/peripheral stuff being tested.

**Error handling, logging, and reversibility.** If the app changes state on the user's machine (settings, files, config, system state), does it save/back up prior state before changing it, and is there a documented undo path? Sample a handful of `catch`/`except` blocks — are failures logged, or silently swallowed? A high raw count of catch blocks isn't inherently bad (some domains need to tolerate partial failures gracefully) — what matters is whether important failures still surface somewhere.

**Security posture proportional to what the app touches.** An app that reads data behaves differently than one that writes to the registry, installs drivers, or requests elevated privileges. Check whether the privilege level requested matches the actual need (e.g. does it force admin at launch when only one feature needs it?), and whether anything resembling "download and run from the internet" is present without user confirmation.

**Documentation accuracy.** Cross-check specific README/doc claims against what the code actually does. A README that's aspirational or stale is itself a finding.

## Step 4 — Write the report

Structure findings into these buckets — this mirrors how people actually want to hear it, and forces you to be concrete rather than just listing observations:

- **Pros** — genuine strengths, each tied to something specific you found (a file, a pattern, a design decision), not generic praise.
- **Contras / riesgos** — concrete problems, each with the specific evidence (file path, the actual inconsistent values, the actual redundant workflow names) so the user can go verify it themselves in ten seconds.
- **Qué está bien resuelto** — a short, direct callout of the things that don't need touching.
- **Qué falta pulir** — a short, prioritized list of what to fix next, ordered roughly by leverage (a versioning fix that takes 10 minutes and prevents real confusion outranks a nice-to-have refactor).

If the user asked a specific feasibility question alongside the audit (e.g. "can you make this generate a desktop shortcut", "can this be code-signed"), answer that question directly and concretely — say what file/config would need to change and roughly how — but treat this as *reporting feasibility*, not as permission to make the change. Unless the user has clearly authorized you to act, end by asking whether they want you to go ahead, exactly as you would for any other unauthorized-until-confirmed change. Many people who ask for this kind of audit want the read before they commit to any action.

Match the user's language (if they wrote in Spanish, report in Spanish, etc.) and skip formatting a heavy document with headers/bullets if the conversation is casual — prose works fine for a short audit; use structure mainly when the project is large enough that a reader benefits from being able to scan it.

## Step 5 — Save it if the project has a home

If you're working inside a Cowork session with a Projects tool and an attached project relevant to this codebase, offer to save the audit there (`project_write`) so it persists as a reference the user's future sessions can build on — especially useful if they'll want to re-run this audit after the next version and compare. Don't do this automatically for throwaway one-off checks with no ongoing project attached.
