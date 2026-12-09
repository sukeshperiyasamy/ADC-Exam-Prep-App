# HANDOFF.md — START HERE for the next AI agent

**Read this file and [`AGENTS.md`](AGENTS.md) before making any changes.** Then skim [`FEATURE_STATUS.md`](FEATURE_STATUS.md) (what works, with evidence) and [`TESTING_AND_DEPLOYMENT.md`](TESTING_AND_DEPLOYMENT.md) (how to verify). Full detail lives in [`progress.md`](progress.md).

## 0. Non-negotiable constraints

1. **INR-only (₹), India-only product.** No new currencies, no SGD revival, no unlabeled `$`. `AGENTS.md` §1.1 + the `test:inr` source-scan guard enforce this.
2. **Never bypass** auth, entitlement checks (`decideAccess` / `hasBookletEntitlement`), licensing confirmation, or clinical-review gates — including for testing. Use `scripts/dev-booklet-fixture.ts` (local synthetic fixture) instead.
3. **No production data changes, no migrations, no deploys, no payment-provider changes** without explicit user approval.
4. One feature at a time; verify with real commands; update `features.json` + `progress.md` before handoff; never claim a test passed unless you ran it.
5. Secrets live in `.env` and the encrypted `Setting` table — never print, commit, or document their values.

## A. ADC mock sets — status and what is left (updated 2026-12-09, read this first)

**Goal:** the user's 17 Word question files (`questions/ADC_Style_Mock_Exam_Set_*.docx`, 960 single-best-answer MCQs) should appear on the site as 17 extra practice exams inside the ADC bundle (`adc-written-exam-prep-bundle`). **Done in code and in a test database. NOT yet on the live site.**

### How it works
1. `python -I scripts/parse_adc_mock_sets.py` reads `questions/*.docx` → writes `scripts/adc-mock-sets.json` (960 questions, 17 sets; handles the several layouts in the files). Re-run it after adding or fixing a docx.
2. `prisma/seeds/adc-mock-sets.ts` (`seedAdcMockSets`) upserts one exam per set (`adc-mock-exam-set-N`, label "Mock Set N", code `ADC-MOCK-N`), adds each to the bundle as a PRACTICE item, and loads questions tagged `generatedBy: 'manual:adc-mock-sets-seed'`. First 10 questions of each set are teasers. Questions are only rewritten when a set's count changes (or `--force`), so in-progress attempts keep valid question ids.
3. `prisma/seed.ts` calls it at the end. **Vercel does not run `prisma/seed.ts`** (only the legacy Docker/Coolify boot did), so nothing reaches production by pushing code.
4. `scripts/seed-adc-mock-sets.ts` is the safe way to load ONLY the sets into any database (dry run by default, `--yes` to write). It does not touch users, passwords or the original Part 1 exam. Prefer it to `prisma/seed.ts`, which also resets the admin password on every run.
5. `src/app/practice-exams/[vendor]/[slug]/bundle-as-exam-view.tsx` now lists each exam by its `label` ("Mock Set 3") and falls back to "Practice Exam N".

### Where the data is right now (three different databases — easy to confuse)
| Database | Has the sets? | Notes |
|---|---|---|
| **Live production**: Vercel + Neon `ep-raspy-cake-a1d2189f` (per `DEPLOYMENT_CHECKLIST.md`) | **No.** On 2026-11-05 and 2026-11-11 the live bundle page said "180+" and "1 full practice exam"; `/practice-exams/adc/adc-mock-exam-set-3` returned 404 | This is the one that matters. Confirm the host in Vercel → Settings → Environment Variables before touching it. |
| **Neon `ep-late-scene-az5h5x1g`** (ap-southeast-1) | Yes: 18 published exams, 1,147 published questions, 18 bundle items, all migrations applied | A fresh DB used for testing. No real users, orders or saved admin settings. **Do not point Vercel at it.** Its password was pasted into a chat, so treat it as exposed: rotate or delete it. The old PC's `.env` / `.env.local` pointed at it; those files are gitignored and are not in this repo. |
| Local Postgres `adc_local` on `127.0.0.1:55434` (`npm run db:local`) | n/a | Not running when last checked. |

