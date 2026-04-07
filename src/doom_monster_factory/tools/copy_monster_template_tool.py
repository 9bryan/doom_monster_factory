import shutil
from pathlib import Path

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


class CopyMonsterTemplateInput(BaseModel):
    monster_slug: str = Field(..., description="Snake_case folder name for the monster, e.g. 'lava_golem'")
    sprite_prefix: str = Field(..., description="Exactly 4 uppercase letters used as the monster's sprite prefix, e.g. 'LAVG'")
    projectile_prefix: str = Field(..., description="Exactly 4 uppercase letters used as the projectile's sprite prefix, e.g. 'LAVF'")


class CopyMonsterTemplateTool(BaseTool):
    name: str = "Copy Monster Template"
    description: str = (
        "Copies the monster_template directory to monsters/<monster_slug>/, "
        "renaming sprite directories and actor file to match the new monster's prefixes. "
        "Returns the absolute path to the new monster directory."
    )
    args_schema: type[BaseModel] = CopyMonsterTemplateInput

    def _run(self, monster_slug: str, sprite_prefix: str, projectile_prefix: str) -> str:
        template_dir = Path("monster_template")
        dest_dir = Path("monsters") / monster_slug

        # Preserve sprites_raw/ if it already exists (contains generated images)
        sprites_raw_backup = None
        if dest_dir.exists():
            sprites_raw = dest_dir / "sprites_raw"
            if sprites_raw.exists():
                sprites_raw_backup = Path("monsters") / f"{monster_slug}_sprites_raw_backup"
                shutil.copytree(sprites_raw, sprites_raw_backup)
            shutil.rmtree(dest_dir)

        shutil.copytree(template_dir, dest_dir)

        # Restore sprites_raw/
        if sprites_raw_backup and sprites_raw_backup.exists():
            shutil.copytree(sprites_raw_backup, dest_dir / "sprites_raw")
            shutil.rmtree(sprites_raw_backup)

        # Rename sprite directories (remove destination first if it already exists)
        old_monster_sprites = dest_dir / "sprites" / "MYDR"
        new_monster_sprites = dest_dir / "sprites" / sprite_prefix
        if old_monster_sprites.exists():
            if new_monster_sprites.exists():
                shutil.rmtree(new_monster_sprites)
            old_monster_sprites.rename(new_monster_sprites)

        old_proj_sprites = dest_dir / "sprites" / "DRFG"
        new_proj_sprites = dest_dir / "sprites" / projectile_prefix
        if old_proj_sprites.exists():
            if new_proj_sprites.exists():
                shutil.rmtree(new_proj_sprites)
            old_proj_sprites.rename(new_proj_sprites)

        # Rename actor file
        old_actor = dest_dir / "actors" / "black_dragon.zs"
        new_actor = dest_dir / "actors" / f"{monster_slug}.zs"
        if old_actor.exists():
            old_actor.rename(new_actor)

        return str(dest_dir.resolve())
