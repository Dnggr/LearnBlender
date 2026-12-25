# Blearn

Blearn is a free site that teaches Blender, plus a Blender extension that checks each exercise and says what to fix. It has no accounts, no backend and no database. Progress stays in your browser.

"Blearn" is a working name. Rename it before buying a domain or publishing the extension.

The full plan is in [PLAN.md](PLAN.md). Seven lessons of level 2 (Modeling) and its project are built. [CHECKLIST.md](CHECKLIST.md) shows what is done and what the owner has to do, and [docs/STATUS.md](docs/STATUS.md) what is left.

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
| `npm run sync:check` | Changes nothing. Exits 1 and lists the paths if a copy or the extension zip is out of date. It does not need Blender |
| `npm run solutions` | Builds every lesson's models in Blender, proves that the exercise passes its checks and that wrong models fail, exports the models and starter files, then syncs. `npm run solutions -- 2-08` runs one lesson. It keeps the old `starter.blend` when nothing in it has changed |
| `npm test` | Runs the tests for the root scripts |
| `npm run test:blender` | Runs the extension tests in Blender without a window. Set `BLENDER` to the path of `blender.exe` if it is not in the default folder |
| `npm run build:extension` | Syncs, then builds `dist/blearn-<version>.zip` and copies it to `web/public/downloads/` with `blearn-files.json`, a list of what is in it. Commit both. Warns when the site address only works on this PC |

The site has its own dependencies. Run `npm install` in `web/` once, then run these from `web/`:

| Command | What it does |
| --- | --- |
| `npm run dev` | Starts the site at http://localhost:3000 |
| `npm test` | Runs the site's tests |
| `npm run lint` | Checks the code with ESLint |
| `npm run build` | Makes the production build |
| `npm run e2e` | Tries the built site in a real browser. Run `npm run build` first, and `npx playwright install chromium` once. GitHub runs this and the other tests that don't need Blender on every push |

## Installing the extension

In Blender, open Edit > Preferences > Get Extensions, choose Install from Disk in the menu at the top right, and pick the zip. Then press N in the 3D viewport and open the Blearn tab.

## Changing a lesson

1. Edit the file in `lessons/`, never a copy.
2. Run `npm run sync`.
3. Run `npm run build:extension`, because the zip contains the lesson too.
4. Commit the source, the copies, the zip and `blearn-files.json` together.

## Deploying

The site is live at https://web-kappa-ashen-47.vercel.app, from a Vercel project whose root directory is `web/`. A push to `main` deploys it.

`siteUrl` in `blearn.config.json` is the address that **Send to site** opens. It is built into the extension zip, so after a change run `npm run build:extension` and commit `blearn.config.json`, `extension/blearn/config.json` and the files in `web/public/downloads/`.

When the extension changes, raise `version` in `extension/blearn/blender_manifest.toml` and `EXTENSION_VERSION` in `web/src/lib/extension.ts`, build it, and delete the old zip from `web/public/downloads/`.
