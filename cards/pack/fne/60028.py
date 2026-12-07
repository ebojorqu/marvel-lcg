from . import *


def GetAbilities() -> Sequence['Ability']:
    def stun_enemy(effect: 'Effect', message: 'Message.AfterUnitThwartEnd') -> None:
        Faces.GiveStatus(effect.targets, "Stunned", effect)

    def exactly_defeated_side_scheme(effect: 'Effect', message: 'Message.AfterUnitThwartEnd') -> bool:
        return any(thwart.would_thw_scheme_message.exactly_defeated for thwart in message.after_thw_messages)

    return [
        AbilityFactory.CanPlayThisUpgradeCard("Players"),
        AbilityFactory.AfterUnitThwartEnd(
            AbilityType.Response,
            "You",
            stun_enemy,
            conditions=[exactly_defeated_side_scheme],
        ).SetCostFunc(CostFunc.Exhaust("This"))
        .SetTarget(Enemy, canbe_stunned=True),
    ]