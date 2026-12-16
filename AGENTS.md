# Yook guide for coding agents

This guide applies to the whole repository. [README.md](README.md) covers playing the game and using the editors. Run commands from the repository root. The tests rely on Python assertions, so leave `PYTHONOPTIMIZE` unset and omit `-O`.

## Before editing

- Check `git status --short` and the diff for files you plan to touch. Preserve existing work, including untracked files.
- Treat `build/` as local storage. It can contain player saves, captures and audio alongside reproducible ROMs. Use a temporary directory or a fresh `--output` path for experiments.
- Keep the checked-in GB Studio resources in French. Build both languages in temporary copies with `.tools/build_roms.py`. Use the source inputs below when changing generated files.

## Where to make changes

The [GB Studio 4.3.2 project](Yook.gbsproj) defines scenes and scripts. The [C engine plugin](plugins/phare/engine/) runs the game. Python scripts generate assets and test the ROMs. The browser editors use plain JavaScript.

| Task | Start here |
| --- | --- |
| Movement, cooking, orders, clock and scoring | [service.c](plugins/phare/engine/src/service.c) runs the kitchen. [campaign.c](plugins/phare/engine/src/campaign.c) handles results, unlocks, stars and settings. |
| Scene transitions | Compare [campaign.h](plugins/phare/engine/include/campaign.h) with [project/scripts](project/scripts/) and [project/scenes](project/scenes/). GB Studio branches on the numeric values of `restaurant_id` and `service_state`. |
| Campaign or kitchen rules | [story.json](story-editor/story.json) defines the campaign. [kitchens.json](story-editor/kitchens.json) defines tile codes, plans, recipes, themes and IDs. [story_campaign.py](.tools/story_campaign.py) compiles them. [story_kitchens.c](plugins/phare/engine/src/story_kitchens.c) loads them. |
| Pause menu, recipe book and translations | [kitchen_menu.c](plugins/phare/engine/src/kitchen_menu.c), [textes.json](textes.json) and [localization.py](.tools/localization.py) |
| Link Cable co-op | [coop.c](plugins/phare/engine/src/coop.c) and [check_link.py](.tools/check_link.py) |
| On-cartridge editor | [workshop.c](plugins/phare/engine/src/workshop.c) handles the UI, [design_rules.c](plugins/phare/engine/src/design_rules.c) validates kitchens and [design_store.c](plugins/phare/engine/src/design_store.c) persists them. |
| Browser campaign editor | [model.js](story-editor/model.js) handles campaign data, [editor.js](story-editor/editor.js) drives the UI and `story-editor/drafts.js` manages browser storage. |
| Fixture artwork | [Sprite editor](story-editor/sprites/editor.js) → [fixture_editor.py](.tools/fixture_editor.py) → [fixture-overrides.json](story-editor/fixture-overrides.json). [draw_art.py](.tools/draw_art.py) coordinates the generators. |

## Regeneration

| Change | Command to run in the working tree |
| --- | --- |
| Story data only | `python .tools/story_campaign.py` |
| Text, fixture overrides, kitchen definitions or artwork used by the editors | `python .tools/draw_art.py --graphics-only` |
| Generator changes that also affect the chef sprite or project palettes | `python .tools/draw_art.py` |

The Story generator writes `story_data.h`, `kitchen_layouts.h` and `kitchen_rules.h` under [engine/include](plugins/phare/engine/include/). The graphics pass also runs the Story generator, writes `ui_text.h`, updates tile headers, backgrounds and web previews, and refreshes the [asset board](story-editor/kitchen-asset-board.png). Review the generated diff. The quick suite regenerates in a temporary copy and compares it with the working tree.

- Supply both `fr` and `en` for **in-game text**. Preserve references such as `{menu.story}`, runtime placeholders such as `{n}` and the `fit` constraints. Recipe steps allow 11 lines of 18 characters. Each page has a 52-glyph budget including the title, symbols, arrows and page counter.
- Check **both sprite views** and cabinet joins. The compact drawing is 16 × 12 pixels above a drawer. When a solid tile sits below the station, the overhead drawing fills 16 × 16 pixels. Undo and redo share a 200-operation limit across drawings.
- Edit the **music** in [deux_tabliers.uge](assets/music/deux_tabliers.uge) with GB Studio. The MP3 is a listening copy. `python .tools/compose_yook.py build/original.uge` recreates the original score for comparison. `python .tools/record_yook.py build/candidate/Yook-fr.gbc build/title.s8` captures signed 8-bit mono PCM. Both commands require a new output file.

## Campaign compatibility

In **Story format v1**, array order determines progression. Give each level a unique `slot` from 0 to 63. **Keep the slot when moving or renaming a level.** Each level has 1–8 orders and integer times in seconds satisfying `1 <= threeStars <= twoStars <= seconds <= 255`. Star thresholds measure elapsed time. Custom names require both languages and allow up to 12 characters each.

- Use seven rows of ten tile codes, one `@` start and a reachable `G` serving hatch. Every station required by an order must be accessible from the start. Keep the browser model, Python compiler and cartridge validator consistent with [tests/plans.json](tests/plans.json).
- A level replaces each inherited restaurant field in full. This applies to `layout`, `cabinetSkin`, `wallSkin`, `floorSkin`, `wallSkins`, `wallVariations` and `floorVariations`. An empty map clears inherited overrides. Cell keys run from `"0"` to `"69"` in row order. The editor expands defaults on load. Preserve [legacy v1 imports](story-editor/examples/legacy-v1.json).
- The compiler hashes `rulesVersion`, the playable layout, ordered dishes, duration and both thresholds. Names and decorations can change without invalidating stars. The first win on a different challenge replaces the old record in that slot. Changing `rulesVersion` affects every challenge.
- Link protocol 4 compares a fingerprint of the ordered challenges. French and English builds can play together. Changing the sequence or gameplay data breaks compatibility. Co-op must leave solo records untouched.

