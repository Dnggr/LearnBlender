# AI activity log

## 2026-12-24: Task 1, repo scaffold, lesson source and sync script

**Built**

- Root files and docs.
- `lessons/2-03-extrude.json`: 8 steps, 4 hotspots, 4 mistakes, 4 checks, 3 hints and 7 cards.
- `contract/result-link.vector.json`, the shared result-link example.
- `scripts/sync-lessons.mjs`, which validates lessons and copies them into `web/` and `extension/`.

**Tested**

- 13 Node tests pass, and `sync` then `sync:check` exits 0.
- The lesson's extrude (four corner faces, 0.7 along the face normal) was run in Blender 5.3.1 in background mode. The feet landed at z = 0 with no ngons.
- Hotkeys and menu names were checked against the Blender Manual through search results, and against the keymap and menu scripts of Blender 5.3.1. The manual site blocks automated page loads, so nobody has opened the pages directly yet. Blender 5.2 itself was not tested.
