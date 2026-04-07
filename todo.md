# Doom Monster Factory — TODO

## Architecture

```
MonsterFactoryFlow (Flow — state + sequencing)
├── @start        take_description
├── @listen       generate_concept     → ConceptAgent (no tools)
├── @listen       write_zscript        → ZScriptAgent (no tools)
├── @listen       generate_art         → ArtAgent (image tools)
├── @listen       assemble_package     → AssemblyAgent (file tools)
└── @listen       create_pk3           → AssemblyAgent (pk3 tool)
```

- **Flow** manages state and step sequencing
- **Agents** do the reasoning within each step, called via `Agent.kickoff()`
- **Tools** are the actual execution (OpenAI image API, file ops, zipping)
- No Crew class, no YAML config files

---

## Phase 1: Project Cleanup

- [ ] **1.1** Delete `src/doom_monster_factory/crews/` entirely
- [ ] **1.2** Update `pyproject.toml` entry points to invoke `MonsterFactoryFlow`
- [ ] **1.3** Clear out `src/doom_monster_factory/tools/custom_tool.py` (replace with real tools)

---

## Phase 2: Flow State & Main Flow (`main.py`)

- [ ] **2.1** Define `MonsterState` Pydantic model:
  ```python
  class MonsterState(BaseModel):
      description: str = ""          # raw user input
      monster_name: str = ""         # CamelCase class name e.g. "CrimsonStalker"
      monster_slug: str = ""         # snake_case folder name e.g. "crimson_stalker"
      sprite_prefix: str = ""        # 4-letter sprite prefix e.g. "CRST"
      projectile_prefix: str = ""    # 4-letter projectile prefix e.g. "CRSF"
      has_projectile: bool = True
      stats: dict = {}               # health, speed, damage, pain_chance, etc.
      art_prompt: str = ""           # refined DALL-E prompt from concept agent
      zscript_code: str = ""         # full ZScript actor definition(s)
      sndinfo_content: str = ""      # SNDINFO file content
      zscript_include: str = ""      # ZSCRIPT include file content
      base_sprite_path: str = ""     # local path to generated base sprite
      sprite_paths: dict = {}        # {"spawn": path, "pain": path, "death1": path, ...}
      output_dir: str = ""           # assembled monster folder path
      pk3_path: str = ""             # final .pk3 output path
  ```

- [ ] **2.2** Implement `MonsterFactoryFlow(Flow[MonsterState])` with steps:
  1. `@start() take_description` — set `self.state.description` from flow inputs
  2. `@listen(take_description) generate_concept` — call `ConceptAgent`, parse JSON into state
  3. `@listen(generate_concept) write_zscript` — call `ZScriptAgent`, store raw ZScript in state
  4. `@listen(write_zscript) generate_art` — call `ArtAgent`, store sprite paths in state
  5. `@listen(generate_art) assemble_package` — call `AssemblyAgent`, store output_dir in state
  6. `@listen(assemble_package) create_pk3` — call `AssemblyAgent` (pk3 tool), store pk3_path, print result

---

## Phase 3: Agents (`src/doom_monster_factory/agents.py`)

Define all agents in one module, instantiated fresh per flow run.

---

### Agent 1: ConceptAgent
- [ ] **3.1** No tools — pure reasoning
- Role: Doom Monster Designer
- Goal: Translate a freeform monster description into a complete, structured design spec
- Backstory: Veteran Doom modder, expert in classic FPS enemy design and GZDoom modding
- Task: Given `{description}`, produce a JSON object with:
  `monster_name`, `monster_slug`, `sprite_prefix` (4 uppercase unique letters),
  `projectile_prefix` (4 uppercase unique letters), `has_projectile` (bool),
  `stats` (health/speed/damage/pain_chance), `art_prompt` (DALL-E optimized string),
  `sndinfo_content` (full SNDINFO file text), `zscript_include` (full ZSCRIPT file text)
- Output: raw JSON only, no markdown fences