## Persistent data

Keep cartridge RAM regions in bank zero separate. If a format changes, exercise migration, invalid data and interrupted writes before relying on new saves.

| Address | Contents |
| --- | --- |
| `0xA000` | Campaign signature, packed stars and independent music preference |
| `0xA100` / `0xA900` | Legacy v1 and current v2 workshop libraries, each with two revisions |
| `0xB100` | Per-slot challenge identifiers for v3 campaign records |
| `0xB200` | Checksummed journal for awards, migration and resets, replayed on startup |

[legacy_medals.h](plugins/phare/engine/include/legacy_medals.h) identifies the original twelve challenges for older saves. Keep this table frozen. Preserve numeric item, recipe, tool and style IDs when editing shared rules. Erasing Story stars must preserve the music preference and the workshop.

Browser drafts are separate from cartridge saves. The Story editor uses Web Locks to coordinate tabs, keeps selections per tab and saves conflicting edits as separate copies. The sprite editor writes to disk through `/api/fixtures`. Preserve its per-drawing conflict checks and atomic file replacement.

## Build and verification

Follow the [build setup](README.md#build-the-game). The CLI lookup order is `--cli`, `.tools/gb-studio-cli/.webpack/cli/gb-studio-cli.js`, the equivalent under `out/cli`, then `gb-studio-cli` on `PATH`. If a Windows source build cannot locate its resources, copy `out/cli` to `.webpack/cli` within the same GB Studio 4.3.2 checkout.

Run the quick suite after editing shared rules or generators. Choose additional checks that exercise the change. Each suite below includes the preceding checks.

| Command | Coverage |
| --- | --- |
| `python .tools/check.py` | Fast checks for scene contracts, campaign identity, layout validation, memory limits and regenerated files |
| `python .tools/check.py roms` | Temporary FR/EN build, PyBoy campaign, service, workshop and music tests in both languages, then a virtual Link session |
| `python .tools/check.py bgb` | BGB timing, Link handoff, packet loss and mismatched campaigns. Requires `.tools/bgb/bgb.exe`. |
| `python .tools/check.py all` | Both browser editors, tile connections, 64-level campaigns and a comparison with a build from Git-tracked files |

To rerun one failing check after a candidate build, use the matching command directly.

```sh
python .tools/check_campaign.py build/candidate/Yook-fr.gbc
python .tools/check_service.py build/candidate/Yook-fr.gbc --bgb
python .tools/check_workshop.py build/candidate/Yook-en.gbc
python tests/check_music.py build/candidate/Yook-en.gbc
python .tools/check_link.py build/candidate/Yook-fr.gbc --guest-rom build/candidate/Yook-en.gbc --virtual
```

- Omit `--bgb` from the service check for PyBoy alone. Replace `--virtual` with `--loss` in the Link check for packet loss and stale packets, or with `--loss --incompatible` for all three BGB cases.
- To rerun one campaign mismatch, use `python .tools/check_link.py build/candidate/Yook-fr.gbc --mismatch duration` or change `duration` to `order`. Each builds its own English guest. On timeout, keep the output showing elapsed time, both process states and the last serial transfer in each direction.
- For browser tests, install Playwright with `python -m pip install playwright` and `python -m playwright install chromium`. Run `python tests/check_story_editor.py` or `python tests/check_fixture_editor.py` independently. Add `--rom` to the fixture test for cartridge coverage. Launch either editor with `--no-browser` for automation.
- To test existing ROMs, append `--rom-dir build/candidate` to `roms`, `bgb` or `all`. Keep each ROM beside its matching `.checks.json`, which supplies the hashes and linker symbols. The runner checks both ROM hashes and compares their shared `source_sha256` with the current build inputs before starting any tests.
- Rebuild after input changes. To test a historical pair deliberately, add `--historical-source SHA256` using the full source hash printed by the runner. Both ROMs must still match their sidecars and share that source hash. The clean-build comparison uses the current contents of paths listed by `git ls-files`, so it omits untracked sources.
- [build_roms.py](.tools/build_roms.py) checks ROM banks, linker sections, the cartridge checksum and a minimum 240-byte gap between static WRAM and the stack top. [rom_support.py](.tools/rom_support.py) requires 32 untouched bytes below the stack in tested paths. The probe begins at title initialization and cannot establish worst-case hardware usage.
- For manual testing with all 36 stars, `python .tools/build_roms.py --test-pair build/playtest` adds a French ROM and a copy of the [complete save](tests/saves/Yook.sav) in a new directory. This option requires the project campaign.

## Local releases

Use `python .tools/check.py release` when the task calls for updating the local release. It always builds a fresh pair, runs the full suite and stops on a failure or skip. It backs up matching saves under `build/save-backups/`, publishes the tested ROMs and their metadata to `build/rom/`, and writes `release.json` with the commit, working-tree status and hashes.

The release also refreshes `build/test-verifie/Yook-test.gbc`. It seeds `Yook-test.sav` only if missing. Keep existing saves intact. Report which checks ran and any failures or skips when handing off changes.
