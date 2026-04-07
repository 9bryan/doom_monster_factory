// Fully self-contained states so no inherited sprites leak in.
class BlackDragon : DoomImp
{
    // After dying, keep the corpse visible briefly, then remove it.
    action void BD_Disappear()
    {
        Destroy();
    }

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

        // Make it behave like a purely ranged monster for this demo.
        // (We still define Melee: to avoid inheriting parent states.)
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

    // If the engine ever tries melee, route it to a short "bite" that still uses MYDR,
    // or just fire. This prevents inherited DoomImp melee sprites from showing.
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
        // Clear death feedback + visible animation
        MYDR B 8 Bright A_Scream;
        MYDR C 10 Bright A_NoBlocking;
        MYDR D 12 Bright;
        // Hold corpse ~10 seconds
        MYDR D 350 Bright;
        MYDR D 0 BD_Disappear;
        Stop;

    XDeath:
        // Treat extreme death the same for this demo
        MYDR B 8 Bright A_Scream;
        MYDR C 10 Bright A_NoBlocking;
        MYDR D 12 Bright;
        MYDR D 350 Bright;
        MYDR D 0 BD_Disappear;
        Stop;

    Raise:
        // Define Raise to avoid inheriting parent sprites. For this demo we
        // just transition back to See without a special raise action.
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
