import json
from pathlib import Path

from crewai.tools import BaseTool
from PIL import Image
from pydantic import BaseModel, Field

from .generate_sprite_sheet_tool import _process_frame

# Maps variation_type keys to Doom frame letter suffixes
# A, B = walk cycle  C = pain  D, E = death
FRAME_MAP = {
    "walk_a": "A0",
    "walk_b": "B0",
    "pain": "C0",
    "death1": "D0",
    "death2": "E0",
}


class WriteMonsterFilesInput(BaseModel):
    monster_dir: str = Field(..., description="Absolute path to the assembled monster directory returned by the Copy Monster Template tool")
    monster_slug: str = Field(..., description="Snake_case folder name for the monster, e.g. 'lava_golem'")
    sprite_prefix: str = Field(..., description="Exactly 4 uppercase letters used as the monster's sprite prefix, e.g. 'LAVG'")
    projectile_prefix: str = Field(..., description="Exactly 4 uppercase letters used as the projectile's sprite prefix, e.g. 'LAVF'")
    zscript_code: str = Field(..., description="Complete ZScript actor class definition(s) as a raw string")
    sndinfo_content: str = Field(..., description="Complete SNDINFO file content as a raw string")
    zscript_include: str = Field(..., description="Complete ZSCRIPT include file content as a raw string, e.g. 'version \"4.14\"\\n#include \"actors/lava_golem.zs\"'")
    sprite_paths: str = Field(..., description='JSON string mapping variation types to absolute file paths, e.g. {"spawn": "/path/spawn.png", "pain": "/path/pain.png", "death1": "/path/death1.png", "death2": "/path/death2.png"}')


class WriteMonsterFilesTool(BaseTool):
    name: str = "Write Monster Files"
    description: str = (
        "Writes ZScript actor code, SNDINFO, and ZSCRIPT include file into the monster directory, "
        "and copies/resizes sprite images into the correct sprites/<PREFIX>/ locations. "
        "sprite_paths must be a JSON string like: "
        '{\"spawn\": \"/path/spawn.png\", \"pain\": \"/path/pain.png\", '
        '\"death1\": \"/path/death1.png\", \"death2\": \"/path/death2.png\"}. '
        "Returns a summary of all written files."
    )
    args_schema: type[BaseModel] = WriteMonsterFilesInput

    def _run(
        self,
        monster_dir: str,
        monster_slug: str,
        sprite_prefix: str,
        projectile_prefix: str,
        zscript_code: str,
        sndinfo_content: str,
        zscript_include: str,
        sprite_paths: str,
    ) -> str:
        if isinstance(sprite_paths, str):
            sprite_paths = json.loads(sprite_paths)
        dest = Path(monster_dir)
        written = []

        # Write ZScript actor file
        actor_file = dest / "actors" / f"{monster_slug}.zs"
        actor_file.parent.mkdir(parents=True, exist_ok=True)
        actor_file.write_text(zscript_code)
        written.append(str(actor_file))

        # Write ZSCRIPT include entry point
        zscript_file = dest / "ZSCRIPT"
        zscript_file.write_text(zscript_include)
        written.append(str(zscript_file))

        # Write SNDINFO
        sndinfo_file = dest / "SNDINFO"
        sndinfo_file.write_text(sndinfo_content)
        written.append(str(sndinfo_file))

        # Copy and resize monster sprites (clear stale template files first)
        monster_sprite_dir = dest / "sprites" / sprite_prefix
        monster_sprite_dir.mkdir(parents=True, exist_ok=True)
        for old in monster_sprite_dir.glob("*.png"):
            old.unlink()

        for variation_type, frame_suffix in FRAME_MAP.items():
            src_path = sprite_paths.get(variation_type)
            if not src_path:
                continue
            frame_name = f"{sprite_prefix}{frame_suffix}.png"
            dest_path = monster_sprite_dir / frame_name
            dest_path.write_bytes(_process_frame(Image.open(src_path)))
            written.append(str(dest_path))

        # Copy and resize projectile sprite if present (clear stale template files first)
        proj_src = sprite_paths.get("projectile")
        if proj_src:
            proj_sprite_dir = dest / "sprites" / projectile_prefix
            proj_sprite_dir.mkdir(parents=True, exist_ok=True)
            for old in proj_sprite_dir.glob("*.png"):
                old.unlink()
            proj_dest = proj_sprite_dir / f"{projectile_prefix}A0.png"
            proj_dest.write_bytes(_process_frame(Image.open(proj_src)))
            written.append(str(proj_dest))

        return "Written files:\n" + "\n".join(written)
