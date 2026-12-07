from . import *


def GetAbilities() -> Sequence['Ability']:
    def change_to_hero(targets: Sequence['CardFace'], effect: 'Effect') -> bool:
        targets[0].CastTo(Identity).ChangeToForm(Hero, effect)
        return effect.GetInitiator().IsInHeroForm()

    def entrapment(effect: 'Effect', message: 'Message.AfterUnitSchemeEnd') -> None:
        effect.this.DealDamage(effect.targets, message.placed_threat, effect)

    return [
        AbilityFactory.AfterUnitSchemeEnd(
            AbilityType.AlterEgoResponse,
            Villain,
            entrapment,
            conditions=[lambda effect, message: message.placed_threat > 0],
        ).SetLabel('attack')
        .SetTarget('Trigger')
        .SetCostFunc(CostFunc.Custom(Select.From('YourIdentity'), change_to_hero))
        .SetCostFunc(CostFunc.Discard('This')),
    ]