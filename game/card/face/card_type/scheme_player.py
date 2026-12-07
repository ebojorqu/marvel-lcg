from core import List, final, override
from game.ability.ability import Ability
from game.ability.factory import AbilityFactory
from game.card.face.attribute.has_amplify import HasAmplify
from game.card.face.attribute.has_crisis import CanCrisis
from game.card.face.attribute.has_victory import HasVictory
from game.card.face.base.card_player import ClassCard
from game.card.face.base.final_type import FinalType
from game.card.face.base.scheme_side import SchemeSide2
from game.message import Message

@final
class PlayerSideScheme(SchemeSide2, CanCrisis, HasAmplify, HasVictory, ClassCard, FinalType):

    @override
    def GetAbilities(self) -> List['Ability']:
        abilities: List['Ability'] = []
        if not self.ability.Find(func_name="Play"):
            abilities.append(
                AbilityFactory.CanPlayThisSchemeCard()
            )
        return abilities + super().GetAbilities()

    @override
    def OnAfterCardEnterPlay(self, message: 'Message.AfterCardEnterPlay') -> None:
        world = self.card.world
        world.limit_player_side_scheme.CheckLimit()
        return super().OnAfterCardEnterPlay(message)

