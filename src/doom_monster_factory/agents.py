from crewai import Agent

from .tools import (
    CopyMonsterTemplateTool,
    GenerateSpriteSheetTool,
    PackageMonsterPK3Tool,
    WriteMonsterFilesTool,
)

ZSCRIPT_EXAMPLE = """
version "4.14"
#include "actors/black_dragon.zs"
""".strip()

SNDINFO_EXAMPLE = """
$archivepath sounds
dragon/sight  dragon/sight.wav
dragon/attack dragon/attack.wav
dragon/pain   dragon/pain.wav
dragon/death  dragon/death.wav
dragon/fire   dragon/fire.wav
dragon/explode dragon/explode.wav
""".strip()

ZSCRIPT_ACTOR_EXAMPLE = """
class BlackDragon : DoomImp
{
    action void BD_Disappear() { Destroy(); }

    Default
    {
        Tag "Black Dragon";
        Health 110;
        Speed 12;
        PainChance 80;
        Radius 24;
        Height 56;
        Monster;
        +FLOORCLIP;
        SeeSound "dragon/sight";
        AttackSound "dragon/attack";
        PainSound "dragon/pain";
        DeathSound "dragon/death";
        MinMissileChance 64;
    }

    States
    {
    Spawn:
        MYDR A 10 Bright A_Look;
        Loop;
    See:
        MYDR A 3 Bright A_Chase;
        Loop;
    Pain:
        MYDR B 4 Bright A_Pain;
        MYDR A 2 Bright;
        Goto See;
    Melee:
        MYDR A 6 Bright A_FaceTarget;
        MYDR A 6 Bright A_CustomMeleeAttack(random(6,12), "dragon/attack");
        Goto See;
    Missile:
        MYDR A 6 Bright A_FaceTarget;
        MYDR A 6 Bright A_SpawnProjectile("DragonFire", 32, 0, 0, 0);
        MYDR A 8 Bright;
        Goto See;
    Death:
        MYDR B 8 Bright A_Scream;
        MYDR C 10 Bright A_NoBlocking;
        MYDR D 12 Bright;
        MYDR D 350 Bright;
        MYDR D 0 BD_Disappear;
        Stop;
    XDeath:
        MYDR B 8 Bright A_Scream;
        MYDR C 10 Bright A_NoBlocking;
        MYDR D 12 Bright;
        MYDR D 350 Bright;
        MYDR D 0 BD_Disappear;
        Stop;
    Raise:
        MYDR A 8 Bright;
        Goto See;
    }
}

class DragonFire : FastProjectile
{
    Default
    {
        Speed 28;
        Damage 10;
        Radius 6;
        Height 6;
        Projectile;
        +BRIGHT;
        SeeSound "dragon/fire";
        DeathSound "dragon/explode";
    }
    States
    {
    Spawn:
        DRFG A 2 Bright;
        Loop;
    Death:
        DRFG A 3 Bright;
        Stop;
    }
}
""".strip()


def make_concept_agent() -> Agent:
    return Agent(
        role="Doom Monster Designer",
        goal=(
            "Translate a freeform monster description into a complete, structured design spec "
            "that can drive art generation and ZScript code writing."
        ),
        backstory=(
            "You are a veteran Doom modder with deep knowledge of classic FPS enemy design, "
            "GZDoom capabilities, and what makes a monster fun to fight. "
            "You know all vanilla Doom sprite prefixes and always choose unique new ones."
        ),
        verbose=True,
    )


def make_zscript_agent() -> Agent:
    return Agent(
        role="GZDoom ZScript Developer",
        goal=(
            "Write complete, valid ZScript actor class definitions for new GZDoom monsters "
            "based on a design spec."
        ),
        backstory=(
            "You are an expert in GZDoom's ZScript language. "
            "You write clean, working actor code modeled on canonical Doom enemy patterns. "
            f"You know the template actor format well:\n\n{ZSCRIPT_ACTOR_EXAMPLE}"
        ),
        verbose=True,
    )


def make_sprite_sheet_agent() -> Agent:
    return Agent(
        role="Doom Sprite Sheet Generator",
        goal="Generate a sprite sheet image with exactly 2 columns and 3 rows for a Doom monster.",
        backstory="You generate Doom monster sprite sheets using the Generate Sprite Sheet tool.",
        tools=[GenerateSpriteSheetTool()],
        verbose=True,
    )


def make_copy_template_agent() -> Agent:
    return Agent(
        role="Doom Mod Template Copier",
        goal="Copy the monster template directory to a new monster folder using the Copy Monster Template tool.",
        backstory="You set up Doom mod directory structures by copying and renaming template files.",
        tools=[CopyMonsterTemplateTool()],
        verbose=True,
    )


def make_write_files_agent() -> Agent:
    return Agent(
        role="Doom Mod File Writer",
        goal="Write ZScript, SNDINFO, ZSCRIPT, and sprite files into the monster directory using the Write Monster Files tool.",
        backstory="You write all the necessary files for a GZDoom monster mod package.",
        tools=[WriteMonsterFilesTool()],
        verbose=True,
    )


def make_package_agent() -> Agent:
    return Agent(
        role="Doom Mod Packager",
        goal="Package the monster directory into a .pk3 file using the Package Monster PK3 tool.",
        backstory="You package Doom mod directories into GZDoom-compatible .pk3 zip archives.",
        tools=[PackageMonsterPK3Tool()],
        verbose=True,
    )
