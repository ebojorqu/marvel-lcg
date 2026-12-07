from . import *

# Payback

def GetAbilities() -> Sequence['Ability']:

    def payback(effect: 'Effect', message: 'Message.AfterUnitAttackUnit') -> None:
        this = effect.this.CastTo(Event)
        Unused(this)

        player = effect.GetInitiator()
        value = player.GetHero().attack
        this.DealDamage(effect.targets, value, effect)


    return [
        AbilityFactory.AfterUnitAttackUnit(
            AbilityType.HeroResponse,
            Villain,
            None,
            payback,
            conditions=[
                lambda effect, message:
                    message.would_atk_message.property.against_player == effect.this.GetControlByOrOwner(),
            ],
        ).SetPlay().SetLabel('attack')
        .SetTarget(Villain)
    ]