### What is left, in order
1. **Security:** reset the Neon password for `ep-late-scene-az5h5x1g` (or delete that database). Never commit connection strings; recreate `.env` / `.env.local` on the new machine from `.env.example` (they are not in git).
2. **Decide the target:** confirm which database Vercel production really uses. If it is `ep-raspy-cake`, continue; do not switch Vercel to the test database (the live users, orders and encrypted settings would disappear from the site).
3. **User approval is required** before writing to production (constraint 3 above). Then, in a shell, export the production strings (do not put them in a committed file; `.env.production.local` is gitignored if you prefer a file) and run:
   ```bash
   export DATABASE_URL="<pooled production url>"  DATABASE_URL_UNPOOLED="<direct production url>"
   npx prisma migrate status                       # must show no pending migrations; if it does, follow DEPLOYMENT_CHECKLIST.md first
   npx tsx scripts/seed-adc-mock-sets.ts           # dry run: prints the host and what exists
   npx tsx scripts/seed-adc-mock-sets.ts --yes     # writes 17 exams / 960 questions
   ```
   If `migrate status` shows pending migrations, stop: the seed reads every `Exam` column and will fail on an older schema.
4. **Bundle wording:** the live bundle description still says "180+" questions. Update it in Admin → Bundles (the repo seed text says "1,100+ … 17 full mock exam sets"). Do not run the full `prisma/seed.ts` on production just for this.
5. **Code to `main`:** the label display change and this handoff are on branch `pc-backup-2026-12-06`, not `main`. Merge via PR when approved. A push to `main` triggers a Vercel deploy but changes no data.
6. **Verify live:** the bundle page should say "Includes 18 full practice exams (1020 unique questions across all sets)"; `/practice-exams/adc/adc-mock-exam-set-3/teaser` should redirect to `/exam/<id>`. Vercel may cache for a few minutes. Then update `features.json` FEAT-011 to `done`.

### Known caveats and open items
- **Domains are guessed.** Each question's domain (for the per-domain score breakdown) is inferred from keywords in the scenario text. Roughly: Restorative 250, Diagnosis 216, Periodontics/Surgery 208, Paediatric 139, Medical 113, Infection Control 25, Professional Practice 9. Spot-check and fix in Admin → Questions if it matters; Professional Practice and Infection Control look under-represented.
- **Answer keys skew to "A"** in the source files: every question in sets 5, 8, 9, 12, 19 and 20 has "A" as the answer, the rest are mostly "A" (only set 3 is balanced). The exam runner shuffles options per attempt (`shuffleSeeded`), so students do not see it, but the stored `correct` ids are mostly `a`.
- **Unparsed file:** `ADC_Style_Mock_Exam_14_Scenarios.docx` sits in the repo root, not in `questions/`, and has no "Set N" in its name, so the parser skips it. There is also no Set 1, 2 or 18 file. Rename and move it into `questions/` (e.g. `..._Set_2_...`) and re-run the parser if it should be included.
- **Teaser total is 180**, not 10 per exam: the 187 original questions bring their own teaser flags. The site serves exactly 10 per exam (`getTeaserSize()`), so students are unaffected.
- **Bundle page** header stats ("60 questions, 180 min") still come from the first exam (Part 1); the included-exams list and total are correct.
- **Env gotcha:** Next.js reads `.env.local` before `.env`, and shell variables beat both. Prisma CLI (`migrate`, `tsx` scripts) reads only `.env`. A mismatch between the two sent a build to the wrong database once.
- `npm run lint` is broken (see `CLAUDE.md`); `npm run typecheck` and `npm run build` pass (build needs a reachable `DATABASE_URL`).

### Verified vs not verified
- Verified: parser output (960 questions, no errors); counts read back from `ep-late-scene` (18 / 1,147 / 18); `npm run typecheck`; `npm run build` against `ep-late-scene`; bundle page text and the Set 3 teaser → exam page (no correct-answer data sent to the browser) against `ep-late-scene`; the new seed command's dry run.
- Not verified: anything on the live Vercel database after 2026-11-11; a full exam run to submit/score on a mock set; the admin pages and mobile `/api/mobile/*` catalog with the new exams; the other 16 mock teasers.

## 1. Current state (2026-10-27) — older, partly superseded by §A

- **Branch `main`, last commit `d1d8310`** (booklet study system + paid-access policy + study redesign + UI consistency — pushed). **The working tree is NOT clean:** the INR-enforcement session (issue.ts FX removal, SGD display removal, dead PayNow path deletion, agent rules) and this documentation pack are **uncommitted**. Commit them first (after a fresh typecheck/lint/build — see `KNOWN_ISSUES_AND_TODO.md` P0).
- **Typecheck clean; `test:inr` 19/19; `test:booklet` 27/27** on the current tree. Integration 38/38 and HTTP 21/21 ran earlier the same day (pre-INR-edit; booklet logic untouched since). Lint/build should be re-run once before committing.
- **Dev server** normally runs at `http://localhost:3040` (`npm run dev -- -p 3040`) against the embedded local Postgres (`npm run db:local`, port 55434, DB `adc_local`).
- **Production** is on Vercel + Neon and only has content up to `fb075b2`-era features; INR-enforcement code and the booklet system are **not yet deployed**. Deployment requires user approval and a careful `prisma migrate deploy` (see `TESTING_AND_DEPLOYMENT.md` §4 — past incident: deploy hit production).

