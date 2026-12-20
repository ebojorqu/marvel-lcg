from . import *

# * Pinpoint: Qureshi Gupta

def GetAbilities() -> Sequence['Ability']:

    def pinpoint(effect: 'Effect', message: 'Message.WhenCardWouldMoveToArea') -> None:
        deck = message.trigger.GetOwnerPlayer().player_deck
        message.ChangeToArea(deck, effect, shuffle=True)


    return [
        AbilityFactory.CanPlayThisAllyCard(
        ).SetPlay(only_if_your_identity_has_trait="CHAMPION"),
        AbilityFactory.WhenCardWouldMoveToArea(
            AbilityType.HeroInterrupt,
            PlayerCard,
            pinpoint,
            from_play=True,
            into_discard_pile=True
        ).SetTarget("Trigger")
        .SetCostFunc(CostFunc.Exhaust("This")),
    ]

