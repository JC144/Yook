# Yook

Yook is an Overcooked-like game for the **Game Boy Color**. 

Grill burgers, press paninis and ladle out tomato soup before it burns. Your goal is to serve every order before the clock runs out.

Run the kitchen solo or share it with a friend over a Link Cable. The game comes in English and French, with 12 levels, six recipes and a kitchen editor built into the cartridge.

![Two chefs above the Yook title](docs/screenshots/title.png)
![A chef taking a burger to the serving hatch](docs/screenshots/fast-food.png)
![Two chefs sharing the Food Truck kitchen](docs/screenshots/link.png)
![Selecting a chopping board in the kitchen editor](docs/screenshots/editor.png)

## Table of content
1. [Get the game](#get-the-game)
2. [Instructions](#instructions)
3. [Build the game](#build-the-game) 
4. [Play together](#play-together) 
5. [Make a kitchen](#make-a-kitchen) 
6. [Publish the website](#publish-the-website)
7. [License and contributions](#license-and-contributions)

Open `docs/index.html` in a browser to read the illustrated booklet offline in English or French. Choose **Print** for individual pages or a foldable booklet.

## Get the game
[Latest release: 2026-12-15 v1.0.1](https://github.com/JC144/Yook/releases/tag/v1.0.1)
* English version: Yook-en.gbc
* French version: Yook-fr.gbc

Open `Yook-en.gbc` or `Yook-fr.gbc` in a Game Boy Color emulator such as BGB. If you to want to [build the ROMs](#build-the-game) follow the guide.

## Instructions

Open the [Yook website](https://jc.vasselon.com/Yook/) and choose **Game manual** for the illustrated English or French booklet.

Press **START** and choose **STORY → FAST-FOOD → LEVEL 1**. Use **← / →** to browse, **A** to confirm and **B** to go back.

Your first order is a burger. Put a patty on the grill. While it cooks, put a bun on the burger counter and chop a tomato. Add the tomato and the cooked patty to the bun, then take the burger to the serving hatch.

| Button | In the kitchen |
| --- | --- |
| D-pad | Move or turn to face a station |
| A | Pick up, put down, serve or throw away an item |
| Hold B | Chop or mix with empty hands |
| START | Pause or resume |
| SELECT | Open the recipe book. Cooking and the timer pause while you read. |

**You can serve either order on screen.** If the panini is ready while the waffle is still cooking, serve it first. You can also put a finished dish on a shelf to free up your hands.

<details>
<summary>All six recipes</summary>

| Dish | What to do |
| --- | --- |
| Burger | Grill a patty for 6 seconds. Put a bun on the burger counter, then add the cooked patty and chopped tomato. |
| Lettuce salad | Put a plate on the salad counter. Add chopped tomato and raw lettuce. |
| Hot panini | Leave a panini in the press for 4 seconds. |
| Waffle | Empty a packet into the mixing bowl. Hold **B** to mix, then cook the batter in the waffle iron for 6 seconds. |
| Garden salad | Put a plate on the salad counter. Add chopped tomato and chopped cucumber. |
| Tomato soup | Cook chopped tomato in the pot for 8 seconds, then bring an empty bowl to the pot. When you hear crackling, you have 3 seconds before the soup burns. |

</details>

Finish all three shifts at each restaurant to unlock the next one. You'll go from **Fast-Food** to the **Food Truck**, then the **Lighthouse** and **Market Hall**. Faster finishes earn up to three stars per level. The game saves your best rating automatically.

The theme, *Deux tabliers*, speeds up in the last ten seconds. **SETTINGS → MUSIC** toggles the music while keeping sound effects on.

To start over, choose **SETTINGS → ERASE** and confirm. This clears Story stars and preserves your music setting, custom kitchens and their records.

## Play together

Both players need ROMs built from the same campaign and game version. One player can use English while the other uses French.

1. In BGB, open two instances. Choose **Link → Listen** in one and **Link → Connect** in the other.
2. The red chef chooses **MULTI → HOST**, then a restaurant and level.
3. The blue chef chooses **MULTI → JOIN**. Play begins when both chefs are ready.

All 12 levels are available immediately. Each chef can carry one item. You share the stations, orders and timer, so one chef can start a panini and the other can serve it. Pausing or reading recipes stops the clock for both players.

At the results screen, press **A** to replay or **B** to leave. Co-op results leave solo stars unchanged.

If you see **WAITING FOR LINK**, reconnect the same two instances or press **B** to leave. **MISMATCH** means you should reopen a matching pair of ROMs.

## Make a kitchen

### On the cartridge

Choose **EDITOR → NEW KITCHEN**. Start from an empty layout or a restaurant template. The cartridge saves up to eight kitchens as you edit.

1. In **LAYOUT**, press **SELECT** to open the tools. Choose one with **A**, then press **A** on the grid to place it. Use **FLOOR** to clear a tile.
2. Pick recipes, queue up to eight orders and set the timer and star targets.
3. Press **START** on the layout to test the kitchen. If a station is missing or blocked, press **A** to return to the problem.
4. Choose **PUBLISH** to play for stars under **STORY → MY DINERS**.

Use **DUPLICATE** before changing a published kitchen if you want to keep its record. Changing the layout, recipes, orders or timing returns it to draft and clears its stars.

<details>
<summary>Editor shortcuts</summary>

| Screen | Controls |
| --- | --- |
| Layout tools | Use **← / →** to change pages. Press **START** to change the decor or **SELECT** to undo the last placement. |
| Recipes | Press **SELECT** to see which stations a recipe needs. Remove its orders before disabling it. |
| Orders | Press **A** to choose a dish, **← / →** to move an order or **SELECT** to remove it. |
| Timer / Stars | Adjust the clock and star targets in five-second steps, from 5 seconds to 4 minutes 10 seconds. |
| Name | Use **← / →** to move and **↑ / ↓** to change a character. Press **A** to save up to 12 characters. |

</details>

### In a browser

Choose **Story editor** on the [Yook website](https://jc.vasselon.com/Yook/). To edit a local checkout, run this command from the repository root with Python 3.9 or newer.

```sh
python .tools/story_editor.py
```

Choose a level, paint the 10 × 7 grid and set the orders and time limits. Drafts live in your browser. **Export JSON** downloads the whole campaign. **Import JSON** opens it again.

<details>
<summary>Recover a draft or try a custom campaign</summary>

- If you see **Separate copy saved**, choose **Open latest draft**. Find your version under **Separate copies** and select **Back up draft and restore copy**.
- If the project changed, choose **Keep draft** or **Back up draft and load project**. **Restore backed-up draft** brings back the previous draft.
- If local storage is unavailable, export before closing the tab.

With the [build tools](#build-the-game) installed, try your export in both languages without changing the project's campaign. Replace the example path with your downloaded file.

```sh
python .tools/build_roms.py --story "path/to/story.json" --output build/custom
```

To make it the default campaign, replace [story-editor/story.json](story-editor/story.json) with the export and rebuild.

</details>

For pixel art, open **Sprite editor** and edit the [appliances and supplies](story-editor/kitchen-asset-board.png) in both views. On the website, **Export JSON** downloads `fixture-overrides.json`. Export before leaving and use **Import JSON** to continue later. To use the drawings in a build, place the file in `story-editor/` after backing up any local overrides.

To save directly to the project, run `python .tools/story_editor.py --sprites` with Pillow installed. **Save to project** writes to [fixture-overrides.json](story-editor/fixture-overrides.json). Rebuild to see the changes in the game.

## Build the game

The repository contains the [GB Studio project](Yook.gbsproj). ROMs are built locally and stay out of Git.

1. Install Python 3.9 or newer, Node.js and the [GB Studio 4.3.2 CLI](https://github.com/chrismaltby/gb-studio/tree/v4.3.2#gb-studio-cli). Make `gb-studio-cli` available on your `PATH` or build the CLI in `.tools/gb-studio-cli/`.
2. From the repository root, install the Python dependencies and build both languages.

```sh
python -m pip install Pillow pyboy==2.7.0 numpy
python .tools/build_roms.py
```

Open `build/candidate/Yook-en.gbc` for English or `build/candidate/Yook-fr.gbc` for French. If you've run the [full release checks](AGENTS.md#local-releases), the verified pair is in `build/rom/`.

If an update stops midway, close any emulator using those files and leave `.yook-pending` in place. The next build or release restores the previous set before starting. To recover without rebuilding, run `python .tools/rom_install.py build/candidate` or `python .tools/rom_install.py build/rom`. For a custom build, use its `--output` directory. Release recovery includes the test cartridge in `build/test-verifie/`. Recovery leaves saves and backups untouched.

If the CLI is installed elsewhere, use `python .tools/build_roms.py --cli "path/to/gb-studio-cli.js"`. You can also open [Yook.gbsproj](Yook.gbsproj) in **GB Studio 4.3.2** to explore the scenes and export the French version.

See [AGENTS.md](AGENTS.md) for a guide to the code, asset generation, tests and local releases.

## Publish the website

Under **Settings → Pages → Build and deployment**, set [Source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) to **GitHub Actions**. The [Yook Pages workflow](.github/workflows/pages.yml) assembles and publishes the site on a push to `main`. You can also run it from **Actions → Yook Pages → Run workflow** on `main`. Game builds and tests run locally.

The site includes the home page, the booklet at `docs/` and both editors under `story-editor/`. It works at the domain root or under a project path such as `/Yook/`. Only the generated site is published. Visitors need no local server or build tools.

To preview the same files locally, run these commands from the repository root and open [localhost:8000](http://localhost:8000/).

```sh
python -m pip install Pillow
python site/build.py --output build/site
python -m http.server 8000 --bind 127.0.0.1 --directory build/site
```

Use a new or empty output directory for each build. With [Playwright and Chromium installed](AGENTS.md#build-and-verification), run `python tests/check_site.py` to test a fresh build under `/Yook/`.

## License and contributions

Copyright © 2026 JC144 and Yook contributors.

Yook's original code is available under the [PolyForm Noncommercial License 1.0.0](LICENSE.md). You can use, modify and share the code for noncommercial purposes. When sharing it, include the license or its [official URL](https://polyformproject.org/licenses/noncommercial/1.0.0) and any required notices. Commercial uses outside the license, such as selling cartridges containing Yook's code, require separate permission from the rights holders.

The license covers the game code, GB Studio scripts, editors, tools and tests. It grants no rights to the artwork, music, level designs, text or other non-code assets. [Third-party components](THIRD_PARTY_NOTICES.md) keep their own licenses.

**Code contributions are welcome.** Fork the repository, make your changes and open a pull request describing what you changed and how you tested it. You keep your copyright and license your original code contributions under the same PolyForm terms.
