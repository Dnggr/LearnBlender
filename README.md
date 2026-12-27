# Blearn

Blearn is a free site that teaches Blender 5.2, from the first cube to an animated fighter in Unity. A Blender extension checks each exercise and says what to fix. There are no accounts, no backend and no database. Progress stays in your browser, and you can save it to a file.

"Blearn" is a working name. Rename it before buying a domain or publishing the extension.

## The course

All 86 lessons are written. Each one has steps with a 3D model that shows how every part is made, an exercise that the extension checks, three hints, common mistakes and review cards. The page Review asks the cards of passed lessons again, each just before you would forget it.

| Level | Subject | Lessons |
| --- | --- | --- |
| 1 | First steps | 6 |
| 2 | Modeling | 11 |
| 3 | Materials and textures | 8 |
| 4 | Light and render | 4 |
| 5 | Sculpt and character | 7 |
| 6 | Rigging | 7 |
| 7 | Animation | 8 |
| 8 | Into Unity | 4 |
| 9 | Build a world | 8 |
| 10 | Your fighter, finished | 8 |
| 11 | More modifiers | 6 |
| 12 | Physics | 5 |
| 13 | Grease Pencil | 4 |

The site is made for a PC with a mouse, because Blender is.

## Where to read more

| File | What it says |
| --- | --- |
| [docs/STATUS.md](docs/STATUS.md) | What is done, what is left, and what to check by hand in Blender and Unity |
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the parts work together, and every field of a lesson |
| [PLAN.md](PLAN.md) | The first plan and the decisions in it |
| [CHECKLIST.md](CHECKLIST.md) | The phases of that plan |
| [AI_ACTIVITY.md](AI_ACTIVITY.md) | What was changed, in order |

## Folders

| Folder | What it holds |
| --- | --- |
| `lessons/` | One JSON file for each lesson, the only source for its text and checks. Models and pictures are in `lessons/assets/<id>/` |
| `solutions/` | One Python script for each lesson. It builds the correct model in Blender, writes the pictures of the steps, and proves that they match the text |
| `extension/` | The Blender extension, in Python, with its tests |
| `web/` | The Next.js site, and the root directory for Vercel |
| `scripts/` | The scripts that copy, build and check |
| `contract/` | An example of the result link that both sides are tested against |

Generated files are in `web/src/generated/`, `web/public/lessons/`, `web/public/downloads/` and `extension/blearn/lessons/`. Don't edit them by hand.

## See it on your PC

You need Node 22.

```
cd web
npm install
npm run dev
```

Then open http://localhost:3000.

`npm run dev` is for working on the site: it prepares each page when you open it for the first time, so that takes a moment. To use the site at full speed, run `npm run build` once and then `npm start` instead.

To check exercises, install the extension in Blender 5.2. Download the zip from the Extension page, or take it from `web/public/downloads/`. In Blender, open Edit > Preferences > Get Extensions. Click the small arrow at the top right, choose Install from Disk and pick the zip. Then press N in the 3D viewport and open the Blearn tab.

## Commands

In the root folder. There is nothing to install for these:

| Command | What it does |
| --- | --- |
| `npm run sync` | Copies the lessons and their models into `web/` and `extension/`, and refuses a lesson with a mistake in it |
| `npm run sync:check` | Changes nothing. Exits 1 and lists the files if a copy or the zip is out of date |
| `npm run build:extension` | Syncs, then builds the extension zip and copies it to the site |
| `npm test` | Runs the tests of these scripts |
| `npm run test:blender` | Runs the tests of the extension in Blender, without a window |
| `npm run solutions` | Runs the solution script of every lesson in Blender, then syncs. This takes a while |
| `node scripts/run-blender.mjs solutions/2-03-extrude.py` | Runs one of them |

The last three need Blender 5.2. Set `BLENDER` to the path of the program if it is not found.

In `web/`:

| Command | What it does |
| --- | --- |
| `npm run dev` | Starts the site at http://localhost:3000 |
| `npm test` | Runs the tests of the site |
| `npm run lint` | Checks the code |
| `npm run build` | Makes the version for the web |

## Changing a lesson

1. Edit the file in `lessons/`, never a copy.
2. Run its solution script if you changed what a step does. It says which step no longer matches Blender.
3. Run `npm run build:extension`. It also copies the lesson to the site.
4. Commit the source, the copies, the zip and `blearn-files.json` together.

## Putting it online

The site is at https://web-kappa-ashen-47.vercel.app. The repository is connected to a Vercel project with the root directory `web/`. **A push to `main` puts the site online.** A push to any other branch deploys nothing: `web/vercel.json` says so.

To move it to another address:

1. Put the new address in `blearn.config.json`, starting with `https://`. It is built into the extension, for **Send to site**.
2. Run `npm run build:extension`. It warns if the address only works on your own PC.
3. Commit `blearn.config.json`, `extension/blearn/config.json` and the files in `web/public/downloads/`, then push to `main`.
4. Open `/sitemap.xml` on the new address: the addresses in it must be those of the site. They come from Vercel, not from `blearn.config.json`.

## License

Blearn is free software under the GNU General Public License, version 3 or any later version (GPL-3.0-or-later). That goes for everything in this repository: the site, the extension, the lessons, the models and the pictures. The full text is in [LICENSE](LICENSE), and a copy of it is in the extension zip.

In short: anyone may use, change and share Blearn, also for money. Who shares a changed version must give its source under the same license. There is no warranty. What you make in Blender with the help of a lesson is yours.
