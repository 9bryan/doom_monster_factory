import zipfile
from pathlib import Path

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


class PackageMonsterPK3Input(BaseModel):
    monster_dir: str = Field(..., description="Absolute path to the assembled monster directory to package")
    monster_name: str = Field(..., description="CamelCase class name of the monster, e.g. 'LavaGolem'. Used as the output filename.")


class PackageMonsterPK3Tool(BaseTool):
    name: str = "Package Monster PK3"
    description: str = (
        "Packages the assembled monster directory into a GZDoom-compatible .pk3 file. "
        "The zip archive has all files at the root (not inside a subfolder). "
        "Saves to monsters.pk3/<monster_name>.pk3 and returns the absolute path."
    )
    args_schema: type[BaseModel] = PackageMonsterPK3Input

    def _run(self, monster_dir: str, monster_name: str) -> str:
        source = Path(monster_dir)
        output_dir = Path("monsters.pk3")
        output_dir.mkdir(parents=True, exist_ok=True)
        pk3_path = output_dir / f"{monster_name}.pk3"

        with zipfile.ZipFile(pk3_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in source.rglob("*"):
                # Skip sprites_raw temp dir and directories themselves
                if "sprites_raw" in file_path.parts:
                    continue
                if file_path.is_dir():
                    continue
                # Archive path is relative to monster_dir (files at zip root)
                arcname = file_path.relative_to(source)
                zf.write(file_path, arcname)

        return str(pk3_path.resolve())
