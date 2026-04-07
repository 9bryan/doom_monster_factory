import json

from crewai import Crew, Process, Task
from crewai.flow.flow import Flow, listen, start
from pydantic import BaseModel

from .agents import make_concept_agent, make_sprite_sheet_agent, make_zscript_agent
from .tools import CopyMonsterTemplateTool, PackageMonsterPK3Tool, WriteMonsterFilesTool, slice_sprite_sheet, validate_sprite_sheet

SNDINFO_CONTENT = (
    "dragon/sight   sounds/dragon/sight.wav\n"
    "dragon/attack  sounds/dragon/attack.wav\n"
    "dragon/pain    sounds/dragon/pain.wav\n"
    "dragon/death   sounds/dragon/death.wav\n"
    "dragon/fire    sounds/dragon/fire.wav\n"
    "dragon/explode sounds/dragon/explode.wav"
)


class MonsterState(BaseModel):
    description: str = ""
    monster_name: str = ""          # CamelCase class name e.g. "CrimsonStalker"
    monster_slug: str = ""          # snake_case folder name e.g. "crimson_stalker"
    sprite_prefix: str = ""         # 4-letter uppercase prefix e.g. "CRST"
    projectile_prefix: str = ""     # 4-letter uppercase prefix e.g. "CRSF"
    has_projectile: bool = True
    stats: dict = {}
    art_prompt: str = ""
    projectile_art_prompt: str = ""
    zscript_code: str = ""
    sndinfo_content: str = ""
    zscript_include: str = ""
    sprite_paths: dict = {}         # {"walk_a": path, "walk_b": path, ...}
    output_dir: str = ""
    pk3_path: str = ""


