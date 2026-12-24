from . import *


def GetAbilities() -> Sequence['Ability']:
    def redirect_attack(effect: 'Effect', message: 'Message.WhenUnitWouldAttack') -> None:
        message.ReplaceTarget(effect.this.CastTo(Ally))
        message.GainOverKill(effect)

    return [
        AbilityFactory.ThisCanAttack(conditions=False),
        AbilityFactory.ThisCanThwart(conditions=False),
        *AbilityFactory.GiveKeywordToInPlayWhenApplyThis(Hero, control_by="You", hand_size=1),
        AbilityFactory.WhenUnitWouldAttack(
            AbilityType.ForcedInterrupt,
            Enemy,
            redirect_attack,
            attack_targets="YourIdentity",
        ),
    ]