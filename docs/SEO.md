# SEO Plan — Higgsfield Game + Anime Connector

Repository: https://github.com/vihan-giri/higgsfield-game-anime-connector
Landing page source: `site/index.html` (single file, no external
dependencies, ready for GitHub Pages — see "Publishing the landing page").

This document is the discoverability plan for the repo and landing page:
which searches we want to be found for, where each topic is covered, what
to put in the GitHub About box, how to earn backlinks honestly, and a
realistic timeline. It makes no ranking promises. SEO here is mostly
"be clear, be useful, be linked from real places, and wait" — there is no
shortcut that survives contact with a search engine, and keyword stuffing
actively hurts.

## Positioning in one sentence

A **free, bring-your-own-keys (BYOK) Higgsfield API connector and MCP
server** that turns any API model into a strict **AI game-making and
anime-making agent**, with a Forma + Godot (Lite) or Blender (Pro)
pipeline — while Higgsfield generation itself still needs the user's own
Higgsfield platform key and credits.

Every page should repeat that sentence in its own words, including the
honest limit. The limit is part of the positioning: people searching for
"free Higgsfield" must land on a page that immediately explains what is
free (the connector, playbook, MCP package, pipeline) and what is not
(Higgsfield generation credits). That honesty prevents bounce, angry
issues, and "scam" comments, all of which are worse for ranking than a
slightly less clicky title.

## Target queries

Intent key: **Informational** = wants to learn; **Transactional** = wants
to download/install/use; **Navigational** = looking for this project;
**Comparison** = choosing between tools.

| # | Target query | Intent | What the searcher actually wants | Covered where |
|---|---|---|---|---|
| 1 | Higgsfield API connector | Transactional | A way to call/operate Higgsfield from their own code or agent | README title + "What is this Higgsfield API connector?" heading; site title, H1, meta description; `docs/BLUEPRINT.md` §5 |
| 2 | Higgsfield MCP server | Transactional | An MCP server they can add to Claude/Codex/other agents to drive Higgsfield | README "Higgsfield MCP server" heading; site features + FAQ; `docs/BLUEPRINT.md` §7; `playbook/05-mcp-and-agent-packaging.md` |
| 3 | free Higgsfield connector / free Higgsfield API tool | Transactional (with a misconception to correct) | Free generation — must be met with the honest free-vs-paid boundary immediately | README subtitle, "Why", "Honest limits"; site hero + honest-limits section + FAQ |
| 4 | AI game making agent | Informational → Transactional | An agent that helps build a game end to end, not just generate clips | README "How it will work: the AI game-making and anime-making pipeline"; site features/how-it-works; `playbook/02-game-pipeline.md` |
| 5 | AI anime maker / AI anime generator workflow | Informational → Transactional | Character-consistent anime scenes and a repeatable workflow | README subtitle + playbook table; site features; `playbook/03-anime-pipeline.md` |
| 6 | BYOK AI agent | Informational / Transactional | An agent where they supply their own API keys instead of a subscription | README "BYOK AI agent" heading; site features + FAQ; `docs/BLUEPRINT.md` §3, §11 |
| 7 | Godot Blender AI pipeline | Informational | How AI-generated assets get into Godot via Blender/Forma | README Editions heading + 3D pipeline section; site Lite/Pro table; `playbook/04-blender-forma-godot-pipeline.md`; `docs/BLUEPRINT.md` §6 |
| 8 | Higgsfield models list / Higgsfield model settings | Informational | Which Higgsfield models exist, their settings and media roles | README "What the reverse engineering found"; `data/catalog.json`; `docs/REVERSE-ENGINEERING-MAP.md` |
| 9 | Open Higgsfield reverse engineering | Informational | How Open Higgsfield works under the hood | README reverse-engineering section; `docs/REVERSE-ENGINEERING-MAP.md`; `docs/REA-EVIDENCE.md` |
| 10 | Higgsfield for Claude / add Higgsfield to Claude | Transactional | Connect Higgsfield to Claude specifically | README MCP heading/body; site FAQ; `docs/BLUEPRINT.md` §7 |
| 11 | AI game cutscene generator / AI game trailer workflow | Informational | Cutscenes/trailers for an indie game | `playbook/02-game-pipeline.md`; site features (secondary mention only) |
| 12 | Higgsfield Game Anime Connector (brand) | Navigational | This exact project | Repo name, README H1, site title/canonical/JSON-LD |

Notes on the list:

- Queries 1, 2, 6 and 7 are the realistic early wins: specific,
  low-competition, and exactly what the project is. Query 3 has volume
  but the wrong expectation; we answer it honestly rather than chase it.