class MonsterFactoryFlow(Flow[MonsterState]):

    @start()
    def take_description(self):
        print(f"\n=== Monster Factory: generating '{self.state.description}' ===\n")

    @listen(take_description)
    def generate_concept(self):
        print("--- Step 1: Generating monster concept ---")
        agent = make_concept_agent()
        result = agent.kickoff(
            f"""
Design a Doom monster based on this description: {self.state.description}

Return ONLY a valid JSON object (no markdown, no explanation) with these exact fields:
{{
  "monster_name": "CamelCaseClassName",
  "monster_slug": "snake_case_folder_name",
  "sprite_prefix": "FOUR",
  "projectile_prefix": "FOUR",
  "has_projectile": true,
  "stats": {{
    "health": 150,
    "speed": 6,
    "pain_chance": 64,
    "radius": 24,
    "height": 56,
    "melee_damage_min": 6,
    "melee_damage_max": 14,
    "projectile_speed": 20,
    "projectile_damage": 8
  }},
  "art_prompt": "DALL-E safe prompt describing the creature's visual appearance in the style of a classic Doom enemy — dark, gritty, menacing. Focus on body shape, muted earthy colors, rough textures, and exaggerated fearsome features. Use words like 'creature', 'fantasy being', not 'monster', 'demon', or 'enemy'.",
  "projectile_art_prompt": "DALL-E safe prompt describing only what the projectile object looks like as a small centered sprite — e.g. 'a spinning pickle', 'a glowing blue crystal shard', 'a flaming rock'. No creature, no background.",
  "sndinfo_content": "dragon/sight   sounds/dragon/sight.wav\ndragon/attack  sounds/dragon/attack.wav\ndragon/pain    sounds/dragon/pain.wav\ndragon/death   sounds/dragon/death.wav\ndragon/fire    sounds/dragon/fire.wav\ndragon/explode sounds/dragon/explode.wav",
  "zscript_include": "full ZSCRIPT include file text pointing to the new actor file"
}}

Rules:
- sprite_prefix and projectile_prefix must be exactly 4 uppercase letters
- sprite_prefix and projectile_prefix MUST be different from each other
- Do NOT use any vanilla Doom sprite prefixes (TROO, SARG, BOSS, SKUL, PAIN, etc.)
- monster_slug must be lowercase with underscores only
- speed: large/heavy creatures use 4–6; average creatures use 6–8; fast/small creatures use 8–12
- sndinfo_content must use path-mapping format only (NOT alias format). Correct format:
    dragon/sight   sounds/dragon/sight.wav
    dragon/attack  sounds/dragon/attack.wav
    dragon/pain    sounds/dragon/pain.wav
    dragon/death   sounds/dragon/death.wav
    dragon/fire    sounds/dragon/fire.wav
    dragon/explode sounds/dragon/explode.wav
- zscript_include must be: version "4.14" followed by #include "actors/<monster_slug>.zs"
"""
        )
        data = json.loads(result.raw.strip())
        self.state.monster_name = data["monster_name"]
        self.state.monster_slug = data["monster_slug"]
        self.state.sprite_prefix = data["sprite_prefix"]
        self.state.projectile_prefix = data["projectile_prefix"]
        self.state.has_projectile = data.get("has_projectile", True)
        self.state.stats = data.get("stats", {})
        self.state.art_prompt = data["art_prompt"]
        self.state.projectile_art_prompt = data.get("projectile_art_prompt", "a small glowing energy orb")
        self.state.sndinfo_content = SNDINFO_CONTENT
        self.state.zscript_include = data["zscript_include"]
        print(f"    Monster: {self.state.monster_name} | Prefix: {self.state.sprite_prefix}")

    @listen(generate_concept)
    def write_zscript(self):
        print("--- Step 2: Writing ZScript actor code ---")
        agent = make_zscript_agent()
        stats = self.state.stats
        result = agent.kickoff(
            f"""
Write the complete ZScript actor definition for a GZDoom monster with these specs:

Class name: {self.state.monster_name}
Sprite prefix: {self.state.sprite_prefix}
Projectile sprite prefix: {self.state.projectile_prefix}
Has projectile attack: {self.state.has_projectile}

Stats:
- Health: {stats.get("health", 100)}
- Speed: {stats.get("speed", 8)}
- PainChance: {stats.get("pain_chance", 64)}
- Radius: {stats.get("radius", 24)}
- Height: {stats.get("height", 56)}
- Melee damage: {stats.get("melee_damage_min", 4)} to {stats.get("melee_damage_max", 10)}
- Projectile speed: {stats.get("projectile_speed", 20)}
- Projectile damage: {stats.get("projectile_damage", 8)}

Sound paths (reuse dragon/ paths from the template):
Monster Default block:
- SeeSound: "dragon/sight"
- AttackSound: "dragon/attack"
- PainSound: "dragon/pain"
- DeathSound: "dragon/death"
Projectile class Default block:
- SeeSound: "dragon/fire"
- DeathSound: "dragon/explode"

Sprite frames available:
- {self.state.sprite_prefix} A = walk cycle frame 1
- {self.state.sprite_prefix} B = walk cycle frame 2
- {self.state.sprite_prefix} C = pain frame
- {self.state.sprite_prefix} D = death frame 1
- {self.state.sprite_prefix} E = death frame 2
- {self.state.projectile_prefix} A = projectile frame

The See state MUST animate through both walk frames:
    See:
        {self.state.sprite_prefix} A 4 A_Chase;
        {self.state.sprite_prefix} B 4 A_Chase;
        Loop;

Output ONLY raw ZScript code. No markdown fences, no explanation.
Include the monster class and, if has_projectile is true, the projectile class.
Follow the same structure as the BlackDragon/DragonFire template exactly.
The Default block MUST include:
  Obituary "%o was killed by a {self.state.monster_name}."
  Scale {stats.get("height", 56) / 256.0:.3f};
Do NOT include RenderStyle — it is unnecessary and causes errors if unquoted.
A_SpawnProjectile takes at most 5 parameters: (classname, zheight, xofs, angle, flags). Do NOT pass a sound string to it.
"""
        )
        self.state.zscript_code = result.raw.strip()

    @listen(write_zscript)
    def generate_sprites(self):
        print("--- Step 3: Generating sprite sheet ---")
        try:
            projectile_art_prompt = self.state.projectile_art_prompt if self.state.has_projectile else ""
            agent = make_sprite_sheet_agent()
            task = Task(
                description=(
                    f"Generate the sprite sheet for the {self.state.monster_name} monster.\n\n"
                    f"Call the Generate Sprite Sheet tool with these exact inputs:\n"
                    f"  art_prompt: \"{self.state.art_prompt}\"\n"
                    f"  projectile_art_prompt: \"{projectile_art_prompt}\"\n"
                    f"  monster_slug: \"{self.state.monster_slug}\"\n\n"
                    f"Return only the absolute file path to the saved sprite sheet image."
                ),
                expected_output="The absolute file path to the saved sprite sheet PNG image.",
                agent=agent,
                guardrail=validate_sprite_sheet,
                guardrail_max_retries=3,
            )
            crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
            result = crew.kickoff()
            sheet_path = result.raw.strip().splitlines()[-1].strip()
            self.state.sprite_paths = slice_sprite_sheet(sheet_path, self.state.monster_slug)
            if not self.state.has_projectile:
                self.state.sprite_paths.pop("projectile", None)
        except Exception as e:
            import traceback
            print(f"    [ERROR] generate_sprites failed: {e}")
            traceback.print_exc()
            raise

    @listen(generate_sprites)
    def copy_template(self):
        print("--- Step 4a: Copying monster template ---")
        try:
            self.state.output_dir = CopyMonsterTemplateTool()._run(
                monster_slug=self.state.monster_slug,
                sprite_prefix=self.state.sprite_prefix,
                projectile_prefix=self.state.projectile_prefix,
            )
            print(f"    Template copied to: {self.state.output_dir}")
        except Exception as e:
            import traceback
            print(f"    [ERROR] copy_template failed: {e}")
            traceback.print_exc()
            raise

    @listen(copy_template)
    def write_files(self):
        # Called directly — agent prompts can't reliably embed multi-line
        # ZScript code (contains quotes and newlines) for tool dispatch.
        print("--- Step 4b: Writing monster files ---")
        try:
            result = WriteMonsterFilesTool()._run(
                monster_dir=self.state.output_dir,
                monster_slug=self.state.monster_slug,
                sprite_prefix=self.state.sprite_prefix,
                projectile_prefix=self.state.projectile_prefix,
                zscript_code=self.state.zscript_code,
                sndinfo_content=self.state.sndinfo_content,
                zscript_include=self.state.zscript_include,
                sprite_paths=self.state.sprite_paths,
            )
            print(f"    {result}")
        except Exception as e:
            import traceback
            print(f"    [ERROR] write_files failed: {e}")
            traceback.print_exc()
            raise

    @listen(write_files)
    def create_pk3(self):
        print("--- Step 5: Packaging .pk3 ---")
        try:
            self.state.pk3_path = PackageMonsterPK3Tool()._run(
                monster_dir=self.state.output_dir,
                monster_name=self.state.monster_name,
            )
        except Exception as e:
            import traceback
            print(f"    [ERROR] create_pk3 failed: {e}")
            traceback.print_exc()
            raise

        print(f"\n=== Done! ===")
        print(f"Monster: {self.state.monster_name}")
        print(f"PK3:     {self.state.pk3_path}")
        print(f"Load with: gzdoom -file {self.state.pk3_path}")
        print(f"Summon in-game: summon {self.state.monster_name}")


def kickoff():
    import os
    description = os.environ.get("MONSTER_DESCRIPTION", "").strip()
    if not description:
        raise ValueError("MONSTER_DESCRIPTION environment variable is required")
    flow = MonsterFactoryFlow()
    flow.kickoff(inputs={"description": description})


if __name__ == "__main__":
    kickoff()
