# Blearn

Blearn is a free site that teaches Blender, plus a Blender extension that checks each exercise and says what to fix. It has no accounts, no backend and no database. Progress stays in your browser.

"Blearn" is a working name. Rename it before buying a domain or publishing the extension.

The full plan is in [PLAN.md](PLAN.md). Only Phase 0 and Phase 1 are being built now: one lesson, `2-03-extrude`, end to end. [CHECKLIST.md](CHECKLIST.md) shows what is done.

## Folders

| Folder | What it holds |
| --- | --- |
| `web/` | Next.js site, and the Vercel root directory |
| `extension/` | Blender extension, written in Python |
| `lessons/` | One JSON file per lesson, the only source for lesson text and checks. Models go in `lessons/assets/<id>/` |
| `solutions/` | One Python script per lesson that builds the correct model |

`web/src/generated/`, `web/public/lessons/` and `web/public/downloads/` hold generated files. Don't edit them by hand.

There are also two small support folders: `scripts/` for the build scripts and `contract/` for the result-link example that both sides are tested against.

## Commands

You need Node 22. The root scripts have no dependencies, so there is nothing to install. Run these from the repo root:

| Command | What it does |
| --- | --- |
| `npm run sync` | Copies lessons and assets into `web/` and `extension/` |
| `npm run sync:check` | Changes nothing. Exits 1 and lists the paths if any copy is out of date |
| `npm run solutions` | Builds the 2-03 table in Blender, checks it, exports its models and starter file, then syncs. `starter.blend` changes on every run, even when the slab does not |
| `npm test` | Runs the tests for the root scripts |
| `npm run test:blender` | Runs the extension tests in Blender without a window. Set `BLENDER` to the path of `blender.exe` if it is not in the default folder |
| `npm run build:extension` | Syncs, then builds `dist/blearn-<version>.zip` and copies it to `web/public/downloads/`. Commit that copy |

The site has its own dependencies. Run `npm install` in `web/` once, then run these from `web/`:

| Command | What it does |
| --- | --- |
| `npm run dev` | Starts the site at http://localhost:3000 |
| `npm test` | Runs the site's tests |
| `npm run lint` | Checks the code with ESLint |
| `npm run build` | Makes the production build |

## Installing the extension

In Blender, open Edit > Preferences > Get Extensions, choose Install from Disk in the menu at the top right, and pick the zip. Then press N in the 3D viewport and open the Blearn tab.

## Changing a lesson

1. Edit the file in `lessons/`, never a copy.
2. Run `npm run sync`.
3. Run `npm run build:extension`, because the zip contains the lesson too.
4. Commit the source, the copies and the zip together.

The site address the extension opens is `siteUrl` in `blearn.config.json`. Run `npm run build:extension` after changing it.