---

### Agent 2: ZScriptAgent
- [ ] **3.2** No tools — pure reasoning
- Role: GZDoom ZScript Developer
- Goal: Write complete, valid ZScript actor class definitions for new GZDoom monsters
- Backstory: Expert in GZDoom's ZScript language; writes clean working actor code
  modeled on canonical Doom enemy patterns
- Task: Given the monster design spec (passed as input), write the full ZScript actor
  class(es) — monster class and optional projectile class
- Output: raw ZScript only, no markdown fences, no explanation

---

### Agent 3: ArtAgent
- [ ] **3.3** Tools: `GenerateBaseSpriteImageTool`, `GenerateSpriteVariationTool`
- Role: Doom Sprite Art Director
- Goal: Generate all sprite frames for a new Doom monster using AI image generation
- Backstory: Pixel artist and art director specializing in classic FPS game sprites
- Task: Given `art_prompt`, `monster_slug`, `sprite_prefix`, `projectile_prefix`,
  `has_projectile` — generate the base sprite then all variation frames.
  Return a JSON object mapping frame names to file paths:
  `{"spawn": path, "pain": path, "death1": path, "death2": path, "projectile": path}`

---

### Agent 4: AssemblyAgent
- [ ] **3.4** Tools: `CopyMonsterTemplateTool`, `WriteMonsterFilesTool`, `PackageMonsterPK3Tool`
- Role: Doom Mod Assembler
- Goal: Assemble generated assets into a valid GZDoom mod package
- Backstory: Doom modding veteran who knows exactly how PK3 files must be structured
  for GZDoom to load them correctly
- Task (assemble): Given all state fields, copy the template, write ZScript/SNDINFO/sprites
- Task (package): Given `output_dir` and `monster_name`, create the `.pk3` file

---

## Phase 4: Custom Tools (`src/doom_monster_factory/tools/`)

---

### Tool 1: `GenerateBaseSpriteImageTool`
**File:** `tools/generate_base_sprite_tool.py`

- [ ] **4.1** Implement
  - **Input:** `monster_description: str`, `art_prompt: str`, `monster_slug: str`
  - Calls `openai.images.generate()` with **DALL-E 3**
  - Prompt suffix: *doom video game sprite, pixel art, single monster, facing forward,
    transparent background, clean silhouette, game-ready sprite*
  - Response format: `b64_json` (avoids URL expiry)
  - Saves PNG to `monsters/[slug]/sprites_raw/base.png`
  - Returns: absolute file path

---

### Tool 2: `GenerateSpriteVariationTool`
**File:** `tools/generate_sprite_variation_tool.py`

- [ ] **4.2** Implement
  - **Input:** `base_image_path: str`, `variation_type: str`, `monster_slug: str`
    (`variation_type` is one of: `"spawn"`, `"pain"`, `"death1"`, `"death2"`, `"projectile"`)
  - Calls `openai.images.create_variation()` — **DALL-E 2 only**
    (DALL-E 3 does not support the variations API)
  - Preprocesses with Pillow: ensure square RGBA PNG < 4 MB
  - Saves to `monsters/[slug]/sprites_raw/[variation_type].png`
  - Returns: absolute file path

---

### Tool 3: `CopyMonsterTemplateTool`
**File:** `tools/copy_monster_template_tool.py`

- [ ] **4.3** Implement
  - **Input:** `monster_slug: str`, `sprite_prefix: str`, `projectile_prefix: str`
  - Copies `monster_template/` → `monsters/[monster_slug]/`
  - Renames `sprites/MYDR/` → `sprites/[sprite_prefix]/`
  - Renames `sprites/DRFG/` → `sprites/[projectile_prefix]/`
  - Renames `actors/black_dragon.zs` → `actors/[monster_slug].zs`
  - Returns: absolute path to new monster directory

---

### Tool 4: `WriteMonsterFilesTool`
**File:** `tools/write_monster_files_tool.py`

