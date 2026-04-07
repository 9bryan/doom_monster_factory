# Doom Monster Factory

An AI-powered GZDoom mod generator that creates custom Doom monsters end-to-end — from a text description to a playable `.pk3` file.

Uses [CrewAI](https://crewai.com) (Flow orchestration) and the OpenAI API to design, write, and illustrate a complete GZDoom monster mod automatically.

![Example generated monster in GZDoom](screenshot.jpeg)

## What it does

1. **Designs the monster** — LLM generates stats, sprite prefixes, ZScript actor code, and DALL-E art prompts
2. **Generates sprites** — OpenAI image API creates a 2×3 sprite sheet; frames are sliced, background-removed, and saved as PNGs
3. **Assembles the mod** — Copies the base template, injects ZScript/SNDINFO/sprites into the correct directory structure
4. **Packages a `.pk3`** — Zips everything into a GZDoom-loadable mod file

## Requirements

- Python 3.10–3.13
- [uv](https://docs.astral.sh/uv/)
- OpenAI API key (GPT for text, image API for sprites)
- [GZDoom](https://zdoom.org/downloads) to play the result

## Setup

```bash
pip install uv
uv sync
```

Create a `.env` file in the project root:

```
OPENAI_API_KEY=sk-...
MONSTER_DESCRIPTION=a giant spider demon with acid spit
IMAGE_MODEL=gpt-image-1
```

`IMAGE_MODEL` can be `gpt-image-1` (default, better quality) or `dall-e-3`.

## Usage

```bash
uv run kickoff
```

Or via crewAI CLI:

```bash
crewai run
```

Output appears in:
- `monsters/<monster_slug>/` — assembled mod directory
- `monsters.pk3/<MonsterName>.pk3` — loadable GZDoom mod

Load in GZDoom:

```bash
gzdoom -file monsters.pk3/MonsterName.pk3
```

Summon in-game with the console: `summon MonsterName`

## Pipeline

```
take_description → generate_concept → write_zscript → generate_sprites
                                                              ↓
                    create_pk3 ← write_files ← copy_template
```

| Step | What happens |
|------|-------------|
| `generate_concept` | LLM designs monster stats, unique sprite prefixes, SNDINFO, and a DALL-E-safe art prompt |
| `write_zscript` | LLM writes the full ZScript actor class (monster + optional projectile) |
| `generate_sprites` | OpenAI generates a 2×3 sprite sheet (walk A/B, pain, death 1/2, projectile); frames are sliced and background-removed |
| `copy_template` | Copies `monster_template/` to `monsters/<slug>/` with renamed sprite dirs and actor file |
| `write_files` | Injects ZScript, SNDINFO, and sprite PNGs into the mod directory structure |
| `create_pk3` | Zips everything (excluding `sprites_raw/`) into a GZDoom-compatible `.pk3` |

## Project structure

```
src/doom_monster_factory/
├── main.py          # MonsterFactoryFlow (CrewAI Flow + MonsterState)
├── agents.py        # Agent definitions (concept, zscript, sprite sheet)
└── tools/
    ├── generate_sprite_sheet_tool.py  # OpenAI image gen, slicing, background removal
    ├── copy_monster_template_tool.py  # Mod directory setup
    ├── write_monster_files_tool.py    # ZScript/SNDINFO/sprite injection
    └── package_pk3_tool.py            # PK3 zip packaging
monster_template/    # Base GZDoom mod structure (Black Dragon template)
monsters/            # Generated monster output (gitignored)
monsters.pk3/        # Generated .pk3 files (gitignored)
```

## Notes

- **Sounds** — Dragon WAV files from the template are reused as placeholders for all generated monsters
- **Sprite angles** — Single-angle (`A0`) sprites only; Doom supports 8-direction rotation but this tool generates front-facing frames only
- **Sprite prefix uniqueness** — The concept agent is instructed to avoid vanilla Doom prefixes (TROO, SARG, BOSS, etc.)
- **PK3 structure** — Files must be at the zip root; a wrapping subfolder will silently break the mod in GZDoom
