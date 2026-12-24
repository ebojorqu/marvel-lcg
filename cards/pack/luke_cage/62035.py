from . import *


def GetAbilities() -> Sequence['Ability']:
    def observe(effect: 'Effect', message: 'Message.WhenPlayerInTurn') -> None:
        player = effect.GetInitiator()
        effect.targets[0].CastTo(Villain).DoSchemes(player, effect)
        player.GetIdentity().GainStatus("Tough", effect)

    return [
        AbilityFactory.WhenInYourPlayTurn(AbilityType.HeroAction, observe)
        .SetPlay()
        .SetTarget(Villain),
    ]