- [ ] **4.4** Implement
  - **Input:** `monster_dir: str`, `monster_slug: str`, `sprite_prefix: str`,
    `projectile_prefix: str`, `zscript_code: str`, `sndinfo_content: str`,
    `zscript_include: str`, `sprite_paths: dict`
  - Writes `actors/[monster_slug].zs` with ZScript code
  - Writes `ZSCRIPT` include file
  - Writes `SNDINFO`
  - Copies each sprite from `sprite_paths` into `sprites/[PREFIX]/`:
    - Pillow: resize to 256×256, convert to RGBA PNG
    - Frame name mapping: spawn→A0, pain→B0, death1→C0, death2→D0, projectile→A0 (projectile prefix)
  - Returns: list of written files

---

### Tool 5: `PackageMonsterPK3Tool`
**File:** `tools/package_pk3_tool.py`

- [ ] **4.5** Implement
  - **Input:** `monster_dir: str`, `monster_name: str`
  - Zips contents of `monster_dir` with files at zip root (not inside a subfolder)
  - Excludes `sprites_raw/` temp directory
  - Saves to `monsters.pk3/[monster_name].pk3`
  - Returns: absolute path to `.pk3` file
  - **Critical:** GZDoom reads ZSCRIPT, SNDINFO, sprites/ from zip root — a wrapping
    subfolder will silently break the mod

---

## Phase 5: Dependencies

- [ ] **5.1** Update `pyproject.toml`:
  ```toml
  dependencies = [
      "crewai[tools]==1.8.0",
      "openai>=1.0.0",      # images API (may already be transitive dep of crewai)
      "pillow>=10.0.0",     # image resize / RGBA conversion
  ]
  ```
- [ ] **5.2** Confirm `OPENAI_API_KEY` is set in `.env`

---

## Sprite Naming Reference

For `CrimsonStalker`, prefix `CRST`, projectile prefix `CRSF`:

```
sprites/
├── CRST/
│   ├── CRSTA0.png   ← spawn/see frame
│   ├── CRSTB0.png   ← pain frame
│   ├── CRSTC0.png   ← death frame 1
│   └── CRSTD0.png   ← death frame 2
└── CRSF/
    └── CRSFA0.png   ← projectile frame
```

## Known Issues (confirmed in testing)

### ~~Bug 1: Wrong kill message ("Player was burned by a serpentipede")~~ FIXED
- Added `Obituary "%o was killed by a [MonsterName]."` to the `write_zscript` prompt

### ~~Bug 2: Sprite background not transparent~~ FIXED
- PIL flood-fill chromakey in `_resize_and_save()` removes near-white background from corners before resize

### ~~Bug 3: Monster moves too fast~~ FIXED
- Default speed changed to 6; speed guidance added to concept prompt (large/heavy=4–6, fast/small=8–12)

### ~~Bug 4: Monster only halfway out of ground~~ FIXED (via Bug 2)
- Transparency fix removes the white padding that was making sprites appear huge/low

### ~~Bug 5: SNDINFO format incorrect~~ FIXED
- Concept prompt now specifies path-mapping format and shows the exact template to follow

---

## Known Limitations

| Item | Note |
|------|------|
| Sounds | Dragon WAV files reused as placeholders. Custom sound gen is out of scope. |
| Sprite angles | Single-angle (A0) sprites only. Doom supports 8-direction rotation but the template uses single-angle. |
| PK3 root | Files must be at zip root. A subfolder wrapping everything will silently break the mod in GZDoom. |
| Sprite prefix uniqueness | Must not collide with vanilla Doom prefixes. Concept agent is instructed to avoid known vanilla prefixes. |

---

## Implementation Order

1. Phase 1 — clean up template noise
2. Phase 5 — add dependencies
3. Phase 4 — implement and smoke-test each tool independently
4. Phase 3 — define agents
5. Phase 2 — wire flow
6. End-to-end test: `crewai run` with a sample monster description
