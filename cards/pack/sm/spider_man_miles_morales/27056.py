from . import *

# Keeping Secrets

def GetAbilities() -> Sequence['Ability']:

    def keeping_secrets(effect: 'Effect', message: 'Message.WhenObligationGiveToPlayer') -> None:
        this = effect.this.CastTo(Obligation)
        Unused(this)
        player = message.GetGaveToPlayer()

        YouMayFlipToYourAlterEgoForm(player, effect)

        def discard_supports(_targets: Sequence['CardFace']):
            finder = CardFinder(names=["Ganke Lee", "Jefferson Davis"], canbe_discard=True)
            supports = finder.Checks(Worlds.GetOnFieldCards(effect), effect)
            if not Faces.DiscardAll(supports, effect):
                ThisCardGainSurge(effect)
            Faces.DiscardAll([this], effect)

        player.ChooseAbilities(
            effect,
            AbilityFactory.ForChoiceAbility(
                "Exhaust Miles Morales → remove Keeping Secrets from the game",
                lambda targets:
                    Faces.RemoveAllFromGame([this], effect),
                condition=player.IsAlterEgo(),
            ).SetCostFunc(CostFunc.Exhaust("YourIdentity")),
            AbilityFactory.ForChoiceAbility(
                "Discard Ganke Lee and Jefferson Davis from play (surge if neither is discarded)",
                discard_supports,
            ),
        )


    return [
        AbilityFactory.WhenThisObligationGiveToYou(
            keeping_secrets
        ),
    ]

