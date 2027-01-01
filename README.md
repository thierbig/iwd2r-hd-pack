# HD pack for Icewind Dale II Resurrected

An HD art pack for [Icewind Dale II Resurrected](https://github.com/thierbig/iwd2r) (iwd2r), the source port of Icewind Dale II: upscaled maps, creatures, interface, portraits and movies, made with AI upscalers and hand-written rules, and checked in the running game. AI voices speak the lines the game leaves silent; you can leave them out.

[![The same moment in Targos: the original look on the left of the moving line, the HD pack on the right](pack/review/readme/compare.webp)](pack/review/readme/original-vs-hd.mp4?raw=true)

*The same moment in the game, the original look on the left of the line and the pack on the right. [Download the one-minute video](pack/review/readme/original-vs-hd.mp4?raw=true) (9 MB), or see the [pictures](#pictures) below.*

## Get it

**You don't have to download anything here.** [iwd2r](https://github.com/thierbig/iwd2r/releases/latest)'s launcher fetches the pack, checks it and keeps it up to date. It is about 17 GB on your disk. An update only fetches what changed.

## What is in it (1 January 2027)

| Art | State | Still to come |
|---|---|---|
| **Area maps** | All 105, for every area of the game, at 4x | |
| **Interface** | Panels, buttons, icons, item and spell pictures, stone borders, overview maps, at 4x | |
| **Portraits** | All 83 of your party, large and small, and 1,035 faces of the people you talk to (iwd2r 0.1.2 or newer) | |
| **Chapter films** | 7 new painted films that show what the narrator tells; the game's Settings can bring back the original's pictures (iwd2r 0.1.5 or newer) | |
| **Movies** | Intro, middle and end in 1080p widescreen, the credits in 1920x960 | |
| **Monsters** | 121 redrawn in HD | Nothing: three came out no better and stay smoothed |
| **People and armour** | All 106 sets redrawn in HD | |
| **AI voices** (untick them if you don't want them) | About 4,600 lines the original leaves silent, by smeagolheart; the original's recordings stay (iwd2r 0.1.4 or newer) | |
| **Spell effects** | | 299 glows, projectiles and explosions; only the ones that look better go in |
| **Lighting** | | Next: see the visual target below |

The plan is in iwd2r's [docs/hd-plan.md](https://github.com/thierbig/iwd2r/blob/main/docs/hd-plan.md).

## Pictures

All taken in the running game at 1440p: the original look on the left, the pack on the right.

![A drow camp in the Underdark, original and HD](pack/review/readme/drow-camp.jpg)
*A drow camp in the Underdark.*

![The crashed airship in the snow, original and HD](pack/review/readme/crashed-airship.jpg)
*The crashed airship.*

![The jungle of Chult, original and HD](pack/review/readme/chult.jpg)
*Chult.*

![Kuldahar, original and HD](pack/review/readme/kuldahar.jpg)
*Kuldahar.*

![The Targos docks, original and HD](pack/review/readme/targos-docks-before-after.jpg)
*The Targos docks.*

![A fight in Targos from afar and up close, original and HD](pack/review/readme/fight.webp)
*Goblins in Targos, from afar and up close.*

These pictures are older than most of the HD people and monsters; many of the figures in them are only smoothed.

## Helping

The [open issues](https://github.com/thierbig/iwd2r-hd-pack/issues) say what is wanted. Please comment on one before you start, so that nobody makes the same map twice. The tools and how to run them are in [pipeline/README.md](pipeline/README.md); upscaling needs your own copy of the game and a strong graphics card.

To see a pack you have built in the game, set `HD Pack` and `Creature Pack` in `icewind2.ini` as described in iwd2r's [docs/running.md](https://github.com/thierbig/iwd2r/blob/main/docs/running.md).

## What this is, and what it is not

- **A fan work.** The pack is derived from Icewind Dale II's art, which belongs to its rights holders. It is free, not for sale, and only useful with your own copy of the game.
- **Separate from iwd2r.** iwd2r is code only and contains no game art. This pack is a separate, optional download, which iwd2r's launcher fetches.
- **Optional, with a fallback.** iwd2r loads HD assets from the pack where they exist and uses the original art everywhere else.

## Visual target: Pillars of Eternity II

The bar is Pillars of Eternity II: Deadfire's look, not just a sharper original. So the pack is meant to become more than larger pixels:

- **Upscaled art**: interface, portraits, area maps, creatures and movies. This is the part in the pack now.
- **Depth and normal maps** for the area art and the sprites, from AI depth and normal estimation touched up by hand. They are what let iwd2r's lighting (torches, spells, day and night, shadows) reach the scene and the characters the way Deadfire's does.
- **Animated overlays** where scenery should move: water, foliage, fog.

Characters in this pack stay 2D, lit through their normal maps. A second pack with 3D models is an idea for later. The engine side is in iwd2r's [HD plan](https://github.com/thierbig/iwd2r/blob/main/docs/hd-plan.md#visual-target-pillars-of-eternity-ii).

## Layout

- `pipeline/`: the maintainers' tooling that produces the pack: extracting the original assets from a copy of the game, upscaling them, and rebuilding them in the formats the engine loads. Players never run it: they download the finished pack, and nothing is upscaled on their machine. The hard part is BAM handling: palettes, animation frames, shadows and colour-key transparency all have to survive the upscale.
- `pack/`: the finished portraits (`pack/portraits/`) and interface art (`pack/ui/`). The maps, creatures and films are too large for the repository; they are in the [releases](https://github.com/thierbig/iwd2r-hd-pack/releases), as signed bundles made for the launcher.
  `pack/review/` holds comparison sheets: any image made from the game's art goes under `pack/`, never under `pipeline/`.

## Prior art

Projects that already solved much of this for other Infinity Engine games. Study them before building anything; reuse code only after checking its licence.

- [PST:EE Forever](https://b5635.github.io/pst-ee-forever/compare.html): an HD mod for Planescape: Torment: Enhanced Edition. Its compare page shows vanilla next to the mod, including the effect pipeline and the raw sprite files frame by frame, which is the same BAM problem this pack faces.
- [BG2 HD Visual Project](https://bg2hd.gaurox.dev/): an unofficial HD mod for Baldur's Gate II: Enhanced Edition, with 4× maps, animated scenery and reworked sprites.
- [SeedVR](https://github.com/ByteDance-Seed/SeedVR) (7B): the open image and video restoration model the PST:EE Forever author settled on for upscaling. The maintainers run it on their own GPUs.

## Credits

- **[bartschneider](https://github.com/bartschneider)**: the Targos maps, the interface art, the portrait set, and much of the upscaling pipeline.
- **smeagolheart**: the AI voices, made with [Breeze TTS 2](https://huggingface.co/BreezeBlue/Breeze-TTS-2) by BreezeBlue (most from scratch, those of characters who already speak in the original after their own recordings); the 1,035 portraits of the people you talk to, the widescreen movies and the first 16:9 chapter screens ([#3](https://github.com/thierbig/iwd2r-hd-pack/issues/3)).
- **[b5635](https://github.com/b5635/pst-ee-forever-assets)**, author of PST:EE Forever: 18 of the HD monsters.
- **Beamdog**: 59 portraits, from Icewind Dale: Enhanced Edition. **Justin Sweet**: the original paintings behind others. Each portrait's source is in [pack/portraits/manifest.json](pack/portraits/manifest.json).

## Licence

The pipeline code in `pipeline/` is MIT-licensed (see `LICENSE`). The art in `pack/` is derived from the game's own art and is offered as a fan work only; it carries no licence beyond that. The voices come under the Breeze TTS 2 Research and Non-Commercial License: not for sale, and not for imitating a real person.