- Queries 4 and 5 are broad and competitive (large funded tools rank
  there). We cover them naturally in headings and content, but do not
  expect to rank for the bare phrases soon; long-tail versions
  ("AI game making agent with Godot", "anime character consistency
  Higgsfield workflow") are the attainable form.
- Do not add queries the project cannot honestly satisfy, e.g. "free
  Higgsfield credits", "Higgsfield unlimited free", "Higgsfield
  alternative free generation". Ranking for those would bring the wrong
  users and break trust.

## Where each surface does its job

| Surface | SEO job | Current state |
|---|---|---|
| Repo name `higgsfield-game-anime-connector` | Matches queries 1, 4, 5, 12 in the URL itself | Done; do not rename (renames lose accumulated links) |
| GitHub About description + topics | GitHub search, topic pages, and the snippet search engines often reuse | Suggestions below; set by the maintainer |
| README | Main indexable text on GitHub; headings carry queries 1, 2, 4–7 | Keyword-rich subtitle, headings and badge alt text; honest limits kept prominent |
| `site/index.html` | The page search engines can fully index: title, meta description, OpenGraph/Twitter cards, JSON-LD `SoftwareApplication`, semantic headings | Done in this change; needs GitHub Pages enabled to be reachable |
| `docs/` + `playbook/` | Long-tail informational coverage (queries 7–9, 11); each doc is a potential landing page | Exists; link to them from README/site with descriptive anchor text, not "click here" |
| `data/catalog.json` | Machine-readable asset people may link to directly | Exists; mention the 38-model count accurately and update it when the catalog refreshes |

Anchor-text rule for internal and external links: describe the target
("the Higgsfield MCP server packaging guide"), never "here" / "link" /
the bare URL alone. Vary the wording; identical anchor text everywhere
looks manufactured.

## GitHub About box — suggestions for the maintainer

Description (keep under ~160 characters so it survives as a snippet;
pick one):

1. `Free BYOK Higgsfield API connector + MCP server that turns any API model into a strict AI game-making and anime-making agent. Forma + Godot / Blender pipeline.`
2. `Free Higgsfield MCP server and connector for AI game making and anime making. Bring your own API keys; strict playbook; Godot + Blender pipeline.`

Both are honest: "free" modifies the connector, and "bring your own API
keys" signals that generation needs the user's own Higgsfield key. Do not
write "free Higgsfield generation" or "unlimited" anywhere.

Website field: the GitHub Pages URL once Pages is enabled (see below);
until then, leave it empty rather than pointing at a dead link.

Topics (GitHub allows up to 20; lowercase, hyphens, no spaces). Suggested
set, in priority order:

```
higgsfield
higgsfield-api
mcp-server
model-context-protocol
ai-agent
byok
game-development
anime
ai-video-generation
godot
blender
ai-game-development
text-to-video
image-to-video
claude
open-source
indie-game-dev
animation
video-generation
developer-tools
```

Topic hygiene: every topic must be defensibly true of the repo today or
of its stated roadmap (e.g. `mcp-server` is core to the design). Do not
add topics for unrelated popular tools to borrow traffic; GitHub topic
spam gets reported and the visitors bounce.

## Publishing the landing page

`site/index.html` is a single self-contained file (inline CSS, no
scripts, no external fonts/images), so it can be served as-is. Two honest
ways to publish it on GitHub Pages:

1. **GitHub Actions (recommended for a `site/` folder):** add a Pages
   workflow that uploads the `site/` directory as the Pages artifact.
   GitHub's branch-based Pages source only offers the repo root or a
   `/docs` folder, so a `site/` folder needs Actions (or a move).
2. **Move/copy to `docs/`:** branch-based Pages from `main` + `/docs`
   works with zero workflow, but `docs/` here already holds the project
   documentation, and an `index.html` among the Markdown files is easy to
   confuse with a doc. Only choose this if avoiding Actions matters more.

After Pages is live:

- Set the repo Website field to the Pages URL.
- Update the landing page canonical and `og:url` from the repo URL to the
  Pages URL (they currently point at the repo, because that is the only
  live URL; a canonical should name the page's own preferred URL once it
  has one).
- Submit the Pages URL in Google Search Console and Bing Webmaster Tools
  (free; needs the maintainer's account) and check the JSON-LD with
  Google's Rich Results Test.
- Add the Pages link near the top of the README with descriptive anchor
  text.

## Backlink and content plan

Backlinks must be earned, not bought or farmed. One genuine link from a
relevant community beats a hundred directory submissions, and paid/link-
scheme links can get the domain penalised. Plan, in order:

### Phase 0 — foundations (before any promotion)

- GitHub About + topics set; Pages live; Search Console verified.
- README and site say the same honest thing; a visitor from any link
  understands in 10 seconds what is free and what needs a Higgsfield key.
- At least one real, checkable artifact to link to: the 38-model catalog,
  the reverse-engineering map, or a dry-run demo. Promoting an empty
  promise wastes the one first impression each community gives.

### Phase 1 — write where developers already read

- **dev.to / Hashnode article:** "I reverse-engineered Open Higgsfield:
  38 models, their settings, and the quirks" — a genuine technical
  write-up of `docs/REVERSE-ENGINEERING-MAP.md`, linking to the repo and
  catalog. Technical findings earn links; launch announcements do not.
- **Second article (later):** "Turning any API model into a game/anime
  specialist with a strict playbook + MCP" — the BYOK/router/playbook
  design from `docs/BLUEPRINT.md`.
- Cross-post with a canonical link back to the Pages site (dev.to and
  Hashnode both support canonical URLs) so ranking credit consolidates.
- **GitHub itself:** answer relevant issues/discussions in MCP, Godot and
  Higgsfield-adjacent repos helpfully, linking only when the connector
  genuinely solves the problem. Contribute small fixes upstream where
  sensible; a real contributor profile is a durable signal.

### Phase 2 — video and community

- **YouTube Shorts / short demos:** one honest dry-run walkthrough
  ("free Higgsfield connector, bring your own key — here is the model
  router picking a shot"), with the repo + Pages links in the description
  and a pinned comment. Description text is indexable: include the target
  phrases naturally ("Higgsfield MCP server", "AI game making agent",
  "BYOK") plus the honest limit line. No fake generation results: label
  dry-run footage as dry-run.
- **Communities:** Godot forums/Discord showcase channels, r/godot,
  r/mcp or MCP community lists, indie game-dev and anime-production
  communities — only where self-promotion rules allow it, framed as
  "built this, feedback welcome", never as disguised ads. Read each
  community's rules first; a removed post is worse than no post.
- **Awesome lists:** submit to relevant curated lists (awesome-mcp-servers
  style lists, Godot tooling lists) once the MCP server actually runs end
  to end; list maintainers reject vaporware, and a rejection on record
  makes the second attempt harder.

### Phase 3 — launch platforms (only when there is something to launch)

- **Product Hunt:** later, when a downloadable Windows/Android build or a
  working MCP package exists and can be tried in minutes. Launching a
  README on Product Hunt burns the launch slot. Prepare: tagline using
  query 1/2 language, honest first comment about the free-vs-paid
  boundary, demo video, and the maker answering questions all day.
- **Hacker News (Show HN), Indie Hackers:** same rule — only with a
  runnable artifact and an honest write-up. These audiences reward the
  reverse-engineering story and punish hype.

### Ongoing

- Ship in public: each stage (connector core, MCP server, bundles) gets a
  short changelog post + a Short; fresh, accurate content is the most
  reliable ranking input we control.
- Keep numbers current (model count, test count, stage). Stale claims
  ("38 models" after a refresh to 50+) quietly erode trust and snippet
  quality.
- Watch Search Console queries monthly; write the doc/article that
  answers the real query people used, instead of guessing new keywords.

## Honest ranking timeline

No top-result guarantee — for any query, on any timeline. Anyone
promising that is selling something. What is realistic for a brand-new
repo with zero stars, zero backlinks and no domain authority:

| Horizon | Realistic expectation |
|---|---|
| Days 1–14 | Repo and Pages site indexed (if submitted); brand query (12) finds us; GitHub internal search finds us by name/topics. Nothing else. |
| Weeks 2–8 | Long-tail, low-competition queries (1, 2, 6, 7 in their specific forms) may start appearing on page 2–5 as the first articles/links land. GitHub topic pages may surface the repo if stars arrive. |
| Months 2–4 | With a working MCP package, 2–3 genuine articles, a few community links and steady commits: page 1 becomes *possible* for the most specific queries ("Higgsfield MCP server", "Higgsfield API connector"), not guaranteed. Broad queries (4, 5) still unlikely. |
| Months 4–12 | Ranking follows reputation: stars, forks, real users linking from their own projects, release downloads, and content that keeps being useful. Broad "AI game making agent" / "AI anime maker" page-1 needs that reputation plus luck against funded competitors. |

What actually moves the needle, in order of impact: (1) a working,
tryable product people star and link to; (2) genuinely useful technical
content (the reverse-engineering findings are the strongest asset today);
(3) consistent, honest presence in the communities above; (4) time.
What does not: keyword stuffing, buying links/stars, submitting to link
directories, or repeating "free Higgsfield" louder.

Stars are a GitHub-internal ranking and social-proof signal, not a Google
ranking factor directly — but the links and mentions that accompany real
stars are. Never buy or trade stars; GitHub bans accounts for it and the
signal is worthless to search engines anyway.

## Measurement

- Google Search Console + Bing Webmaster Tools on the Pages site:
  impressions, queries, average position (monthly review, not daily).
- GitHub traffic insights (repo Insights → Traffic): referrers show which
  article/community actually sent people; do more of that.
- Stars/forks/issues as product signal, not vanity: a star spike with no
  issues usually means a link somewhere — find it and thank them.

## Maintenance checklist

- [ ] About description + topics set (suggestions above)
- [ ] GitHub Pages enabled for `site/`; Website field set
- [ ] Canonical + `og:url` updated to the Pages URL once live
- [ ] Search Console + Bing verified; sitemap submitted if one is added
- [ ] Model/test counts in README + site updated at each stage
- [ ] One technical article per shipped stage; canonical back to site
- [ ] Monthly Search Console query review; answer real queries with docs

## Indexing check — 2026-12-16 (~15:21 IST)

Web search for `higgsfield game anime connector github` and
`site:github.com/vihan-giri`: **repository NOT indexed yet.** This is
expected — the account and repo were created today (2026-12-16). New
GitHub repos typically take days to a few weeks to be indexed by Google;
GitHub's own internal search finds it immediately by name/topics.
Actions taken by maintainer: repo pinned on the profile and a profile
README backlink added. No ranking is claimed until a recheck shows it.

### Weekly recheck plan
Every week (same queries + brand query `vihan-giri higgsfield connector`):
record date, indexed yes/no, position if shown, stars/forks, and referrers
from GitHub Insights → Traffic. Append results here; do not edit history.
First recheck due: 2026-12-23.

| Date | Indexed? | Position (brand query) | Stars | Notes |
|---|---|---|---|---|
| 2026-12-16 | No | — | 0 | Repo created today; pin + profile backlink added |

## GitHub Pages enable steps (for `site/`)

Branch-based Pages only serves repo root or `/docs`, so `site/` needs a
GitHub Actions workflow:
1. Repo → Settings → Pages → Build and deployment → Source: **GitHub Actions**.
2. Add `.github/workflows/pages.yml` using `actions/upload-pages-artifact`
   with `path: site` + `actions/deploy-pages` (official starter workflow,
   "Static HTML" template, change the artifact path to `site`).
3. Push, wait for the workflow, note the Pages URL
   (`https://vihan-giri.github.io/higgsfield-game-anime-connector/`).
4. Set repo About → Website to the Pages URL.
5. Update `site/index.html` canonical + `og:url` from the repo URL to the
   Pages URL, and README link to the site.

## IndexNow / Bing ping + Google Search Console (Vihan's steps)

**Bing / IndexNow** (fastest legitimate ping):
1. Bing Webmaster Tools (bing.com/webmasters) → sign in → Add site →
   paste the Pages URL → verify via the HTML meta tag it gives you
   (add the tag to `site/index.html`, push, click Verify).
2. Submit the Pages URL + repo URL under URL Submission.
3. IndexNow: generate a key in Bing Webmaster Tools, host
   `<key>.txt` at the site root, then ping
   `https://www.bing.com/indexnow?url=<page>&key=<key>` on each release.
   (Key file is public by design; it is not a secret credential.)

**Google Search Console**:
1. search.google.com/search-console → Add property → URL prefix → Pages URL.
2. Verify with the HTML meta tag method (same flow as Bing).
3. URL Inspection → paste Pages URL → Request Indexing. Repeat for repo URL
   is not possible (not your property) — Google indexes GitHub repos on its
   own schedule; the Pages site linking to the repo is the legitimate path.
4. Monthly: check Queries report; write docs answering real queries.

No spam, no bought links/stars, no link directories, no keyword stuffing —
only the legitimate routes above.

## Legitimate backlink ideas (in order)

1. **Profile README + pinned repo** (done by maintainer).
2. **dev.to / Hashnode article** — draft ready in `docs/launch-article.md`;
   publish with canonical URL pointing to the Pages site, link the repo.
3. **awesome-mcp / awesome lists** — PR to awesome-mcp-servers style lists
   only once the MCP server is runnable by strangers (it is: stdio, stdlib);
   follow each list's contribution rules, one honest line, no spam PRs.
4. **YouTube Shorts demos** — dry-run labelled as dry-run; repo link +
   target keywords + honest limit in description.
5. **Product Hunt / Hacker News** — only with a runnable download
   (APK release or one-command MCP install) and honest limits stated.
6. **Communities** — Godot/Blender/anime-dev forums: answer real questions,
   link only when genuinely relevant.
