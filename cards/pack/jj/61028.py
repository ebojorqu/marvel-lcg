from . import *


def GetAbilities() -> Sequence['Ability']:
    def second_chance(effect: 'Effect', message: 'Message.WhenSchemeBeDefeated') -> None:
        def action(player: 'Player') -> None:
            faces = [
                face for face in player.discard_pile.Get()
                if ClassCard.IsType(face) and face.IsClass("IdentitySpecific")
            ]
            if faces:
                player.ChooseAbilities(
                    effect,
                    AbilityFactory.ForChoiceAbility(
                        "Shuffle your identity-specific cards into your deck",
                        lambda targets: Faces.ShuffleAllTo(faces, player.player_deck, effect),
                    ),
                    forced=False,
                )

        Players.ForEachPlayer(effect, action)

    return [AbilityFactory.WhenSchemeBeDefeated(AbilityType.WhenDefeated, "This", second_chance)]