## 2. What exists and works (verified — details in FEATURE_STATUS.md)

- **Exam engine** (timed/practice, autosave, flagging, palette, review-before-submit) with server-side scoring and per-domain results; free 10-question guest teaser with OTP gate.
- **Stripe INR checkout** → atomic fulfillment (order → PAID, entitlement, GST invoice with sequential numbering, receipt email); idempotent signature-verified webhooks; refunds/credit notes; coupons; vouchers with delivery scheduling. PayNow/HitPay/PayPal **disabled by policy** (guards tested); Cashfree scaffolding inactive.
- **Study booklets:** admin convert/review/publish pipeline (Gemini or JSON import), student library + TOC + chapter reader (six modes + MCQs + PDF source inspector with printed↔physical page mapping), private figures, progress/bookmarks, entitlement + free-preview + expiry rules, license-as-publication-safeguard policy.
- **Dashboards:** candidate dashboard + 27-page admin dashboard (orders, users, catalog, invoices, reports, settings, CMS, audit).
- **Local testing aids:** `scripts/dev-booklet-fixture.ts` creates a clearly-labeled synthetic **published** booklet so student flows are testable without touching the real eTG booklet.

## 3. Known blockers (do not "fix" by bypassing)

- **eTG booklet (`tg-oral-dental`) is invisible to students by design**: `DRAFT`, `licenseConfirmed: false` (the stored note is not licensing evidence), all 42 chapters clinically unreviewed. Only the user can authorize licensing confirmation + named clinical review + publication through the admin workflow. The 42-chapter/9-section TOC is verified complete and will surface it automatically once published.
- All other open items are in [`KNOWN_ISSUES_AND_TODO.md`](KNOWN_ISSUES_AND_TODO.md) (OTP rate limiting, CI, visual QA pass, hand-rolled admin tables, stale `docs/ADC_HANDOFF.md`, etc.).

## 4. Recommended next steps, in order

> **Production-readiness audit for `6568a24`:** see `DEPLOYMENT_CHECKLIST.md` — verified local facts, the approval-gated Neon migration + Vercel deploy runbook, rollback plan, and the auto-deploy risk (check Vercel BEFORE promoting: the admin orders/invoices pages require the Neon migration first).

1. **Verify + commit the working tree** (INR enforcement + doc pack): `npm run typecheck && npm run lint && npm run build`, then commit (suggested message: "feat(currency): enforce INR-only across the app; remove legacy SGD display and dead PayNow UI; add currency rules + regression guard") and push.
2. **Visual QA pass** (desktop 1440×900 + mobile 390×844, light/dark): study library/TOC/reader redesign and the INR-touched admin invoices/tax pages. Fix anything visually off using the design tokens in `globals.css`.
3. **CI workflow** (`.github/workflows/ci.yml`): typecheck, lint, unit suites; optionally the integration suite with a Postgres service.
4. **User decision required:** eTG licensing/review/publication. Nothing to code until the user provides a real licence record and clinical review.
5. Only then: Cashfree activation decision (FEAT-006), OTP rate limiting, and admin-table consolidation.

## 5. Where things live (quick map)

| Need | Go to |
|---|---|
| Rules & currency policy | `AGENTS.md` (§1.1) |
| Architecture / data flow | `PROJECT_OVERVIEW.md` |
| Models, API routes, access rules | `DATABASE_AND_API.md` |
| Feature evidence | `FEATURE_STATUS.md` |
| Commands, test setups, deploy | `TESTING_AND_DEPLOYMENT.md` |
| Past work detail | `IMPLEMENTATION_HISTORY.md`, `progress.md` |
| Open items | `KNOWN_ISSUES_AND_TODO.md`, `features.json` |
| Backlog spec (do not activate) | `docs/future-plans/CASHFREE_PAYMENT_GATEWAY_INTEGRATION.md` |

## 6. Safe commands to resume work

```bash
npm run db:local            # 1. start embedded Postgres (keep running)
npm run dev -- -p 3040      # 2. dev server on http://localhost:3040
npm run typecheck           # 3. verify
npm run lint                # 4. verify
npm run test:booklet        # 5. booklet unit tests
npx tsx scripts/test-inr-migration.ts   # 6. currency acceptance + SGD guard (local DATABASE_URL)
# integration/HTTP suites: see TESTING_AND_DEPLOYMENT.md §2 (throwaway DB + second server)
```
