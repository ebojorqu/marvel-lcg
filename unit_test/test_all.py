import sys
from typing import Literal
import unittest
import os
from build import Build

class TestMain(unittest.TestCase):

    def test_selecting_one_hero_tough_does_not_offer_duplicate_cards(self):
        from unittest.mock import Mock, patch
        from game.selector import selector_target_helper

        player, effect, first_tough, second_tough = Mock(), Mock(), Mock(), Mock()
        statuses = player.GetIdentity.return_value.components.status.GetDeck.return_value
        with patch.object(selector_target_helper.Select, 'GetYou', return_value=player):
            for is_hero, cards, expected in (
                (True, [], []),
                (True, [first_tough], [first_tough]),
                (True, [first_tough, second_tough], [first_tough]),
                (False, [first_tough, second_tough], []),
            ):
                with self.subTest(is_hero=is_hero, count=len(cards)):
                    player.IsHero.return_value = is_hero
                    statuses.FindCards.reset_mock(return_value=True)
                    statuses.FindCards.return_value = cards
                    self.assertEqual(selector_target_helper.get_YourHeroTough(effect), expected)
                    if is_hero:
                        statuses.FindCards.assert_called_once_with(name='Tough')
                    else:
                        statuses.FindCards.assert_not_called()

    def test_x_jet_payment_is_revalidated_for_the_recipient(self):
        from importlib import import_module
        from unittest.mock import Mock, patch
        from game.card.face.card_type import Event
        from game.event.manager import EventManager
        from game.message import Message
        from game.player import Player

        card = import_module('cards.pack.mut_gen.32020')
        ability, = card.GetAbilities()
        controller, recipient = Mock(spec=Player), Mock(spec=Player)
        resource_effect, paying_effect = Mock(ability=ability), Mock()
        resource_effect.this.GetControlByOrOwner.return_value = controller
        message = Mock(spec=Message.WhenPlayerPayingResources, to_player=recipient, for_effect=paying_effect)
        message.GetToPlayer.return_value = recipient
        manager = Mock()
        manager.world.GetCurrentPlayer.return_value = controller

        for alliance, coordinated, expected_player in (
            (False, False, recipient), (True, False, controller), (False, True, controller),
        ):
            with self.subTest(alliance=alliance, coordinated=coordinated):
                paying_effect.this.alliance = alliance
                attached = Mock()
                attached.IsCardId.side_effect = lambda card_id: card_id == '58032'
                paying_effect.this.GetAttachedUpgrades.return_value = [attached] if coordinated else []
                with patch.object(Event, 'IsType', return_value=alliance), \
                     patch.object(EventManager, 'FilterAvailableEffects', return_value=[resource_effect]) as validate:
                    manager.ProcessEffect.reset_mock()
                    EventManager.ProcessPayingEffect(manager, message, resource_effect, None)

                validate.assert_called_once_with(message, [resource_effect], expected_player, manager.world, None)
                manager.ProcessEffect.assert_called_once_with(resource_effect, message, None)

    def test_shadowcat_phased_protects_the_full_defense(self):
        from importlib import import_module
        from unittest.mock import Mock, patch
        from game.message import Message

        card = import_module('cards.pack.mut_gen.shadowcat.32031b')
        with patch.object(card.AbilityFactory, 'WhileUnitIsDefending') as trigger:
            card.GetAbilities()
        ability_type, defender, protect = trigger.call_args.args
        self.assertEqual(ability_type, card.AbilityType.NonKeyword)
        self.assertEqual(defender.card_ids, ['32030a'])

        for from_damage in (False, True):
            with self.subTest(from_damage=from_damage):
                effect, defense = Mock(), Mock()
                pending_damage = Mock(spec=Message.WhenUnitWouldTakeDamage)
                defense.by_effect.bind_message = pending_damage if from_damage else None
                with patch.object(card.AbilityFactory, 'UnitCannotTakeDamageWhile') as prevent:
                    protect(effect, defense)

                prevent.assert_called_once_with(card.AbilityType.Temp0, defense.defender)
                effect.this.CastTo.return_value.effect.RegisterTemp.assert_called_once_with(
                    prevent.return_value, unregister_after_exec=False, until_event_end=defense,
                )
                if from_damage:
                    pending_damage.PreventDamage.assert_called_once_with('All', effect)
                else:
                    pending_damage.PreventDamage.assert_not_called()

    def test_permanently_phased_restricts_defense_for_attached_player(self):
        from importlib import import_module
        from unittest.mock import patch

        card = import_module('cards.pack.mut_gen.shadowcat.32055')
        factory = card.AbilityFactory
        with patch.object(factory, 'PlayersCannotTriggerAbility', wraps=factory.PlayersCannotTriggerAbility) as restrict:
            card.GetAbilities()

        defense_call, = [entry for entry in restrict.call_args_list if entry.kwargs.get('label') == 'defense']
        self.assertEqual(defense_call.args, ('AttachedPlayer', None))

    def test_helpful_bystander_redirects_enemy_attacks_with_overkill(self):
        from importlib import import_module
        from unittest.mock import Mock, call, patch

        card = import_module('cards.pack.iron_fist.64013')
        from game.message import Message

        with patch.object(card.AbilityFactory, 'WhenUnitWouldAttack') as trigger, \
             patch.object(card.AbilityFactory, 'GiveKeywordToInPlayWhenApplyThis', return_value=[]) as bonus:
            card.GetAbilities()

        bonus.assert_called_once_with(card.Hero, control_by='You', hand_size=1)
        ability_type, attacker, redirect = trigger.call_args.args
        self.assertEqual((ability_type, attacker), (card.AbilityType.ForcedInterrupt, card.Enemy))
        self.assertEqual(trigger.call_args.kwargs, {'attack_targets': 'YourIdentity'})
        effect, message = Mock(), Mock(spec=Message.WhenUnitWouldAttack)
        redirect(effect, message)
        self.assertEqual(message.mock_calls, [call.ReplaceTarget(effect.this.CastTo.return_value), call.GainOverKill(effect)])

    def test_observe_makes_villain_scheme_before_giving_hero_tough(self):
        from importlib import import_module
        from unittest.mock import Mock, call, patch

        card = import_module('cards.pack.luke_cage.62035')
        with patch.object(card.AbilityFactory, 'WhenInYourPlayTurn') as trigger:
            card.GetAbilities()
        ability_type, resolve = trigger.call_args.args
        self.assertEqual(ability_type, card.AbilityType.HeroAction)
        trigger.return_value.SetPlay.return_value.SetTarget.assert_called_once_with(card.Villain)

        actions, effect, target, player = Mock(), Mock(), Mock(), Mock()
        effect.targets = [target]
        effect.GetInitiator.return_value = player
        actions.attach_mock(target.CastTo.return_value.DoSchemes, 'scheme')
        actions.attach_mock(player.GetIdentity.return_value.GainStatus, 'give_status')

        resolve(effect, Mock())

        self.assertEqual(actions.mock_calls, [call.scheme(player, effect), call.give_status('Tough', effect)])

    def test_i_dont_think_so_requires_owner_to_reveal_from_encounter_deck(self):
        from importlib import import_module
        from unittest.mock import Mock

        ability, = import_module('cards.pack.spiderham.spider_ham.30005').GetAbilities()
        effect, owner, teammate, message = Mock(), Mock(), Mock(), Mock()
        effect.this.GetOwnerPlayer.return_value = owner
        effect.GetInitiator.return_value = teammate
        message.trigger.CanResolveWhenRevealed.return_value = True
        message.CanBeCancel.return_value = True

        for revealer, from_encounter, expected in (
            (owner, True, True), (teammate, True, False), (owner, False, False),
        ):
            with self.subTest(owner_reveals=revealer is owner, from_encounter=from_encounter):
                message.to_player = revealer
                message.IsFromEncounterDeck.return_value = from_encounter
                self.assertEqual(all(condition(effect, message) for condition in ability.conditions), expected)

    def test_keeping_secrets_offers_discard_or_surge_without_targets(self):
        from importlib import import_module
        from unittest.mock import Mock, call, patch

        card = import_module('cards.pack.sm.spider_man_miles_morales.27056')
        with patch.object(card.AbilityFactory, 'WhenThisObligationGiveToYou') as trigger:
            card.GetAbilities()
            resolve = trigger.call_args.args[0]

        for count, discarded in ((0, 0), (1, 0), (1, 1), (2, 2)):
            with self.subTest(supports=count, discarded=discarded):
                player = Mock()
                player.IsAlterEgo.return_value = True
                message = Mock()
                message.GetGaveToPlayer.return_value = player
                effect = Mock()
                obligation = effect.this.CastTo.return_value
                supports = [Mock() for index in range(count)]
                in_play = [Mock(), *supports]

                with patch.object(card, 'YouMayFlipToYourAlterEgoForm'), \
                     patch.object(card.AbilityFactory, 'ForChoiceAbility', wraps=card.AbilityFactory.ForChoiceAbility) as choice, \
                     patch.object(card, 'CardFinder') as finder, \
                     patch.object(card.Worlds, 'GetOnFieldCards', return_value=in_play), \
                     patch.object(card.Faces, 'DiscardAll', side_effect=[supports[:discarded], [obligation]]) as discard, \
                     patch.object(card, 'ThisCardGainSurge') as surge:
                    finder.return_value.Checks.return_value = supports
                    resolve(effect, message)

                    by_effect, exhaust_choice, discard_choice = player.ChooseAbilities.call_args.args
                    self.assertIs(by_effect, effect)
                    self.assertTrue(exhaust_choice.cost_funcs)
                    self.assertFalse(discard_choice.selectors)
                    choice.call_args_list[1].args[1]([])

                    finder.assert_called_once_with(names=['Ganke Lee', 'Jefferson Davis'], canbe_discard=True)
                    finder.return_value.Checks.assert_called_once_with(in_play, effect)
                    self.assertEqual(discard.call_args_list, [call(supports, effect), call([obligation], effect)])
                    self.assertEqual(surge.call_args_list, [] if discarded else [call(effect)])

    def test_across_the_spider_verse_prompts_for_a_discarded_ally(self):
        from importlib import import_module
        from unittest.mock import Mock, patch

        card = import_module('cards.pack.sm.27018')

        with patch.object(card.AbilityFactory, 'WhenInYourPlayTurn') as trigger:
            card.GetAbilities()
            resolve = trigger.call_args.args[1]

        for count in (0, 1, 2):
            with self.subTest(eligible_allies=count):
                allies = [Mock() for index in range(count)]
                discard = [Mock(), *allies]
                player = Mock()
                player.discard_pile.Get.return_value = discard
                effect = Mock()
                effect.GetInitiator.return_value = player

                def choose(by_effect, ability):
                    if not ability.require_explicit_choice:
                        return []
                    self.assertIs(effect, by_effect)
                    for ally in allies:
                        ally.PutIntoPlay.assert_not_called()
                    return [Mock(targets=allies[-1:])]

                player.ChooseAbilities.side_effect = choose
                with patch.object(card, 'CardFinder') as finder, patch.object(card.Select, 'From') as select:
                    finder.return_value.Checks.return_value = allies
                    resolve(effect, Mock())
                finder.assert_called_once_with(card_type=card.Ally, trait='WEB-WARRIOR')
                finder.return_value.Checks.assert_called_once_with(discard)

                if not allies:
                    select.assert_not_called()
                    player.ChooseAbilities.assert_not_called()
                    continue

                select.assert_any_call(faces=allies, range=(1, 1), by_search=True, not_move=True)
                allies[-1].PutIntoPlay.assert_called_once_with(player, effect)
                for other in discard[:-1]:
                    other.PutIntoPlay.assert_not_called()
                self.assertEqual(player.ChooseAbilities.call_count, 2)

    def test_explicit_forced_choice_prompts_even_with_one_target(self):
        from unittest.mock import Mock, patch
        from engine import Engine
        from game.player.action.player_action import PlayerAction

        player = Mock(is_eliminated=False)
        controller = player.GetController.return_value
        action = Mock()
        action.GetPlayer.return_value = player
        target = Mock()
        effect = Mock(must_choose=True)
        effect.ability.require_explicit_choice = True
        effect.ability.is_play = False
        effect.context.only_work_when_no_other_options = False
        effect.context.target_range = (1, 1)
        effect.context.all_legal_targets = [target]
        message = Mock()
        message.world.is_game_over = False
        controller.ChoiceOne.return_value = (effect, False)

        with patch.object(Engine, 'game', Mock(), create=True):
            selected = PlayerAction.ChoiceAndSpellEffect(action, [effect], message, 'Forced', forced=True)

        self.assertEqual(selected, (effect, False))
        controller.ChoiceOne.assert_called_once_with(
            [effect], None, message, 'Forced', True, starts_undo_action=False,
        )

    def test_second_chance_offers_each_player_an_optional_shuffle(self):
        from importlib import import_module
        from unittest.mock import Mock, patch

        card = import_module('cards.pack.jj.61028')
        first_card = Mock()
        second_card = Mock()
        other_card = Mock()
        first_card.IsClass.return_value = True
        second_card.IsClass.return_value = True
        other_card.IsClass.return_value = False
        accepting = Mock()
        accepting.discard_pile.Get.return_value = [first_card, other_card, second_card]
        declining = Mock()
        declining.discard_pile.Get.return_value = [first_card]
        ineligible = Mock()
        ineligible.discard_pile.Get.return_value = [other_card]
        accepting.ChooseAbilities.side_effect = lambda effect, choice, **kwargs: choice([])
        effect = Mock()

        with patch.object(card.AbilityFactory, 'WhenSchemeBeDefeated') as trigger, \
             patch.object(card.Players, 'ForEachPlayer', side_effect=lambda effect, action: [
                 action(player) for player in (accepting, declining, ineligible)
             ]), \
             patch.object(card.ClassCard, 'IsType', return_value=True), \
             patch.object(card.AbilityFactory, 'ForChoiceAbility', side_effect=lambda name, callback: callback), \
             patch.object(card.Faces, 'ShuffleAllTo') as shuffle:
            card.GetAbilities()
            ability_type, target, resolve = trigger.call_args.args
            self.assertEqual((ability_type, target), (card.AbilityType.WhenDefeated, "This"))
            resolve(effect, Mock())

        self.assertEqual(accepting.ChooseAbilities.call_args.kwargs, {'forced': False})
        self.assertEqual(declining.ChooseAbilities.call_args.kwargs, {'forced': False})
        ineligible.ChooseAbilities.assert_not_called()
        other_card.IsClass.assert_called_with('IdentitySpecific')
        shuffle.assert_called_once_with([first_card, second_card], accepting.player_deck, effect)

    def test_righteous_purpose_grants_constant_stats_at_exactly_one_health(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        card_module = import_module('cards.pack.luke_cage.62019')
        constant_ability = Mock()

        with patch.object(
            card_module.AbilityFactory,
            'GiveKeywordToInPlayWhenApplyThis',
            return_value=[constant_ability],
        ) as give_keyword:
            abilities = card_module.GetAbilities()

        self.assertIn(constant_ability, abilities)
        _, kwargs = give_keyword.call_args
        self.assertEqual(kwargs['attack'], 2)
        self.assertEqual(kwargs['thwart'], 2)
        self.assertEqual(kwargs['control_by'], 'You')
        self.assertEqual(kwargs['get_new_value'](None, SimpleNamespace(health=1)), 1)
        self.assertEqual(kwargs['get_new_value'](None, SimpleNamespace(health=2)), 0)

    def test_in_play_keyword_control_by_you_resolves_controller(self):
        from unittest.mock import Mock, patch
        from game.ability.factory import environment_helper
        from game.ability.factory import environment_helper2
        from game.selector.factory import Select

        controller = Mock()
        effect = Mock()
        effect.this.IsInPlay.return_value = True
        face = Mock()
        face.GetControlBy.return_value = controller

        with patch.object(environment_helper.Condition, 'AddEvent', return_value=Mock()), \
             patch.object(environment_helper.Condition, 'CheckWhichCard', return_value=True), \
             patch.object(environment_helper2, 'WhenFaceApplyThisInternal', return_value=Mock()) as factory, \
             patch.object(Select, 'GetYou', return_value=controller):
            environment_helper.GiveKeywordToInPlayWhenApplyThisInternal(
                control_by='You',
                attack=2,
                change_on_event=Mock(),
            )
            get_new_value = factory.call_args.args[2]

            self.assertEqual(get_new_value(effect, face).num, 1)

    def test_we_are_groot_chooses_tough_recipients_after_counter_payment(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        card_module = import_module('cards.pack.gmw.groot.16006')
        ability = card_module.GetAbilities()[0]
        event = Mock()
        event.CastTo.return_value = event
        friendly_characters = [Mock(), Mock(), Mock()]
        chosen_characters = friendly_characters[1:]
        player = Mock()
        player.AskChooseFaces.return_value = chosen_characters
        counter_cost = SimpleNamespace(return_remove_counter=2)
        effect = SimpleNamespace(
            this=event,
            targets=friendly_characters,
            cost_func=SimpleNamespace(Get=lambda cost_type: counter_cost),
            GetInitiator=lambda: player,
        )

        with patch.object(card_module.Faces, 'GiveStatus') as give_status:
            ability.operation(effect, SimpleNamespace())

        player.AskChooseFaces.assert_called_once_with(
            friendly_characters,
            (2, 2),
            effect,
            prompt="Choose characters to receive Tough",
        )
        give_status.assert_called_once_with(chosen_characters, "Tough", effect)

    def test_rocket_launcher_chooses_player_then_damages_their_engaged_enemies(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        card_module = import_module('cards.pack.gmw.rocket_raccoon.16037')
        ability = card_module.GetAbilities()[1]
        upgrade = Mock()
        upgrade.CastTo.return_value = upgrade
        chosen_player = Mock()
        player_target = Mock()
        player_target.GetControlByPlayer.return_value = chosen_player
        minions = [Mock(), Mock()]
        chosen_player.GetEngagedMinions.return_value = minions
        effect = SimpleNamespace(this=upgrade, targets=[player_target])
        villains = [Mock()]

        with patch.object(card_module.Worlds, 'GetVillains', return_value=villains):
            ability.operation(effect, SimpleNamespace())

        self.assertEqual(ability.selectors[0].target_text, 'Players')
        upgrade.DealDamage.assert_called_once_with(villains + minions, 2, effect)

    def test_squirrel_girl_places_capped_hand_counters_and_spends_one_to_thwart(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from game.ability.cost_func import CostFunc
        from game.operate import Faces

        abilities = import_module('cards.pack.jj.61017').GetAbilities()
        response, action = abilities
        ally = Mock()
        ally.CastTo.return_value = ally
        player = SimpleNamespace(hand_cards=SimpleNamespace(GetSize=lambda: 7))
        effect = SimpleNamespace(
            this=ally,
            targets=[object()],
            GetInitiator=lambda: player,
        )
        played_message = SimpleNamespace(
            play_effect=SimpleNamespace(ability=SimpleNamespace(is_play=True)),
        )

        with patch.object(Faces, 'PlaceCountersOn') as place_counters:
            response.operation(effect, played_message)

        place_counters.assert_called_once_with([ally], 4, 'squirrel', effect, maximum=4)
        self.assertEqual(len(action.cost_funcs), 1)
        self.assertIsInstance(action.cost_funcs[0], CostFunc.Counter)

        action.operation(effect, SimpleNamespace())
        ally.RemoveThreatFromSchemes.assert_called_once_with(effect.targets, 1, effect)

    def test_grapnel_launcher_makes_boosted_basic_thwart_without_exhausting(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock

        from game.ability.cost_func import CostFunc

        ability = import_module('cards.pack.jj.61023').GetAbilities()[0]
        upgrade = Mock()
        upgrade.CastTo.return_value = upgrade
        hero = Mock()
        effect = SimpleNamespace(
            this=upgrade,
            targets=[object()],
            GetInitiator=lambda: SimpleNamespace(GetHero=lambda: hero),
        )

        ability.operation(effect, SimpleNamespace())

        hero.BasicThwart.assert_called_once()
        args, kwargs = hero.BasicThwart.call_args
        self.assertEqual(args, (effect.targets, effect))
        self.assertTrue(kwargs['property'].is_basic_power)
        self.assertEqual(kwargs['property'].additional_value, 1)
        self.assertEqual(len(ability.cost_funcs), 1)
        self.assertIsInstance(ability.cost_funcs[0], CostFunc.Discard)
        self.assertTrue(ability.ignore.keyword['Patrol'](effect))
        self.assertTrue(ability.ignore.keyword['Crisis'](effect))

    def test_unit_ignore_keyword_icons_resolves_upgrade_with_or_without_host(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from game.ability.condition import Condition
        from game.ability.factory import AbilityFactory
        from game.card.face.card_type import Event, Upgrade

        ability = AbilityFactory.UnitIgnoreKeywordIcons('You', guard=True)
        hero = object()
        host = object()
        effect = SimpleNamespace(this=hero)
        controller = SimpleNamespace(GetRoleCharacter=lambda: hero)
        upgrade = SimpleNamespace(bind_face=host, GetControlByOrOwner=lambda: controller)
        message = SimpleNamespace(effect=SimpleNamespace(this=upgrade), keyword='Guard')

        with (
            patch.object(Upgrade, 'IsType', return_value=True),
            patch.object(Event, 'IsType', return_value=False),
            patch.object(Condition, 'CheckWhichCard', side_effect=lambda rule, face, _: face is hero),
        ):
            self.assertFalse(all(condition(effect, message) for condition in ability.conditions))
            upgrade.bind_face = None
            self.assertTrue(all(condition(effect, message) for condition in ability.conditions))

    def test_entrapment_pays_form_change_and_discard_to_attack_scheming_villain(self):
        from importlib import import_module
        import json
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from cards.database import CardsDB
        from cards.paper import Paper

        card = import_module('cards.pack.jj.61024')
        with open('./data/cards.json', encoding='utf-8') as card_data:
            data = json.load(card_data)
        paper = Paper.Load(next(entry for entry in data['jj'] if entry['card_id'] == '61024'), 'jj')
        with patch.dict(CardsDB.ability_cache, clear=True), patch.dict(CardsDB.papers, {paper.card_id: paper}):
            ability, = CardsDB.FindAbilities(paper.card_id, paper.pack, paper.set_name)
        identity = Mock()
        identity.CastTo.return_value = identity
        player = Mock()
        villain = object()
        effect = SimpleNamespace(this=Mock(), targets=[villain], GetInitiator=lambda: player)
        message = SimpleNamespace(trigger=villain, placed_threat=3)

        self.assertEqual(ability.type, card.AbilityType.AlterEgoResponse)
        self.assertTrue(ability.IsLabel('attack'))
        self.assertEqual(ability.selectors[0].target_text, 'Trigger')
        with patch.object(card.Condition, 'CheckWhichCard', return_value=True) as check:
            self.assertTrue(all(condition(effect, message) for condition in ability.conditions))
            check.assert_called_once_with(card.Villain, villain, effect)
            self.assertFalse(all(condition(effect, SimpleNamespace(trigger=villain, placed_threat=0))
                                 for condition in ability.conditions))

        change_form, discard = ability.cost_funcs
        player.IsInHeroForm.side_effect = [False, True]
        self.assertFalse(change_form.call_fn([identity], effect, None))
        identity.ChangeToForm.assert_called_once_with(card.Hero, effect)
        self.assertTrue(change_form.call_fn([identity], effect, None))
        self.assertIsInstance(discard, card.CostFunc.Discard)

        ability.operation(effect, message)
        effect.this.DealDamage.assert_called_once_with([villain], 3, effect)

    def test_scheme_end_reports_threat_after_prevention(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from game.card.face.attribute.can_scheme import CanScheme
        from game.card.face.base import Enemy, Scheme2, Unit2
        from game.card.face.card_type import MainScheme
        from game.message import Message
        from game.operate.worlds import Worlds

        entrapment = import_module('cards.pack.jj.61024').GetAbilities()[0]
        main_scheme = object.__new__(MainScheme)
        main_scheme.target_threat = 8
        unit = Mock()
        unit.card.CastTo.return_value = unit
        unit.CastTo.return_value = unit
        scheme_property = Mock(is_basic_power=False)
        with (
            patch.object(MainScheme, 'GetTokens', return_value=5),
            patch.object(Scheme2, 'PlaceThreatInternal') as place_threat,
            patch.object(Unit2, 'IsType', return_value=True),
            patch.object(Enemy, 'IsType', return_value=True),
            patch.object(Worlds, 'FindMainScheme', return_value=main_scheme),
            patch.object(Message, 'GettingEnemySchemeTarget', return_value=Mock(target_scheme=main_scheme)),
            patch.object(Message, 'WhenUnitWouldScheme',
                         return_value=Mock(is_be_instead=False, remove_threat_instead_of_placing=None)),
            patch.object(Message, 'WhenEnemyActivateAgainstYou'),
            patch.object(Message, 'WhenRecalculateSchemeValue', return_value=Mock(value=5)),
            patch.object(Message.AfterUnitSchemeEnd, 'Send'),
            patch.object(Message, 'AfterEnemyActivationEnd'),
            patch('game.effect.rule.SchemeActive'),
        ):
            for expected in (5, 2, 0):
                with self.subTest(expected=expected):
                    place_threat.return_value = SimpleNamespace(value=expected) if expected else None
                    result = CanScheme.SchemesInternal(unit, Mock(), scheme_property)
                    self.assertEqual(result.placed_threat, expected)
                    self.assertEqual(entrapment.conditions[-1](Mock(), result), expected > 0)

    def test_pinpoint_redirects_discard_cost_and_shuffles_after_insertion(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from game.card.card import Card
        from game.message import Message, Message2

        pinpoint = import_module('cards.pack.ironheart.29035').GetAbilities()[1]
        card = Mock()
        face = card.face
        face.card = card
        pinpoint_effect = Mock()
        resource_effect = Mock()
        source = Mock(flags=SimpleNamespace(is_deck=False, is_in_play=True, is_obligations_area=False))
        discard_pile = Mock()
        deck = Mock(flags=SimpleNamespace(
            is_boost_area=False, is_dealt_encounter=False, is_in_play=False,
            is_in_hand=False, is_discards=False, is_place_card_area=False,
        ))
        face.GetOwnerPlayer.return_value.player_deck = deck
        card.area = source
        card.IsAsOtherCard.return_value = False
        deck.Insert.side_effect = lambda index, moved, target_game_area: setattr(moved, 'area', deck)

        def shuffle(effect):
            self.assertIs(card.area, deck)

        def redirect(message):
            pinpoint.operation(pinpoint_effect, message)
            return not message.cannot

        face.OnWhenCardWouldMoveToArea.side_effect = redirect
        deck.Shuffle.side_effect = shuffle
        card.CheckIfCanDiscard.side_effect = lambda *args, **kwargs: (
            Card.CheckIfCanMove(card, discard_pile, resource_effect, ui_group=True), Mock()
        )
        card.MoveToAreaInternal.side_effect = lambda *args, **kwargs: Card.MoveToAreaInternal(card, *args, **kwargs)

        with (
            patch.object(Message2, '__init__'),
            patch.object(Message2, 'AddRelatedFace'),
            patch.object(Message2, 'world', card.world, create=True),
            patch.object(Message.WhenCardWouldMoveToArea, 'Present_Activate'),
            patch.object(Message, 'CardsShuffleToDeck_Text'),
            patch.object(Message, 'AfterCardDiscard'),
            patch.object(Message, 'AfterCardLeavePlay'),
        ):
            self.assertTrue(Card.Discard(card, resource_effect))

        discard_pile.Insert.assert_not_called()
        deck.Shuffle.assert_called_once_with(pinpoint_effect)

    def test_replaced_effect_does_not_declare_defense(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from game.card.face.attribute.can_defense import CanDefense
        from game.effect.effect_invoke import EffectInvoker
        from game.message import Message

        for replaced in (True, False):
            with self.subTest(replaced=replaced):
                effect = Mock(is_unregister_after_exec=False)
                effect.ability.is_play = False
                effect.ability.is_label_defense = True
                effect.ability.flags = SimpleNamespace(
                    is_delay_ability=False, is_statistics=False,
                    is_discard_pay=False, is_check_pay=True,
                )
                effect.ability.when = object
                effect.cost_func.GetAll.return_value = []
                message = Mock(send_resolve_message=True)
                defender = effect.GetInitiator().GetIdentity()
                with patch.object(Message, 'WhenEffectWouldResolve', return_value=Mock(is_be_instead=replaced)), \
                     patch.object(CanDefense, 'IsType', return_value=True), \
                     patch.object(EffectInvoker, 'InvokeOperation') as operation, \
                     patch('engine.Engine.game', create=True):
                    EffectInvoker.ResolveSelfInternal(effect, message, Mock(), effect, skip_cost=True)
                self.assertEqual(defender.SpecialDefense.call_count, int(not replaced))
                self.assertEqual(operation.call_count, int(not replaced))

    def test_attack_thwart_events_replace_their_effect_with_all_matching_statuses(self):
        from importlib import import_module
        from unittest.mock import Mock

        from game.message import Message

        for card_module in ('cards.pack.fne.60050', 'cards.pack.gam.18020', 'cards.pack.gam.gamora.18004'):
            ability = import_module(card_module).GetAbilities()[-1]
            for first, other in (('Stunned', 'Confused'), ('Confused', 'Stunned')):
                status_ability = next(
                    candidate for candidate in import_module(f'cards.pack.status.{first.lower()}').GetAbilities()
                    if candidate.when is Message.WhenEffectWouldResolve
                )
                for second_active in (True, False):
                    with self.subTest(card=card_module, first=first, second_active=second_active):
                        message = Mock(spec=Message.WhenEffectWouldResolve, effect=Mock(ability=ability))
                        status_effect = Mock()
                        identity = status_effect.this.CastTo.return_value.GetBindFace.return_value
                        identity.GetBuff.return_value = False
                        getattr(identity, f'Is{other}').return_value = second_active

                        status_ability.operation(status_effect, message)

                        message.SetBeInstead.assert_called_once_with(status_effect)
                        getattr(identity, f'Discard{first}').assert_called_once_with(status_effect, rule='Steady')
                        discard_other = getattr(identity, f'Discard{other}')
                        if second_active:
                            discard_other.assert_called_once_with(status_effect, rule='Steady')
                        else:
                            discard_other.assert_not_called()

    def test_stealth_training_requires_exact_side_scheme_defeat(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from game.card.face.attribute.can_place_token import CanPlaceToken
        from game.card.face.base.scheme import Scheme2
        from game.card.face.card_type import EncounterSideScheme, MainScheme
        from game.message import Message

        response = import_module('cards.pack.fne.60028').GetAbilities()[1]
        condition = response.conditions[-1]
        cases = (
            (EncounterSideScheme, 3, True),
            (EncounterSideScheme, 4, False),
            (EncounterSideScheme, 2, False),
            (MainScheme, 3, False),
        )

        for scheme_type, thwart_value, triggers in cases:
            with self.subTest(scheme_type=scheme_type, thwart_value=thwart_value):
                scheme = object.__new__(scheme_type)
                state = SimpleNamespace(threat=3)
                scheme.GetTokens = lambda name: state.threat
                scheme.consider_as = SimpleNamespace(card_types=[])
                scheme.card = SimpleNamespace(area=SimpleNamespace(flags=SimpleNamespace(is_victory_display=False)))
                scheme.Defeated = Mock()
                being_thwarted = SimpleNamespace(exactly_defeated=False)
                removal = Mock(value=thwart_value, is_be_instead=False, cannot_be_removed=False)

                def remove_tokens(value, name, effect, *, forced):
                    state.threat -= value

                with patch.object(CanPlaceToken, 'RemoveTokensInternal', side_effect=remove_tokens), \
                     patch.object(Message, 'WhenSchemeWouldRemoveThreat', return_value=removal), \
                     patch.object(Message, 'AfterSchemeRemoveThreat'):
                    removed = Scheme2.RemoveThreatInternal(scheme, Mock(), thwart_value, Mock(), being_thwarted)

                self.assertEqual(removed, min(3, thwart_value))
                thwart = SimpleNamespace(would_thw_scheme_message=being_thwarted)
                self.assertEqual(condition(None, SimpleNamespace(after_thw_messages=[thwart])), triggers)

    def test_innate_perception_initializes_with_starting_and_scripted_thwart(self):
        from importlib import import_module

        from cards.database import CardsDB
        from game.card.face.card_type import Upgrade

        CardsDB.Initialize()
        paper = CardsDB.FindCardPaper('61036')
        self.assertNotIn('THW', paper.desc)

        face = Upgrade(paper)
        face.Initialize(0)

        self.assertEqual(face.printed_starting, 1)
        self.assertEqual(len(import_module('cards.pack.jj.61036').GetAbilities()), 2)

    def test_call_for_backup_initializes_player_side_scheme_attributes(self):
        from cards.database import CardsDB
        from game.card.face.card_type import PlayerSideScheme

        CardsDB.Initialize()
        face = PlayerSideScheme(CardsDB.FindCardPaper('40018'))
        face.Initialize(2)

        self.assertTrue(face.has_printed_cost)
        self.assertEqual(face.printed_cost.val, 1)
        self.assertEqual(face.start_threat, 6)
        self.assertIn('Leadership', face.card_classes)

    def test_encounter_villain_initializes_after_engine_import(self):
        from subprocess import run

        result = run([sys.executable, '-c', '\n'.join([
            'import main',
            'from types import SimpleNamespace',
            'from cards.database import CardsDB',
            'from game.card.factory import CardFactory',
            'from game.card.face.base.enemy import Enemy',
            'CardsDB.Initialize()',
            'paper = CardsDB.FindCardPaper("01094")',
            'face = CardFactory.CreateFace(paper, SimpleNamespace(GetPlayerNumIcon=lambda: 1))',
            'assert Enemy in type(face).__mro__',
        ])], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_restricted_upgrade_skips_limit_check_when_reattached_by_flip(self):
        from unittest.mock import Mock, patch

        from cards.database import CardsDB
        from game.card.face.base.asset import Asset2
        from game.card.face.card_type import Upgrade

        CardsDB.Initialize()
        upgrade = Upgrade(CardsDB.FindCardPaper('16036'))
        identity = Mock()
        with patch.object(Asset2, 'OnAttachTo'), \
                patch.object(Upgrade, 'restricted', 1), \
                patch.object(upgrade, 'CheckRestrictedLimit') as check_limit:
            upgrade.OnAttachTo(identity, cause_by_flip=True)
            check_limit.assert_not_called()

            upgrade.OnAttachTo(identity, cause_by_flip=False)
            check_limit.assert_called_once_with([])

    def test_restricted_upgrades_allow_third_play_then_prompt_discard(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from cards.database import CardsDB
        from game.ability.factory import AbilityFactory
        from game.card.face.card_type import Upgrade
        from game.player.limit_monitor.restricted_limit import RestrictedLimit

        CardsDB.Initialize()
        for card_id in ['16036', '16037', '61023']:
            face = Upgrade(CardsDB.FindCardPaper(card_id))
            face.Initialize(0)
            self.assertEqual(face.printed_restricted, 1)

        controlled_faces = [
            SimpleNamespace(restricted=1),
            SimpleNamespace(restricted=1),
            SimpleNamespace(restricted=1),
        ]
        inventory = SimpleNamespace(Get=lambda: controlled_faces)
        identity = SimpleNamespace(GetInventoryDeck=lambda: inventory)
        player = SimpleNamespace(
            GetIdentity=lambda: identity,
            is_eliminated=False,
            world=SimpleNamespace(is_game_over=False),
        )
        player.limit_restricted = RestrictedLimit(player, 2)
        play_ability = AbilityFactory.CanPlayThisUpgradeCard()
        self.assertFalse(any(
            condition.__name__ == 'within_restricted_limit'
            for condition in play_ability.const_condition
        ))

        def choose_and_discard(*_args, **_kwargs):
            controlled_faces.pop()
            return [object()]

        player.ChooseAbilities = Mock(side_effect=choose_and_discard)
        with patch.object(Upgrade, 'IsType', return_value=True), \
             patch('game.effect.rule.GameRule', return_value=object()), \
             patch('game.card.card_finder.CardFinder.Checks', side_effect=lambda faces: faces):
            self.assertTrue(player.limit_restricted.CheckLimit([]))

        player.ChooseAbilities.assert_called_once()
        self.assertEqual(len(controlled_faces), 2)

    def test_restricted_recounts_after_upgrade_attaches(self):
        from unittest.mock import Mock, PropertyMock, patch

        from game.card.face.attribute.can_attach import CanAttach
        from game.card.face.card_type import Upgrade

        restricted_face = object.__new__(Upgrade)
        attached_to = object()

        with patch.object(CanAttach, 'OnAttachTo') as attach, \
             patch.object(Upgrade, 'restricted', new_callable=PropertyMock, return_value=1), \
             patch.object(Upgrade, 'CheckRestrictedLimit', new=Mock(return_value=True)) as check_limit:
            restricted_face.OnAttachTo(attached_to, False)

        attach.assert_called_once_with(attached_to, False)
        check_limit.assert_called_once_with([])

    def test_side_holster_grants_one_additional_restricted_weapon(self):
        from importlib import import_module
        from unittest.mock import patch

        from game.ability.factory import AbilityFactory
        from game.card.face.card_type import Upgrade

        card_module = import_module('cards.pack.vnm.20021')
        allowance = object()

        with patch.object(AbilityFactory, 'ThisGainKeyword', return_value=allowance) as gain_keyword:
            abilities = card_module.GetAbilities()

        self.assertIs(abilities[1], allowance)
        finder = gain_keyword.call_args.kwargs['control_additional_restricted']
        self.assertEqual(finder.card_type.__name__, Upgrade.__name__)
        self.assertEqual(finder.trait, 'WEAPON')

    def test_in_harms_way_uses_hero_defense_for_damage_and_threat(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock

        cost_modifier, action = import_module('cards.pack.fne.60050').GetAbilities()
        event = Mock()
        event.CastTo.return_value = event
        hero = SimpleNamespace(defense=4)
        effect = SimpleNamespace(
            this=event,
            targets=[object()],
            targets2=[object()],
            GetInitiator=lambda: SimpleNamespace(GetHero=lambda: hero),
        )

        action.operation(effect, SimpleNamespace())

        self.assertIsNotNone(cost_modifier)
        self.assertEqual(action.labels, ['attack', 'thwart'])
        event.DealDamage.assert_called_once_with(effect.targets, 4, effect)
        event.RemoveThreatFromSchemes.assert_called_once_with(effect.targets2, 4, effect)

    def test_victory_stats_credit_damage_to_the_event_that_initiated_the_attack(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from engine import Engine
        from game.card.face.card_type import Event
        from game.message import Message
        from game.rule.statistics import GetStatisticsRule

        _, damage_rule = [rule for rule in GetStatisticsRule() if rule.when is Message.AfterFaceDealDamage]
        attacker = Mock()
        event = Mock()
        effect = SimpleNamespace(this=event)
        basic_effect = SimpleNamespace(this=attacker)
        statistics = Mock()
        game = SimpleNamespace(session=SimpleNamespace(statistics=statistics))

        cases = (
            ('event attack', effect, False, event),
            ('event grants a basic attack', effect, True, attacker),
            ('event modifies another attack', basic_effect, False, attacker),
        )
        with patch.object(Engine, 'game', game, create=True), \
             patch.object(Engine, 'statistics', Mock(), create=True), \
             patch.object(Event, 'IsType', side_effect=lambda face: face is event):
            for name, attack_effect, basic, expected in cases:
                with self.subTest(name=name):
                    statistics.reset_mock()
                    attack = Mock(by_effect=attack_effect)
                    attack.IsBasicAttack.return_value = basic
                    message = SimpleNamespace(
                        trigger=attacker, by_effect=effect, would_atk_message=attack, dealt_damage=4,
                    )
                    damage_rule.operation(None, message)
                    statistics.Add.assert_called_once_with(expected, 4, 'damage_dealt')

    def test_missing_online_card_image_is_an_expected_cache_miss(self):
        from unittest.mock import Mock, patch

        from engine.file.cache import Cache, IMAGE_SERVERS, SAVE_EMPTY_IMAGE
        from engine.lib import ImageCreator
        from engine.log import Log

        card_id = "99999"
        image_url = f"https://example.test/{card_id}.jpg"
        response = Mock(status_code=404)
        http_error = __import__('requests').exceptions.HTTPError(response=response)
        placeholder = b"placeholder"
        original_servers = IMAGE_SERVERS.value
        original_save_empty_image = SAVE_EMPTY_IMAGE.value
        Cache.cache.pop(card_id, None)

        try:
            IMAGE_SERVERS.value = ["https://example.test/{card_id}.jpg"]
            SAVE_EMPTY_IMAGE.value = False
            with patch('engine.file.cache.FileManager.Exists', return_value=False), \
                 patch('engine.file.cache.requests.get') as get, \
                 patch.object(ImageCreator, 'CreateNoImage', return_value=placeholder), \
                 patch.object(Log, 'DebugInfo') as debug_info, \
                 patch.object(Log, 'Warn') as warn:
                get.return_value.raise_for_status.side_effect = http_error

                self.assertEqual(Cache.LoadImage(card_id), placeholder)

            debug_info.assert_any_call("CACHE", f"Image not found online: {card_id} ({image_url})")
            warn.assert_not_called()
        finally:
            IMAGE_SERVERS.value = original_servers
            SAVE_EMPTY_IMAGE.value = original_save_empty_image
            Cache.cache.pop(card_id, None)

    def test_card_image_url_overrides_are_tried_before_generic_servers(self):
        from unittest.mock import Mock, patch

        from engine.file.cache import Cache, IMAGE_SERVERS, IMAGE_URL_OVERRIDES, SAVE_EMPTY_IMAGE
        from engine.lib import ImageCreator

        card_id = "61017"
        generic_url = f"https://example.test/{card_id}.jpg"
        response = Mock(status_code=404)
        response.raise_for_status.side_effect = __import__('requests').exceptions.HTTPError(response=response)
        original_servers = IMAGE_SERVERS.value
        original_save_empty_image = SAVE_EMPTY_IMAGE.value
        Cache.cache.pop(card_id, None)

        self.assertEqual(
            IMAGE_URL_OVERRIDES,
            {
                "61017": "https://hallofheroeslcg.com/wp-content/uploads/2026/05/mc61_cards_squirrel-girl.png",
                "61023": "https://hallofheroeslcg.com/wp-content/uploads/2026/05/mc61_cards_grapnel-launcher.png",
                "61024": "https://hallofheroeslcg.com/wp-content/uploads/2026/05/mc61_cards_entrapment.png",
            },
        )

        try:
            IMAGE_SERVERS.value = ["https://example.test/{card_id}.jpg"]
            SAVE_EMPTY_IMAGE.value = False
            with patch('engine.file.cache.FileManager.Exists', return_value=False), \
                 patch('engine.file.cache.requests.get', return_value=response) as get, \
                 patch.object(ImageCreator, 'CreateNoImage', return_value=b"placeholder"):
                Cache.LoadImage(card_id)

            self.assertEqual(
                [request.args[0] for request in get.call_args_list],
                [IMAGE_URL_OVERRIDES[card_id], generic_url],
            )
        finally:
            IMAGE_SERVERS.value = original_servers
            SAVE_EMPTY_IMAGE.value = original_save_empty_image
            Cache.cache.pop(card_id, None)

    def RunCases(self, var_name: Literal["min_test_folder", "profile_folder", "all"],
                *,
                release: bool=True,
                profile: bool=False):
        original_argv = sys.argv[:]

        if release:
            Build.release = True
        else:
            Build.release = False

        # import types
        # debug_module = types.ModuleType('core.utility.debug')
        # sys.modules['core.utility.debug'] = debug_module
        # with open('./core/utility/debug.py') as f:
        #     exec(f.read(), debug_module.__dict__)
        # IsVSDebug = debug_module.Debug.IsVSDebug
        from core.utility.debug import Debug
        IsVSDebug = Debug.IsVSDebug

        config_file = "launch-debug.json" if os.path.exists("launch-debug.json") else "launch.json"

        sys.argv.extend([
            "-config_files", config_file,
            "-test",
            "-test_result_file", f"test_{var_name}{'_release' if release else '_debug'}{'_profile' if profile else ''}{'_trace' if IsVSDebug() else '_notrace'}.log",
            "-enable_profile_category", "Test",
        ])

        from engine import Engine
        from unit_test.entry import TestEntry
        from unit_test.runner import TestRunner
        from engine.config import ConfigVariables

        ConfigVariables.Folder('min_test_folder', "./replays/min_test/")
        ConfigVariables.Folder('profile_folder', "./replays/profiles/")

        if var_name == "all":
            folder = None
        else:
            var = ConfigVariables.Find(var_name)
            assert var and isinstance(var.value, str)
            folder = var.value

        try:
            if Engine.Initialize():
                Engine.in_unit_test = True
                TestRunner.Execute(TestEntry.Test, folder, profile)
                Engine.Shutdown()
        finally:
            # Keep each unit test invocation isolated from prior command-line flags.
            sys.argv = original_argv

    def test_rapid_response_hero_defend_player_resolution(self):
        from types import SimpleNamespace
        import game.player as player_module
        import game.card.face.card_type as card_type_module
        from game.ability.condition import Condition

        class FakePlayer:
            def __init__(self, identity):
                self._identity = identity
            def GetIdentity(self):
                return self._identity
            def GetRoleCharacter(self):
                return self._identity
            def IsScenario(self):
                return False
            @staticmethod
            def IsType(obj):
                return isinstance(obj, FakePlayer)

        class FakeIdentity:
            def __init__(self, controller):
                self._controller = controller
            @staticmethod
            def IsType(obj):
                return isinstance(obj, FakeIdentity)
            def GetControlBy(self):
                return self._controller

        class FakeFace:
            def __init__(self, control_by):
                self.card = SimpleNamespace(area=SimpleNamespace(flags=SimpleNamespace(is_obligations_area=False)))
                self._control_by = control_by
            def GetControlByOrOwner(self):
                return self._control_by
            def GetControlBy(self):
                return self._control_by

        class FakeAlly(FakeFace):
            @staticmethod
            def IsType(obj):
                return isinstance(obj, FakeAlly)

        class FakeUpgrade(FakeIdentity):
            def __init__(self, bind_face):
                super().__init__(bind_face._control_by)
                self.bind_face = bind_face
            def GetBindFace(self):
                return self.bind_face

        old_player = player_module.Player
        old_identity = card_type_module.Identity
        old_upgrade = card_type_module.Upgrade
        old_ally = card_type_module.Ally
        old_event = card_type_module.Event
        try:
            player_module.Player = FakePlayer
            card_type_module.Identity = FakeIdentity
            card_type_module.Upgrade = FakeUpgrade
            card_type_module.Ally = FakeAlly
            card_type_module.Event = type('FakeEvent', (), {})

            defending_player = FakePlayer(FakeIdentity(None))
            identity = FakeIdentity(defending_player)
            attack_target_player = FakePlayer(identity)
            effect = SimpleNamespace(
                this=FakeFace(defending_player),
                initiator=attack_target_player,
                context=SimpleNamespace(ask_player=defending_player),
            )

            self.assertTrue(Condition.ThisIsYou(effect, identity))

            ally_face = FakeAlly(attack_target_player)
            self.assertTrue(Condition.CheckWhichCard("YouControlAlly", [ally_face], effect))
        finally:
            player_module.Player = old_player
            card_type_module.Identity = old_identity
            card_type_module.Upgrade = old_upgrade
            card_type_module.Ally = old_ally
            card_type_module.Event = old_event

    def test_card_finder_and_conflicting_filters_are_handled_without_asserting(self):
        from game.card.card_finder.finder import CardFinder
        from game.card.card_finder.finder import CardFinder2

        finder = CardFinder(name="Ultron Drones", card_type=__import__('game.card.face.card_type', fromlist=['Environment']).Environment)
        other = CardFinder(name="Ultron Drones", card_type=__import__('game.card.face.card_type', fromlist=['Minion']).Minion)

        merged = finder & other
        self.assertTrue(hasattr(merged, 'always_false'))
        self.assertTrue(merged.always_false)
        self.assertTrue(bool(merged))

        ultron_finder = CardFinder2("DRONE", __import__('game.card.face.card_type', fromlist=['Minion']).Minion)
        self.assertEqual(len(ultron_finder.params), 2)

    def test_cameo_finds_signature_allies_only_for_absent_identities(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from cards.database import CardsDB
        from game.card.factory import CardFactory
        from game.operate.faces import Faces
        from game.operate.worlds import Worlds

        cameo = import_module('cards.pack.wonder_man.58031').GetAbilities()[0]
        papers = {
            '30002': SimpleNamespace(type='Ally', desc={'Class': 'Hero'}, set_name='Spider-Ham'),
            '31003': SimpleNamespace(type='Ally', desc={'Class': 'Hero'}, set_name='SP//dr'),
            '01011': SimpleNamespace(type='Ally', desc={'Class': 'Hero'}, set_name='Captain Marvel'),
            '58031': SimpleNamespace(type='Support', desc={'Class': 'Leadership'}, set_name=''),
        }
        for absent_identity in ('Captain Marvel', None):
            with self.subTest(absent_identity=absent_identity):
                effect = Mock()
                player = effect.GetInitiator.return_value
                player.IsName.side_effect = lambda name: name == 'Spider-Ham'
                spdr = Mock()
                spdr.IsName.side_effect = lambda name: name == 'SP//dr'
                captain_marvel = Mock()
                captain_marvel.IsName.side_effect = lambda name: name == 'Captain Marvel'
                players = [player, spdr] if absent_identity else [player, spdr, captain_marvel]
                player.AskChoosePaper.return_value = '01011'

                with (
                    patch.object(CardsDB, 'papers', papers),
                    patch.object(Worlds, 'GetPlayers', return_value=players),
                    patch.object(CardFactory, 'GenerateCard') as generate,
                    patch.object(Faces, 'ShuffleAllTo') as shuffle,
                    patch.object(Faces, 'RemoveAllFromGame') as remove,
                ):
                    cameo.operation(effect, Mock())

                if absent_identity:
                    player.AskChoosePaper.assert_called_once_with(['01011'])
                    shuffle.assert_called_once_with([generate.return_value.face], player.player_deck, effect)
                else:
                    player.AskChoosePaper.assert_not_called()
                    generate.assert_not_called()
                    shuffle.assert_not_called()
                player.DiscardHandCards.assert_called_once_with((2, 2), effect)
                remove.assert_called_once_with([effect.this.CastTo.return_value], effect)

    def test_player_card_setup_runs_after_opening_draw_and_mulligan(self):
        from unittest.mock import Mock, call, patch

        from game.card.face import HasSetup, PlayerCard
        from game.message import Message
        from game.operate.worlds import Worlds
        from game.world.world import World

        sequence = Mock()
        cameo = Mock(printed_setup=1)
        cameo.IsInPlay.return_value = True
        sequence.attach_mock(cameo.ProcessSetup, 'put_cameo_into_play')
        sequence.attach_mock(cameo.Setup, 'resolve_cameo')
        player = Mock(set_aside_obligations=[])
        player.player_deck.GetAll.side_effect = [[cameo], [], []]
        player.set_aside_nemesis_sets.GetAll.return_value = []
        sequence.attach_mock(player.DrawUp, 'draw')
        sequence.attach_mock(player.phase.ResolveMulligans, 'mulligan')
        sequence.attach_mock(player.GetIdentity.return_value.Setup, 'resolve_identity')
        world = Mock(const_players=[player], additional_decks=[], is_game_over=False)
        world.scene.players = [Mock()]
        world.GetScenario.return_value.encounter_deck.GetAll.return_value = []
        world.rule.mode_skirmish = False
        world.rule.disable_setup_draw_cards = False
        world.rule.disable_resolve_mulligans = False
        world.rule.additional_resolve_mulligans = False
        world.rule.ex_start_hand_size = 0
        game_rule = Mock()
        mulligan = Mock()

        with (
            patch('game.effect.rule.GameRule', return_value=game_rule),
            patch('game.world.world.JobManager.Simultaneous', side_effect=lambda run, players: run(players[0])),
            patch.object(HasSetup, 'IsType', side_effect=lambda face: face is cameo),
            patch.object(PlayerCard, 'IsType', side_effect=lambda face: face is cameo),
            patch.object(Worlds, 'GetAllMainSchemes', return_value=[Mock()]),
            patch.object(Worlds, 'GetAllVillains', return_value=[]),
            patch.object(Message, 'TextRender'),
            patch.object(Message, 'WhenGameInitialize'),
            patch.object(Message, 'WhenGameBeginSetup', return_value=Mock(
                skip_put_villain_into_play=True, skip_create_encounter_deck=True,
            )),
            patch.object(Message, 'WhenCampaignSetup'),
            patch.object(Message, 'WhenPlayerResolveMulligans', return_value=mulligan),
            patch.object(Message, 'WhenGameWouldBegin'),
        ):
            World.Initialize(world)

        self.assertEqual(sequence.mock_calls, [
            call.put_cameo_into_play(game_rule),
            call.draw('Max', game_rule),
            call.mulligan(mulligan),
            call.resolve_identity(False),
            call.resolve_cameo(False),
        ])

    def test_setup_cards_put_into_play_honors_set_aside_source_without_prompting(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from game.operate.setup_cards import SetupCards
        from game.operate.worlds import Worlds
        from game.operate.search_internal import SearchInternal

        class FakeFace:
            def __init__(self):
                self.card = SimpleNamespace(face=self)
            def PutIntoPlay(self, *args, **kwargs):
                return True

        fake_face = FakeFace()
        fake_effect = SimpleNamespace(world=SimpleNamespace(GetFirstPlayer=lambda: object()))

        with patch.object(Worlds, 'GetSetAsideAreaCards', return_value=[fake_face]) as get_set_aside, \
             patch.object(SearchInternal, 'FindCards', side_effect=AssertionError('generic search should not be used')):
            result = SetupCards.PutIntoPlay(
                fake_effect,
                name='Ultron Drones',
                card_type=__import__('game.card.face.card_type', fromlist=['Environment']).Environment,
                from_where=['SetAside'],
            )

        self.assertIs(result, fake_face)
        get_set_aside.assert_called_once()

    def test_setup_callbacks_force_double_sided_set_aside_cards_to_intended_face(self):
        from types import SimpleNamespace
        from importlib import import_module
        from unittest.mock import patch

        class _StopAfterCapture(Exception):
            pass

        class FakeThis:
            def CastTo(self, _type):
                return self

        class FakeVillain:
            def __init__(self):
                self.card = SimpleNamespace(
                    area=SimpleNamespace(
                        flags=SimpleNamespace(is_set_aside=True)
                    )
                )

            def PutIntoPlay(self, *_args, **_kwargs):
                return True

        fake_effect = SimpleNamespace(this=FakeThis(), world=SimpleNamespace())
        fake_message = SimpleNamespace()

        cases = [
            {
                'module_path': 'cards.pack.trors.red_skull.04128a',
                'calls': [
                    {
                        'card_ids': ['04139'],
                        'from_where': ['SetAside'],
                    }
                ],
            },
            {
                'module_path': 'cards.pack.gob.risky_business.02004a',
                'calls': [
                    {
                        'card_ids': ['02006a', '02006b'],
                        'from_where': ['SetAside'],
                        'flip_to_name': 'Criminal Enterprise',
                    }
                ],
            },
            {
                'module_path': 'cards.pack.aos.batroc.50087a',
                'calls': [
                    {
                        'card_ids': ['50090a', '50090b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'LOW',
                    }
                ],
                'extra_patches': lambda module: [
                    patch.object(module.SetupCards, 'SetAsideCards', return_value=[])
                ],
            },
            {
                'module_path': 'cards.pack.gmw.collector_2.16082a',
                'calls': [
                    {
                        'card_ids': ['16085a', '16085b'],
                        'from_where': ['SetAside'],
                        'flip_to_name': 'Library Labyrinth',
                    }
                ],
            },
            {
                'module_path': 'cards.pack.mojo.magog.39002a',
                'calls': [
                    {
                        'card_ids': ['39003a', '39003b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'BOOING CROWD',
                    },
                    {
                        'card_ids': ['39004a', '39004b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'BOOING CROWD',
                    },
                ],
            },
            {
                'module_path': 'cards.pack.mojo.mojo.39025a',
                'calls': [
                    {
                        'card_ids': ['39026a', '39026b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'SPINNING',
                    }
                ],
            },
            {
                'module_path': 'cards.pack.mts.the_tower_defense.21099a',
                'when_names': ['WhenCardRevealed'],
                'calls': [
                    {
                        'card_ids': ['21100a', '21100b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'STRONGHOLD',
                    }
                ],
            },
            {
                'module_path': 'cards.pack.mut_gen.sabretooth.32063a',
                'calls': [
                    {
                        'card_ids': ['32065a', '32065b'],
                        'from_where': ['SetAside'],
                        'flip_to_name': 'Find the Senator',
                    }
                ],
            },
            {
                'module_path': 'cards.pack.sm.sinister_six.27100a',
                'calls': [
                    {
                        'card_ids': ['27102a', '27102b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'TRAP!',
                    }
                ],
                'extra_patches': lambda module: [
                    patch.object(module.Worlds, 'GetFirstPlayer', return_value=object()),
                    patch.object(module.Worlds, 'GetSetAsideAreaCards', return_value=[FakeVillain(), FakeVillain(), FakeVillain()]),
                    patch.object(module.Worlds, 'GetPlayerNum', return_value=2),
                    patch.object(module.Worlds, 'GetVillains', return_value=[]),
                    patch.object(module.Villain, 'IsType', return_value=True),
                    patch.object(module.Rand, 'RandomChoice', side_effect=lambda seq, _effect: seq[0]),
                    patch.object(module, 'PlaceActiveCounterOnLowestActivationOrder', return_value=None),
                ],
            },
            {
                'module_path': 'cards.pack.sm.venom.27076a',
                'calls': [
                    {
                        'card_ids': ['27077a', '27077b'],
                        'from_where': ['SetAside'],
                        'flip_to_trait': 'QUIET',
                    }
                ],
            },
        ]

        for case in cases:
            module = import_module(case['module_path'])
            when_names = case.get('when_names', ['WhenCardSetup'])
            setup_abilities = [ab for ab in module.GetAbilities() if ab.when.__name__ in when_names]
            self.assertTrue(setup_abilities, msg=f"No matching setup/reveal ability in {case['module_path']}")
            operation = setup_abilities[0].operation

            captured_calls = []
            expected_calls = case['calls']

            def capture_put_into_play(*args, **kwargs):
                captured_calls.append((args, kwargs))
                if len(captured_calls) >= len(expected_calls):
                    raise _StopAfterCapture()
                return SimpleNamespace(FlipTo=lambda *_a, **_k: None)

            patchers = [
                patch.object(module.SetupCards, 'PutIntoPlay', side_effect=capture_put_into_play),
                patch.object(module.SetupCards, 'SetAsideCards', return_value=[]),
                patch.object(module.SetupCards, 'AttachTo', return_value=None),
                patch.object(module.SetupCards, 'Reveal', return_value=None),
                patch.object(module.Worlds, 'FindVillain', return_value=object()),
                patch.object(module.Worlds, 'GetFirstPlayer', return_value=object()),
                patch.object(module.Worlds, 'GetPlayers', return_value=[]),
                patch.object(module.Worlds, 'IsExpert', return_value=False),
            ]
            if 'extra_patches' in case:
                patchers.extend(case['extra_patches'](module))

            with patchers[0], patchers[1], patchers[2], patchers[3], patchers[4], patchers[5], patchers[6], patchers[7]:
                extra_contexts = patchers[8:]
                if extra_contexts:
                    from contextlib import ExitStack
                    with ExitStack() as stack:
                        for p in extra_contexts:
                            stack.enter_context(p)
                        try:
                            operation(fake_effect, fake_message)
                        except _StopAfterCapture:
                            pass
                else:
                    try:
                        operation(fake_effect, fake_message)
                    except _StopAfterCapture:
                        pass

            self.assertEqual(
                len(captured_calls),
                len(expected_calls),
                msg=f"Unexpected SetupCards.PutIntoPlay call count in {case['module_path']}"
            )

            for idx, expected in enumerate(expected_calls):
                _args, kwargs = captured_calls[idx]
                self.assertIn('finder', kwargs, msg=f"Missing finder in call {idx + 1} ({case['module_path']})")
                finder = kwargs['finder']
                self.assertEqual(getattr(finder, 'card_ids', []), expected['card_ids'])
                if 'from_where' in expected:
                    self.assertEqual(kwargs.get('from_where'), expected['from_where'])
                if 'flip_to_name' in expected:
                    self.assertEqual(kwargs.get('flip_to_name'), expected['flip_to_name'])
                if 'flip_to_trait' in expected:
                    self.assertEqual(kwargs.get('flip_to_trait'), expected['flip_to_trait'])

    def test_final_card_type_matching_allows_leadership_event_target_selection(self):
        from cards.database import CardsDB
        from game.card.card_finder import CardFinder
        from game.card.face.card_type import Event

        CardsDB.Initialize()
        paper = CardsDB.FindCardPaper('01069')
        face = Event(paper)
        face.Initialize(0)

        self.assertTrue(face.IsTypeOld(Event))
        self.assertTrue(CardFinder(card_type=Event).Check(face, None))
        self.assertTrue(CardFinder(card_type=Event, card_class='Leadership').Check(face, None))

    def test_message_to_player_accepts_runtime_player_instance_even_if_alias_is_stale(self):
        import game.player as player_module
        from game.message.message_type import TriggerNonePlayerMessage
        from game.player.player import Player

        class FakeController:
            def __init__(self):
                self.manager = None

        class FakeScene:
            def __init__(self):
                self.players = [type('PlayerInfo', (), {'name': 'Alpha', 'hero': ['31002a'], 'hero_deck': [], 'obligations': [], 'nemesis_set': [], 'player_deck': []})()]
                self.campaign = type('Campaign', (), {'campaign_log': {}})()

        old_player_alias = player_module.Player
        stale_alias = type('Player', (), {})
        try:
            player_module.Player = stale_alias
            world = __import__('game.world.world', fromlist=['World']).World
            # Build the minimal runtime object needed by the message assertion.
            scene = FakeScene()
            world_obj = world(scene, [FakeController()])
            runtime_player = Player('Alpha', world_obj.controller_manager, 0, world_obj)
            message = TriggerNonePlayerMessage(runtime_player, world=world_obj)
            self.assertIs(message.GetToPlayer(), runtime_player)
            self.assertTrue(message.IsToPlayer())
        finally:
            player_module.Player = old_player_alias

    def test_after_unit_attack_unit_get_to_player_ignores_card_specific_assertion(self):
        from types import SimpleNamespace

        message = object.__new__(__import__('game.message.sender.sender_damage', fromlist=['Message']).Message.AfterUnitAttackUnit)
        message.attacked_you = object()
        message.by_effect = SimpleNamespace(
            this=SimpleNamespace(paper=SimpleNamespace(card_id='99999')),
            world=SimpleNamespace(GetCurrentPlayer=lambda: 'fallback_player'))

        self.assertEqual(message.GetToPlayer(), 'fallback_player')

    def test_canbe_confused_uses_runtime_buff_symbol(self):
        from game.card.face.attribute.can_status import CanStatus

        status = object.__new__(CanStatus)
        status.IsInPlay = lambda: True
        status.IsStalwart = lambda: False
        status.IsConfused = lambda: False
        status.GetBuff = lambda _buff: False

        self.assertTrue(status.CanbeConfused())

    def test_status_card_uses_runtime_symbol_namespace(self):
        from cards.paper import Paper
        from game.card.face.card_type.card_status import StatusCard

        paper = Paper('status-1', '', 'Status', False, 'Confused', '', {}, [], '', '', '')
        card = StatusCard(paper)

        self.assertEqual(card.symbol_name, __import__('game.render.symbol', fromlist=['Symbol']).Symbol.confused)

    def test_zero_defense_is_hidden_for_cards_without_defense_value(self):
        from types import SimpleNamespace
        from game.card.face.attribute.can_defense import HasDefense

        face = object.__new__(HasDefense)
        face.info_dict = ['defense']
        face.printed_defense = 0
        face.card = SimpleNamespace(area=SimpleNamespace(GetOwner=lambda: SimpleNamespace(IsPlayer=lambda: False)))
        face.GetKeyword = lambda _key: 0
        face.GetBuff = lambda _buff: False
        face.consider_as = ""

        self.assertNotIn('defense', face.GetInfoDict())

    def test_discard_until_stops_at_first_matching_ally(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from game.deck.deck import Deck2

        class FakeFace:
            def __init__(self, name, deck, *, is_ally=False):
                self.name = name
                self.deck = deck
                self.is_ally = is_ally
                self.discarded = False
            def IsName(self, name):
                return self.name == name
            def IsSubName(self, name):
                return False
            def HasTrait(self, *traits):
                return False
            def IsTypeOld(self, card_type):
                return self.is_ally and issubclass(card_type, FakeAlly)
            def DiscardInternal(self, by_effect):
                self.discarded = True
                self.deck.cards = [c for c in self.deck.cards if c is not self]

        class FakeAlly(FakeFace):
            def __init__(self, name, deck):
                super().__init__(name, deck, is_ally=True)

        deck = object.__new__(Deck2)
        deck.flags = SimpleNamespace(is_deck=True, is_discards=False, is_player_deck=False)
        deck.cards = []
        energy = FakeFace('Energy', deck)
        ally = FakeAlly('Professor X', deck)
        later = FakeFace('Later', deck)
        deck.cards = [later, ally, energy]
        deck.Get = lambda from_top=False: list(reversed(deck.cards)) if from_top else list(deck.cards)
        deck.GetSize = lambda: len(deck.cards)

        with patch('game.message.Message.AfterCardsMoved') as after_cards_moved:
            after_cards_moved.return_value.Send = lambda: None
            found, other_faces = deck.DiscardUntil(object(), name=None, trait=None, card_type=FakeAlly)

        self.assertIs(found, ally)
        self.assertEqual([face.name for face in other_faces], ['Energy'])
        self.assertTrue(ally.discarded)
        self.assertFalse(later.discarded)

    def test_discard_until_returns_last_matching_ally(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from game.deck.deck import Deck2

        class FakeFace:
            def __init__(self, name, deck, *, is_ally=False):
                self.name = name
                self.deck = deck
                self.is_ally = is_ally
                self.discarded = False
            def IsName(self, name):
                return self.name == name
            def IsSubName(self, name):
                return False
            def HasTrait(self, *traits):
                return False
            def IsTypeOld(self, card_type):
                return self.is_ally and issubclass(card_type, FakeAlly)
            def DiscardInternal(self, by_effect):
                self.discarded = True
                self.deck.cards = [c for c in self.deck.cards if c is not self]

        class FakeAlly(FakeFace):
            def __init__(self, name, deck):
                super().__init__(name, deck, is_ally=True)

        deck = object.__new__(Deck2)
        deck.flags = SimpleNamespace(is_deck=True, is_discards=False, is_player_deck=False)
        deck.cards = []
        ally = FakeAlly('Professor X', deck)
        deck.cards = [ally]
        deck.Get = lambda from_top=False: list(deck.cards)
        deck.GetSize = lambda: len(deck.cards)

        with patch('game.message.Message.AfterCardsMoved') as after_cards_moved:
            after_cards_moved.return_value.Send = lambda: None
            found, other_faces = deck.DiscardUntil(object(), name=None, trait=None, card_type=FakeAlly)

        self.assertIs(found, ally)
        self.assertEqual(other_faces, [])
        self.assertTrue(ally.discarded)

    def test_discard_until_checks_top_card_before_discarding_it(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from game.deck.deck import Deck2

        class FakeFace:
            def __init__(self, name, deck, *, is_ally=False):
                self.name = name
                self.deck = deck
                self.is_ally = is_ally
                self.discarded = False
            def IsName(self, name):
                return self.name == name
            def IsSubName(self, name):
                return False
            def HasTrait(self, *traits):
                return False
            def IsTypeOld(self, card_type):
                return self.is_ally and issubclass(card_type, FakeAlly)
            def DiscardInternal(self, by_effect):
                self.discarded = True
                self.deck.cards = [c for c in self.deck.cards if c is not self]

        class FakeAlly(FakeFace):
            def __init__(self, name, deck):
                super().__init__(name, deck, is_ally=True)

        deck = object.__new__(Deck2)
        deck.flags = SimpleNamespace(is_deck=True, is_discards=False, is_player_deck=False)
        deck.cards = []
        other = FakeFace('Energy', deck)
        ally = FakeAlly('Professor X', deck)
        later = FakeFace('Later', deck)
        deck.cards = [later, ally, other]
        deck.Get = lambda from_top=False: list(reversed(deck.cards)) if from_top else list(deck.cards)
        deck.GetSize = lambda: len(deck.cards)

        with patch('game.message.Message.AfterCardsMoved') as after_cards_moved:
            after_cards_moved.return_value.Send = lambda: None
            found, other_faces = deck.DiscardUntil(object(), name=None, trait=None, card_type=FakeAlly)

        self.assertIs(found, ally)
        self.assertEqual([face.name for face in other_faces], ['Energy'])
        self.assertTrue(ally.discarded)
        self.assertTrue(other.discarded)
        self.assertFalse(later.discarded)

    def test_web_undo_rejects_repeated_requests_until_live_prompt(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import Mock

        from engine.device.web.server.server_sync import GameServerSync

        server = GameServerSync()
        state = Mock()
        state.IsRunningNewGame.return_value = False
        previous_world = SimpleNamespace(game_over=SimpleNamespace(
            is_game_over=True, is_game_exit_or_undo=False))
        skip = SimpleNamespace(is_skipping=False, skip_to=0)
        console = SimpleNamespace(debug_cmds='', debug_break=False, SetCommand=Mock())
        manager = SimpleNamespace(console=console, skip=skip, replay=SimpleNamespace(is_updated=False))
        game = SimpleNamespace(state=state, world=previous_world, controller_manager=manager)
        controller = SimpleNamespace(game=game, world=previous_world, manager=manager)
        device_manager = SimpleNamespace(asking_players=[], controllers=[controller], ExitWait=Mock())
        server.SetManager(device_manager)
        request = SimpleNamespace(rel_url=SimpleNamespace(query={}, query_string='/undo action'), query={})

        first_response = asyncio.run(server.handle_debug_command(request))
        self.assertEqual(first_response.status, 200)
        self.assertEqual(first_response.headers['X-Undo-Request-Id'], '1')

        state.IsRunningNewGame.return_value = True
        self.assertEqual(asyncio.run(server.handle_debug_command(request)).status, 409)
        state.IsRunningNewGame.return_value = False
        self.assertEqual(asyncio.run(server.handle_debug_command(request)).status, 409)

        game.world = SimpleNamespace(game_over=SimpleNamespace(
            is_game_over=False, is_game_exit_or_undo=False))
        skip.is_skipping = True
        self.assertEqual(asyncio.run(server.handle_debug_command(request)).status, 409)
        skip.is_skipping = False
        self.assertEqual(asyncio.run(server.handle_debug_command(request)).status, 409)
        console.SetCommand.assert_called_once()

        device_manager.asking_players = [0]
        final_response = asyncio.run(server.handle_debug_command(request))
        self.assertEqual(final_response.status, 200)
        self.assertEqual(final_response.headers['X-Undo-Request-Id'], '2')

    def test_undo_keeps_only_the_last_valid_history(self):
        from types import SimpleNamespace

        class DummySkip:
            def __init__(self):
                self.skip_to = 0
            def SetSkipTo(self, value):
                self.skip_to = value

        replay = SimpleNamespace(history_inputs=[1, 2, 3, 4], current_step_id=4, replay_step_id=4, is_updated=False, calculated_crc=[])
        replay.Clear = lambda: None
        replay.SetReplayInputs = lambda inputs: setattr(replay, 'replay_inputs', list(inputs))
        replay.Clean = lambda: None
        game = SimpleNamespace()
        game.controller_manager = SimpleNamespace(
            replay=replay,
            skip=DummySkip(),
        )
        game.scene = SimpleNamespace(inputs=[1, 2, 3, 4])
        game.state = SimpleNamespace(SetStartState=lambda _state: None)
        game.ApplyHistoryInput = lambda: None

        session = __import__('game.game_run.game_session', fromlist=['GameSession']).GameSession(game)
        session.world = SimpleNamespace(game_over=SimpleNamespace(SetUndo=lambda: None))
        session.ExitWait = lambda: None

        session.Undo(1)

        self.assertEqual(game.controller_manager.replay.history_inputs, [1, 2, 3])
        self.assertEqual(game.controller_manager.replay.current_step_id, 3)
        self.assertEqual(game.controller_manager.replay.replay_step_id, 3)
        self.assertEqual(game.scene.inputs, [1, 2, 3])
        self.assertEqual(game.controller_manager.skip.skip_to, 3)

    def test_undo_skips_trailing_undo_debug_operations(self):
        from types import SimpleNamespace

        class DummySkip:
            def __init__(self):
                self.skip_to = 0
            def SetSkipTo(self, value):
                self.skip_to = value

        def debug_op(cmd: str):
            return SimpleNamespace(effect=SimpleNamespace(id=f":{cmd}"))

        # Simulate replay history where queued undo commands were recorded.
        action_1 = SimpleNamespace(effect=SimpleNamespace(id="e1 real c1"))
        action_2 = SimpleNamespace(effect=SimpleNamespace(id="e2 real c2"))
        action_3 = SimpleNamespace(effect=SimpleNamespace(id="e3 real c3"))
        replay_history = [action_1, action_2, action_3, debug_op("/undo 1"), debug_op("/undo 1")]

        replay = SimpleNamespace(
            history_inputs=replay_history,
            current_step_id=len(replay_history),
            replay_step_id=len(replay_history),
            is_updated=False,
            calculated_crc=[],
        )
        replay.Clear = lambda: None
        replay.SetReplayInputs = lambda inputs: setattr(replay, 'replay_inputs', list(inputs))
        replay.Clean = lambda: None

        game = SimpleNamespace()
        game.controller_manager = SimpleNamespace(
            replay=replay,
            skip=DummySkip(),
        )
        game.scene = SimpleNamespace(inputs=list(replay_history))
        game.state = SimpleNamespace(SetStartState=lambda _state: None)
        game.ApplyHistoryInput = lambda: None

        session = __import__('game.game_run.game_session', fromlist=['GameSession']).GameSession(game)
        session.world = SimpleNamespace(game_over=SimpleNamespace(SetUndo=lambda: None))
        session.ExitWait = lambda: None

        session.Undo(1)

        # One real action is undone (3 -> 2), and trailing undo commands are removed.
        self.assertEqual(game.controller_manager.replay.current_step_id, 2)
        self.assertEqual(game.controller_manager.replay.replay_step_id, 2)
        self.assertEqual(game.controller_manager.replay.history_inputs, [action_1, action_2])
        self.assertEqual(game.scene.inputs, [action_1, action_2])
        self.assertEqual(game.controller_manager.skip.skip_to, 2)

    def test_undo_last_action_walks_back_across_grouped_operations(self):
        from types import SimpleNamespace

        class DummySkip:
            def __init__(self):
                self.skip_to = 0
            def SetSkipTo(self, value):
                self.skip_to = value

        def operation(name: str, starts_undo_action: bool=False):
            return SimpleNamespace(
                effect=SimpleNamespace(id=name),
                starts_undo_action=starts_undo_action,
            )

        setup = operation("setup")
        action_1 = operation("action-1", starts_undo_action=True)
        action_1_target = operation("action-1-target")
        action_2 = operation("action-2", starts_undo_action=True)
        action_2_payment = operation("action-2-payment")
        history = [setup, action_1, action_1_target, action_2, action_2_payment]

        replay = SimpleNamespace(
            history_inputs=history,
            current_step_id=len(history),
            replay_step_id=len(history),
            is_updated=False,
            calculated_crc=[],
        )
        replay.Clear = lambda: None
        replay.SetReplayInputs = lambda inputs: setattr(replay, 'replay_inputs', list(inputs))
        game = SimpleNamespace(
            controller_manager=SimpleNamespace(replay=replay, skip=DummySkip()),
            scene=SimpleNamespace(inputs=list(history)),
            state=SimpleNamespace(SetStartState=lambda _state: None),
            ApplyHistoryInput=lambda: None,
        )
        session = __import__('game.game_run.game_session', fromlist=['GameSession']).GameSession(game)
        session.world = SimpleNamespace(game_over=SimpleNamespace(SetUndo=lambda: None))
        session.ExitWait = lambda: None

        session.UndoLastAction()
        self.assertEqual(replay.history_inputs, [setup, action_1, action_1_target])

        session.UndoLastAction()
        self.assertEqual(replay.history_inputs, [setup])

    def test_undo_last_action_falls_back_for_legacy_history(self):
        from types import SimpleNamespace

        history = [SimpleNamespace(effect=SimpleNamespace(id=name)) for name in ("one", "two")]
        replay = SimpleNamespace(
            history_inputs=history,
            current_step_id=2,
            replay_step_id=2,
            is_updated=False,
            calculated_crc=[],
        )
        replay.Clear = lambda: None
        replay.SetReplayInputs = lambda inputs: setattr(replay, 'replay_inputs', list(inputs))
        skip = SimpleNamespace(SetSkipTo=lambda value: setattr(skip, 'skip_to', value), skip_to=0)
        game = SimpleNamespace(
            controller_manager=SimpleNamespace(replay=replay, skip=skip),
            scene=SimpleNamespace(inputs=list(history)),
            state=SimpleNamespace(SetStartState=lambda _state: None),
            ApplyHistoryInput=lambda: None,
        )
        session = __import__('game.game_run.game_session', fromlist=['GameSession']).GameSession(game)
        session.world = SimpleNamespace(game_over=SimpleNamespace(SetUndo=lambda: None))
        session.ExitWait = lambda: None

        session.UndoLastAction()

        self.assertEqual(replay.history_inputs, history[:1])

    def test_legacy_undo_one_command_uses_action_undo(self):
        from types import SimpleNamespace
        from engine import Engine
        from game.cheat.cheat import Cheat

        calls = []
        game = SimpleNamespace(
            controller_manager=SimpleNamespace(
                replay=SimpleNamespace(current_step_id=12),
            ),
            scene=SimpleNamespace(
                step=[],
                SetMetadataList=lambda _key, _value: None,
            ),
            session=SimpleNamespace(
                UndoLastAction=lambda: calls.append("action"),
                Undo=lambda _count: self.fail("/undo 1 must not use raw operation undo"),
            ),
        )
        old_game = getattr(Engine, "game", None)
        had_game = hasattr(Engine, "game")
        try:
            Engine.game = game
            handled = Cheat.PreDebugExec("/undo 1", None)
        finally:
            if had_game:
                Engine.game = old_game
            else:
                del Engine.game

        self.assertTrue(handled)
        self.assertEqual(calls, ["action"])

    def test_auto_undo_target_uses_latest_action_checkpoint(self):
        from types import SimpleNamespace
        from engine.controller.module.undo import UndoModule

        manager = SimpleNamespace(
            replay=SimpleNamespace(current_step_id=2262),
            last_turn_start_step_id=2000,
            skip=SimpleNamespace(is_skipping=False),
        )
        undo = UndoModule(manager)
        undo.last_step = 2239

        target_step, used_fallback = undo.GetAutoUndoTargetStep(2262)

        self.assertEqual(target_step, 2239)
        self.assertFalse(used_fallback)

    def test_auto_undo_target_ignores_turn_start_checkpoint(self):
        from types import SimpleNamespace
        from engine.controller.module.undo import UndoModule

        manager = SimpleNamespace(
            replay=SimpleNamespace(current_step_id=2262),
            last_turn_start_step_id=2238,
            skip=SimpleNamespace(is_skipping=False),
        )
        undo = UndoModule(manager)

        # No recent action checkpoint exists.
        undo.last_step = 0

        target_step, used_fallback = undo.GetAutoUndoTargetStep(2262)

        self.assertEqual(target_step, 2261)
        self.assertTrue(used_fallback)

    def test_auto_undo_target_falls_back_when_checkpoints_are_stale(self):
        from types import SimpleNamespace
        from engine.controller.module.undo import UndoModule

        manager = SimpleNamespace(
            replay=SimpleNamespace(current_step_id=1043),
            last_turn_start_step_id=929,
            skip=SimpleNamespace(is_skipping=False),
        )
        undo = UndoModule(manager)

        # Simulate stale checkpoint data after timeline changes.
        undo.last_step = 5000
        manager.last_turn_start_step_id = 5001

        target_step, used_fallback = undo.GetAutoUndoTargetStep(1043)

        self.assertEqual(target_step, 1042)
        self.assertTrue(used_fallback)

    def test_auto_undo_target_prefers_latest_action_checkpoint(self):
        from types import SimpleNamespace
        from engine.controller.module.undo import UndoModule

        manager = SimpleNamespace(
            replay=SimpleNamespace(current_step_id=1200),
            last_turn_start_step_id=0,
            skip=SimpleNamespace(is_skipping=False),
        )
        undo = UndoModule(manager)

        # Simulate a newer checkpoint and an older player-turn checkpoint.
        undo.last_step = 1198
        undo.last_player_turn_step = 1195

        target_step, used_fallback = undo.GetAutoUndoTargetStep(1200)

        self.assertEqual(target_step, 1198)
        self.assertFalse(used_fallback)

    def test_auto_undo_target_ignores_checkpoint_before_current_turn(self):
        from types import SimpleNamespace
        from engine.controller.module.undo import UndoModule

        manager = SimpleNamespace(
            replay=SimpleNamespace(current_step_id=1606),
            last_turn_start_step_id=1588,
            skip=SimpleNamespace(is_skipping=False),
        )
        undo = UndoModule(manager)

        # Stale checkpoint from a previous turn should not be used.
        undo.last_step = 813
        undo.last_player_turn_step = 812

        target_step, used_fallback = undo.GetAutoUndoTargetStep(1606)

        self.assertEqual(target_step, 1605)
        self.assertTrue(used_fallback)

    def test_auto_undo_target_uses_last_step_when_no_player_turn_checkpoint(self):
        from types import SimpleNamespace
        from engine.controller.module.undo import UndoModule

        manager = SimpleNamespace(
            replay=SimpleNamespace(current_step_id=900),
            last_turn_start_step_id=0,
            skip=SimpleNamespace(is_skipping=False),
        )
        undo = UndoModule(manager)

        undo.last_step = 899
        undo.last_player_turn_step = 0

        target_step, used_fallback = undo.GetAutoUndoTargetStep(900)

        self.assertEqual(target_step, 899)
        self.assertFalse(used_fallback)

    def test_auto_selected_effect_updates_undo_checkpoint(self):
        from types import SimpleNamespace
        import game.player.action.player_action as player_action_module
        from game.player.action.player_action import PlayerAction
        from engine import Engine

        class DummyPlayer(PlayerAction):
            def __init__(self):
                self.world = SimpleNamespace(is_game_over=False)
                self.is_eliminated = False

            def GetPlayer(self):
                return self

            def ResolveEffect(self, effect, message):
                return True

        class FakeMessageType:
            class WhenPlayerInTurn:
                pass
            class WhenPlayerChooseAbility:
                pass
            class WhenUnitBeingAttack:
                pass
            class WhenPlayerRevealCard:
                pass

        class FakePhase:
            class State:
                PlayerTurnEnd = "PlayerTurnEnd"
                EnemyActivation = "EnemyActivation"
                RevealsEncounterCards = "RevealsEncounterCards"
                ResolveMulligans = "ResolveMulligans"

        undo_calls = []
        pushed_operations = []
        undo = SimpleNamespace(
            PushNewStep=lambda step: undo_calls.append(("push", step)),
            UpdateLastStep=lambda: undo_calls.append(("update", None)),
        )
        replay = SimpleNamespace(
            current_step_id=77,
            calculated_crc=["crc"],
            Push=lambda operation: pushed_operations.append(operation) or setattr(replay, "current_step_id", replay.current_step_id + 1),
        )
        skip = SimpleNamespace(
            skip_to=0,
            SetIsSkipping=lambda _skip: False,
        )
        stats = SimpleNamespace(RecordValue=lambda *_args: None)
        Engine.game = SimpleNamespace(controller_manager=SimpleNamespace(undo=undo, replay=replay, skip=skip), statistics=stats)

        effect = SimpleNamespace(
            context=SimpleNamespace(
                only_work_when_no_other_options=False,
                target_range=(0, 0),
                all_legal_targets=[],
                targets_internal=[],
                paid_this_res_effects=[],
            ),
            targets=[],
            must_choose=False,
            ability=SimpleNamespace(
                is_play=False,
                flags=SimpleNamespace(is_delay_ability=False),
            ),
            this=SimpleNamespace(
                IsLikeInHand=lambda: False,
                card=SimpleNamespace(area=SimpleNamespace(flags=SimpleNamespace(is_processing=False))),
            ),
            GetReplayText=lambda: "e1 auto c1",
            IsName=lambda _name: False,
        )

        message_world = SimpleNamespace(
            is_game_over=False,
            phase=SimpleNamespace(state="Other"),
            render=SimpleNamespace(PresentForceNoWait=lambda: None),
        )
        message = FakeMessageType.WhenPlayerInTurn()
        message.world = message_world
        message.GetReplayText = lambda: "WhenPlayerInTurn"

        old_message = player_action_module.Message
        try:
            player_action_module.Message = FakeMessageType
            import game.world.world as world_module
            old_phase = world_module.Phase
            world_module.Phase = FakePhase
            try:
                player = DummyPlayer()
                selected, is_cheating = player.ChoiceAndSpellEffect([effect], message, priority="Forced" , forced=True)
            finally:
                world_module.Phase = old_phase
        finally:
            player_action_module.Message = old_message

        self.assertIs(selected, effect)
        self.assertFalse(is_cheating)
        self.assertEqual(undo_calls, [("push", 78), ("update", None)])
        self.assertEqual(len(pushed_operations), 1)

    def test_auto_selected_effect_updates_undo_checkpoint_in_non_turn_contexts(self):
        from types import SimpleNamespace
        import game.player.action.player_action as player_action_module
        from game.player.action.player_action import PlayerAction
        from engine import Engine

        class DummyPlayer(PlayerAction):
            def __init__(self):
                self.world = SimpleNamespace(is_game_over=False)
                self.is_eliminated = False

            def GetPlayer(self):
                return self

            def ResolveEffect(self, effect, message):
                return True

        class FakeMessageType:
            class WhenPlayerInTurn:
                pass
            class WhenPlayerChooseAbility:
                pass
            class WhenUnitBeingAttack:
                pass
            class WhenPlayerRevealCard:
                pass
            class Other:
                pass

        class FakePhase:
            class State:
                PlayerTurnEnd = "PlayerTurnEnd"
                EnemyActivation = "EnemyActivation"
                RevealsEncounterCards = "RevealsEncounterCards"
                ResolveMulligans = "ResolveMulligans"

        effect = SimpleNamespace(
            context=SimpleNamespace(
                only_work_when_no_other_options=False,
                target_range=(0, 0),
                all_legal_targets=[],
                targets_internal=[],
                paid_this_res_effects=[],
            ),
            targets=[],
            must_choose=False,
            ability=SimpleNamespace(
                is_play=False,
                flags=SimpleNamespace(is_delay_ability=False),
            ),
            this=SimpleNamespace(
                IsLikeInHand=lambda: False,
                card=SimpleNamespace(area=SimpleNamespace(flags=SimpleNamespace(is_processing=False))),
            ),
            GetReplayText=lambda: "e2 auto c2",
            IsName=lambda _name: False,
        )

        cases = [
            (FakePhase.State.PlayerTurnEnd, FakeMessageType.Other),
            (FakePhase.State.EnemyActivation, FakeMessageType.WhenUnitBeingAttack),
            (FakePhase.State.RevealsEncounterCards, FakeMessageType.WhenPlayerRevealCard),
            (FakePhase.State.ResolveMulligans, FakeMessageType.Other),
        ]

        old_message = player_action_module.Message
        old_game = getattr(Engine, "game", None)
        try:
            player_action_module.Message = FakeMessageType
            import game.world.world as world_module
            old_phase = world_module.Phase
            world_module.Phase = FakePhase
            try:
                for phase_state, message_type in cases:
                    undo_calls = []
                    pushed_operations = []
                    undo = SimpleNamespace(
                        PushNewStep=lambda step, calls=undo_calls: calls.append(("push", step)),
                        UpdateLastStep=lambda calls=undo_calls: calls.append(("update", None)),
                    )
                    replay = SimpleNamespace(
                        current_step_id=88,
                        calculated_crc=["crc"],
                        Push=lambda operation, calls=pushed_operations: calls.append(operation) or setattr(replay, "current_step_id", replay.current_step_id + 1),
                    )
                    skip = SimpleNamespace(
                        skip_to=0,
                        SetIsSkipping=lambda _skip: False,
                    )
                    stats = SimpleNamespace(RecordValue=lambda *_args: None)
                    Engine.game = SimpleNamespace(controller_manager=SimpleNamespace(undo=undo, replay=replay, skip=skip), statistics=stats)

                    message_world = SimpleNamespace(
                        is_game_over=False,
                        phase=SimpleNamespace(state=phase_state),
                        render=SimpleNamespace(PresentForceNoWait=lambda: None),
                    )
                    message = message_type()
                    message.world = message_world
                    message.GetReplayText = lambda: "AutoMessage"

                    player = DummyPlayer()
                    selected, is_cheating = player.ChoiceAndSpellEffect([effect], message, priority="Forced", forced=True)

                    self.assertIs(selected, effect)
                    self.assertFalse(is_cheating)
                    self.assertEqual(undo_calls, [("push", 89), ("update", None)])
                    self.assertEqual(len(pushed_operations), 1)
            finally:
                world_module.Phase = old_phase
        finally:
            Engine.game = old_game
            player_action_module.Message = old_message

    def test_auto_selected_effect_appends_replay_operation(self):
        from types import SimpleNamespace
        import game.player.action.player_action as player_action_module
        from game.player.action.player_action import PlayerAction
        from engine import Engine

        class DummyPlayer(PlayerAction):
            def __init__(self):
                self.world = SimpleNamespace(is_game_over=False)
                self.is_eliminated = False

            def GetPlayer(self):
                return self

            def ResolveEffect(self, effect, message):
                return True

        class FakeMessageType:
            class WhenPlayerInTurn:
                pass
            class WhenPlayerChooseAbility:
                pass
            class WhenUnitBeingAttack:
                pass
            class WhenPlayerRevealCard:
                pass
            class Other:
                pass

        pushed_operations = []

        replay = SimpleNamespace(
            current_step_id=120,
            calculated_crc=["crc"],
            Push=lambda operation: pushed_operations.append(operation) or setattr(replay, "current_step_id", replay.current_step_id + 1),
        )
        skip = SimpleNamespace(
            skip_to=0,
            SetIsSkipping=lambda _skip: False,
        )
        undo = SimpleNamespace(
            PushNewStep=lambda _step: None,
            UpdateLastStep=lambda: None,
        )
        stats = SimpleNamespace(RecordValue=lambda *_args: None)

        old_game = getattr(Engine, "game", None)
        old_message = player_action_module.Message
        try:
            Engine.game = SimpleNamespace(
                controller_manager=SimpleNamespace(undo=undo, replay=replay, skip=skip),
                statistics=stats,
            )
            player_action_module.Message = FakeMessageType

            effect = SimpleNamespace(
                context=SimpleNamespace(
                    only_work_when_no_other_options=False,
                    target_range=(0, 0),
                    all_legal_targets=[],
                    targets_internal=[],
                    paid_this_res_effects=[],
                ),
                targets=[],
                must_choose=False,
                ability=SimpleNamespace(
                    is_play=False,
                    flags=SimpleNamespace(is_delay_ability=False),
                ),
                this=SimpleNamespace(
                    IsLikeInHand=lambda: False,
                    card=SimpleNamespace(area=SimpleNamespace(flags=SimpleNamespace(is_processing=False))),
                ),
                GetReplayText=lambda: "e11 auto c11",
                IsName=lambda _name: False,
            )

            message = FakeMessageType.Other()
            message.world = SimpleNamespace(
                is_game_over=False,
                phase=SimpleNamespace(state="Other"),
                render=SimpleNamespace(PresentForceNoWait=lambda: None),
            )
            message.GetReplayText = lambda: "AutoMessage"

            player = DummyPlayer()
            selected, is_cheating = player.ChoiceAndSpellEffect([effect], message, priority="Forced", forced=True)

            self.assertIs(selected, effect)
            self.assertFalse(is_cheating)
            self.assertEqual(len(pushed_operations), 1)
            self.assertEqual(pushed_operations[0].step, 120)
            self.assertEqual(pushed_operations[0].event, "AutoMessage")
            self.assertEqual(pushed_operations[0].effect.id, "e11 auto c11")
            self.assertEqual(replay.current_step_id, 121)
        finally:
            Engine.game = old_game
            player_action_module.Message = old_message

    def test_choice_reprompts_when_required_target_is_missing(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from engine.controller.controller import Controller
        from engine.controller.module.skip import SkipModule
        from engine.lib import Json
        from game.render.descriptor.effect import EffectDescriptor
        from game.scene.replay.operation import CommandDescriptor, OperationDescriptor

        for from_replay in (False, True):
            with self.subTest(from_replay=from_replay):
                target = Mock()
                target.card.object_id = 10
                target.GetReplayText.return_value = 'c10 scheme'
                targets = []
                effect = Mock(object_id=6, targets=targets)
                effect.this.card.object_id = 1
                effect.this.paper.card_id = '18001a'
                effect.Render.return_value = EffectDescriptor(6, 'THW', 1, 1, [10], [1, 1], {}, '', (0, 0), [], '', False)
                effect.GetReplayText.return_value = 'e6 THW c1 18001a'
                effect.context = SimpleNamespace(target_range=(1, 1), all_legal_targets=[target],
                                                 targets_internal=targets, paid_this_res_effects=[])
                message = Mock(name='WhenPlayerInTurn', prompt=None)
                message.world.scene.is_puzzle = False
                message.world.is_game_over = False
                message.world.render.CalculateCRC.return_value = ['crc']
                invalid = CommandDescriptor('e6 THW c1 18001a')
                valid = Json.Dumps(CommandDescriptor('6', ['10']))
                skip = SkipModule()
                replay = Mock(current_step_id=3, replay_step_id=3, is_updated=False)
                replay.GetReplayOperation.return_value = (None, True)
                replies = [Json.Dumps(invalid), valid]
                if from_replay:
                    skip.SetSkipTo(4)
                    replay.GetReplayOperation.return_value = (OperationDescriptor(3, str(message), invalid), True)
                    replies = [valid]

                controller = Mock(player_id=1)
                controller.manager = SimpleNamespace(skip=skip, replay=replay, console=Mock())
                controller.manager.console.Execute.return_value = False
                controller.manager.console.TryBreak.return_value = False
                controller.game.state.is_running = True
                controller.world = message.world
                controller.input.GetInput.side_effect = replies
                with patch('engine.controller.controller.Log.FailedTrace', side_effect=AssertionError('Unexpected choice error')):
                    selected, interrupted = Controller.ChoiceOne(
                        controller, [effect], None, message, SimpleNamespace(name='Action'), False,
                    )

                self.assertIs(selected, effect)
                self.assertFalse(interrupted)
                self.assertEqual(selected.targets, [target])
                self.assertEqual(controller.input.GetInput.call_count, len(replies))
                message.world.render.ErrorOccurred.assert_not_called()
                replay.Push.assert_called_once()
                self.assertEqual(replay.Push.call_args.args[0].effect.targets, ['c10 scheme'])

    def test_replay_push_count_tracks_recorded_operations(self):
        from types import SimpleNamespace
        from engine.controller.module.replay import InputModule
        from game.scene.replay import OperationDescriptor, CommandDescriptor

        manager = SimpleNamespace(skip=SimpleNamespace(SetIsSkipping=lambda _value: None))
        replay = InputModule(manager)

        self.assertEqual(replay.push_count, 0)

        replay.Push(OperationDescriptor(0, "WhenPlayerInTurn", CommandDescriptor("1", [], []), ""))
        replay.Push(OperationDescriptor(1, "WhenUnitBeingAttack", CommandDescriptor("2", [], []), ""))

        self.assertEqual(replay.push_count, 2)
        self.assertEqual(replay.current_step_id, 2)
        self.assertEqual(replay.replay_step_id, 2)
        self.assertEqual(len(replay.history_inputs), 2)

    def test_replay_effect_remap_prefers_matching_card_side(self):
        from types import SimpleNamespace
        from game.scene.replay.operation import CommandDescriptor

        hero_effect = SimpleNamespace(
            object_id=101,
            this=SimpleNamespace(
                card=SimpleNamespace(object_id=49),
                paper=SimpleNamespace(card_id="21031a"),
            ),
            GetDisplayName=lambda remove_space=False: "Choose",
        )
        alter_ego_effect = SimpleNamespace(
            object_id=102,
            this=SimpleNamespace(
                card=SimpleNamespace(object_id=49),
                paper=SimpleNamespace(card_id="21031b"),
            ),
            GetDisplayName=lambda remove_space=False: "Choose",
        )

        matched = CommandDescriptor.FindNewEffectIdInternal(
            "e1 Choose c49 21031a",
            [alter_ego_effect, hero_effect],
        )

        self.assertEqual(matched, [101])

    def test_set_scene_resets_replay_state(self):
        from types import SimpleNamespace

        replay = SimpleNamespace(
            history_inputs=[1, 2, 3],
            replay_inputs=[1, 2, 3],
            current_step_id=3,
            replay_step_id=3,
            is_updated=True,
            calculated_crc=['x'],
        )
        replay.Clean = lambda: setattr(replay, 'history_inputs', []) or setattr(replay, 'current_step_id', 0) or setattr(replay, 'replay_step_id', 0) or setattr(replay, 'is_updated', False) or setattr(replay, 'calculated_crc', [])
        replay.SetReplayInputs = lambda inputs: setattr(replay, 'replay_inputs', list(inputs))
        game = SimpleNamespace(
            controller_manager=SimpleNamespace(replay=replay),
            state=SimpleNamespace(SetStartState=lambda _state: None),
        )
        session = __import__('game.game_run.game_session', fromlist=['GameSession']).GameSession(game)
        scene = SimpleNamespace(version='1.0', inputs=[9, 10])

        session.SetScene(scene, 'New')

        self.assertEqual(replay.current_step_id, 0)
        self.assertEqual(replay.replay_step_id, 0)
        self.assertEqual(replay.history_inputs, [])
        self.assertEqual(replay.replay_inputs, [9, 10])

    def test_load_defaults_to_replaying_all_saved_inputs(self):
        from types import SimpleNamespace
        from engine.controller.manager import ControllerManager

        class DummySkip:
            def __init__(self):
                self.skip_to = 0
                self.is_skipping = False
            def SetSkipTo(self, value):
                self.skip_to = value
            def SetIsSkipping(self, value):
                self.is_skipping = value

        manager = object.__new__(ControllerManager)
        manager.skip = DummySkip()
        scene = SimpleNamespace(inputs=[1, 2, 3], is_puzzle=False)
        state = SimpleNamespace(
            is_puzzle=False,
            is_in_testing=False,
            is_undo=False,
            is_new=False,
            is_load=True,
            is_replay=False,
        )

        manager.InitializeSkip(scene, state)

        self.assertEqual(manager.skip.skip_to, 3)
        self.assertTrue(manager.skip.is_skipping)

        manager.skip = DummySkip()
        manager.InitializeSkip(SimpleNamespace(inputs=[], is_puzzle=False), state)
        self.assertEqual(manager.skip.skip_to, 0)
        self.assertFalse(manager.skip.is_skipping)

    def test_present_force_no_wait_clears_skip_flag(self):
        from types import SimpleNamespace

        skip = SimpleNamespace(is_skipping=True, SetIsSkipping=lambda skip_value: setattr(skip, 'is_skipping', skip_value) or True)
        world = SimpleNamespace(controller_manager=SimpleNamespace(skip=skip))
        render = SimpleNamespace()
        render.PresentInternal = lambda *args, **kwargs: None
        world_render = __import__('game.world.world_render', fromlist=['WorldRender']).WorldRender(world)
        world_render.PresentInternal = lambda *args, **kwargs: None
        world_render.PresentForceNoWait()
        self.assertFalse(skip.is_skipping)

    def test_shuffle_with_discard_pile_forces_render_after_reset(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from game.deck.deck import Deck2

        class FakeDeck:
            def __init__(self, cards):
                self.cards = list(cards)
                self.flags = SimpleNamespace(is_deck=False, is_discards=False, is_player_deck=False)
            def Get(self, from_top=False):
                return list(self.cards)
            def GetSize(self):
                return len(self.cards)
            def GetFalse(self):
                return list(self.cards)
            def GetAll(self, from_top=False, include_removed=True):
                return list(self.cards)
            def Clear(self):
                self.cards.clear()
            def __bool__(self):
                return True

        deck = object.__new__(Deck2)
        discard = FakeDeck(['a', 'b'])
        deck.bind_discard_pile = discard
        deck.shuffle_with_discard_count = 0
        deck.flags = SimpleNamespace(is_deck=True, is_discards=False, is_player_deck=False)
        deck.process_after_shuffle = lambda _deck, _effect: None
        deck.world = SimpleNamespace(
            controller_manager=SimpleNamespace(skip=SimpleNamespace(is_skipping=False)),
            render=SimpleNamespace(PresentForceNoWait=lambda: None),
        )
        deck.ShuffleInternal = lambda by_effect, only_for_most_top=None: None

        with patch.object(deck.world.render, 'PresentForceNoWait', wraps=deck.world.render.PresentForceNoWait) as render_mock:
            with patch('game.operate.faces.Faces.MoveAllTo', return_value=['a', 'b']):
                with patch('game.message.Message.AfterDeckReset') as after_reset:
                    after_reset.return_value.Send = lambda: None
                    deck.ShuffleWithDiscardPile(False, object())

        render_mock.assert_called_once_with()

        deck.world.controller_manager.skip.is_skipping = True
        with patch.object(deck.world.render, 'PresentForceNoWait', wraps=deck.world.render.PresentForceNoWait) as render_mock:
            with patch('game.operate.faces.Faces.MoveAllTo', return_value=['a', 'b']):
                deck.ShuffleWithDiscardPile(False, object())

        render_mock.assert_not_called()

    def test_starting_max_one_per_deck(self):
        from game.card.face.attribute.has_starting import HasStarting

        class FakeDeck:
            def __init__(self, owner):
                self.owner = owner
                self.cards = []
            def GetAll(self):
                return self.cards

        class FakePlayer:
            def __init__(self):
                self.player_deck = FakeDeck(self)

        player = FakePlayer()
        start1 = object.__new__(HasStarting)
        start1.printed_starting = 1
        start1.GetControlByOrOwner = lambda: player
        existing = object.__new__(HasStarting)
        existing.printed_starting = 1
        player.player_deck.cards = [existing, start1]

        self.assertFalse(start1.CanIncludeInDeck(player))

    def test_min(self):
        self.RunCases("min_test_folder")

    def test_all(self):
        self.RunCases("all")

    def test_world_package_exports_real_class(self):
        import importlib
        import sys

        sys.modules.pop('game.world', None)
        sys.modules.pop('game.world.world', None)
        import game.world as world_pkg

        # Simulate the star-import path used during partial bootstrap; it must not
        # resolve to the placeholder type that would later fail with TypeError.
        namespace = {}
        exec('from game.world import *', namespace)

        world_type = namespace['World']
        self.assertEqual(world_type.__module__, 'game.world.world')
        self.assertTrue(callable(world_type))
        self.assertIs(world_type, importlib.import_module('game.world.world').World)

    def test_ability_type_placeholder_resolves_real_enum(self):
        namespace = {}
        exec('from core import *', namespace)

        ability_type = namespace['AbilityType']
        resolved_rule = ability_type.Rule
        self.assertEqual(resolved_rule.__class__.__name__, 'AbilityType')
        self.assertTrue(hasattr(resolved_rule, 'flags'))
        self.assertIs(resolved_rule, __import__('game.ability.ability_type', fromlist=['AbilityType']).AbilityType.Rule)

        timing_priority = namespace['TimingPriority']
        self.assertEqual(list(timing_priority), list(__import__('game.ability.ability_type', fromlist=['TimingPriority']).TimingPriority))
        self.assertIs(timing_priority.Rule, __import__('game.ability.ability_type', fromlist=['TimingPriority']).TimingPriority.Rule)

        final_type = namespace['FinalType']
        actual_final_type = __import__('game.card.face.base.final_type', fromlist=['FinalType']).FinalType
        self.assertTrue(isinstance(object.__new__(actual_final_type), final_type))
        self.assertTrue(issubclass(actual_final_type, final_type))

        has_cost = namespace['HasCost']
        self.assertTrue(hasattr(has_cost, 'IsType'))
        self.assertTrue(callable(has_cost.IsType))

    def test_ability_factory_star_import_resolves_runtime_factory(self):
        namespace = {}
        exec('from game.ability.factory import *', namespace)

        self.assertIn('AbilityFactory', namespace)
        self.assertIs(namespace['AbilityFactory'], __import__('game.ability.factory.ability_factory', fromlist=['AbilityFactory']).AbilityFactory)

    def test_pack_star_import_exposes_condition2_for_card_abilities(self):
        module = __import__('cards.pack.scw.scarlet_witch.15023', fromlist=['GetAbilities'])
        abilities = module.GetAbilities()
        self.assertTrue(abilities)
        self.assertTrue(hasattr(__import__('game.ability.condition.condition2', fromlist=['Condition2']).Condition2, 'ThisIsTrigger'))
        self.assertTrue(any(getattr(ability, 'conditions', None) for ability in abilities))

    def test_attribute_star_import_exposes_ability_factory(self):
        namespace = {}
        exec('from game.card.face.attribute import *', namespace)
        self.assertIn('AbilityFactory', namespace)
        self.assertIs(namespace['AbilityFactory'], __import__('game.ability.factory.ability_factory', fromlist=['AbilityFactory']).AbilityFactory)
        self.assertIs(namespace['HasCost'], __import__('game.card.face.attribute.has_cost', fromlist=['HasCost']).HasCost)
        self.assertTrue(callable(namespace['HasCost'].IsType))
        self.assertTrue(namespace['HasCost'].IsType(__import__('game.card.face.attribute.has_cost', fromlist=['HasCost']).HasCost))

    def test_has_uses_module_has_runtime_ability_factory(self):
        module = __import__('game.card.face.attribute.has_uses', fromlist=['HasUses'])
        self.assertIn('AbilityFactory', module.HasUses.GetAbilities.__code__.co_names)
        self.assertIn('game.ability.factory', module.HasUses.GetAbilities.__code__.co_names)

    def test_set_destroyed_after_uses_runtime_message_namespace(self):
        from types import SimpleNamespace
        from game.effect.effect import Effect

        effect = object.__new__(Effect)
        effect.is_temp = True
        effect.this = SimpleNamespace(effect=SimpleNamespace())
        effect.world = SimpleNamespace(round_id=0)
        effect.ability = SimpleNamespace(flags=SimpleNamespace())

        registered = []
        def register_temp(ability, unregister_after_exec=True):
            registered.append(ability)
            return []
        effect.this.effect.RegisterTemp = register_temp

        end_event = object()
        until_event = SimpleNamespace(end_event=end_event)
        until_event.pre_message = until_event
        effect.SetDestroyedAfter(False, until_after_event=until_event)

        condition = registered[-1].conditions[0]
        message = SimpleNamespace(CastTo=lambda cls: SimpleNamespace(pre_message=until_event))
        self.assertTrue(condition(effect, message))

    def test_effect_set_has_spell_in_phase_uses_runtime_trigger_message(self):
        from types import SimpleNamespace
        from game.effect.effect import Effect

        effect = object.__new__(Effect)
        effect.ability = SimpleNamespace(
            flags=SimpleNamespace(
                is_rule=False,
                is_statistics=False,
                is_interrupt=True,
                is_response=False,
                is_resource=False,
                is_when_completed=False,
                is_when_reveal=False,
                is_when_defeated=False,
                is_setup=False,
                is_boost=False,
                is_special=False,
                is_action=False,
                is_nonkeyword=False,
            ),
            when='test_event',
        )
        effect.context = SimpleNamespace(bind_message=None)
        effect.this = SimpleNamespace(effect=SimpleNamespace(global_effects=[], local_effects=[], given_effects=[]))
        effect.world = SimpleNamespace(rule=SimpleNamespace(disable_limit_once=False), stat=SimpleNamespace(RecordEffect=lambda *args, **kwargs: None, RecordEffectWithPlayer=lambda *args, **kwargs: None))
        effect.GetBindMessage = lambda event: SimpleNamespace(once_per_event_effects=[])

        self.assertIsNone(effect.SetHasSpellInPhase())

    def test_player_ask_uses_runtime_select_namespace(self):
        import game.player.model.player_ask as player_ask
        self.assertTrue(hasattr(player_ask, 'Select'))
        self.assertTrue(callable(player_ask.Select.From))

    def test_attack_module_uses_runtime_unused_binding(self):
        module = __import__('game.card.face.attribute.can_attack', fromlist=['AttackProperty'])
        self.assertTrue(hasattr(module, 'Unused'))
        self.assertIs(module.Unused, __import__('core', fromlist=['Unused']).Unused)

    def test_ability_defense_condition_uses_runtime_attacker_message_binding(self):
        from types import SimpleNamespace
        from game.ability.ability import Ability
        from game.ability.ability_type import AbilityType
        from game.message import Message

        ability = Ability(
            AbilityType.Interrupt,
            Message.WhenUnitWouldAttack,
            [],
            lambda effect, message: None,
        )
        ability.SetLabel('defense')
        ability.Initialize(SimpleNamespace())

        condition = next(c for c in ability.conditions if getattr(c, '__name__', '') == 'can_defense_attack')
        self.assertTrue(condition(SimpleNamespace(), SimpleNamespace(attacker=None)))

    def test_search_internal_uses_runtime_select_namespace(self):
        module = __import__('game.operate.search_internal', fromlist=['SearchInternal'])
        self.assertTrue(hasattr(module, 'Select'))
        self.assertTrue(callable(module.Select.From))

    def test_payback_checks_the_player_attacked_not_the_defender(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock

        from cards.database import CardsDB

        CardsDB.Initialize()
        paper = CardsDB.FindCardPaper('01094')
        villain = paper.GetType()(paper)
        controller = Mock()
        controller.GetHero.return_value.attack = 4
        teammate = Mock()
        event = Mock()
        event.GetControlByOrOwner.return_value = controller
        event.CastTo.return_value = event
        effect = SimpleNamespace(this=event, GetInitiator=lambda: controller, targets=[villain])
        ability = import_module('cards.pack.drax.drax.19007').GetAbilities()[0]

        for attacked_player, defender, expected in (
            (controller, teammate, True),
            (teammate, controller, False),
            (None, controller, False),
        ):
            with self.subTest(expected=expected, attacked_player=attacked_player):
                message = SimpleNamespace(
                    trigger=villain,
                    attacked=object(),
                    attacked_you=defender,
                    would_atk_message=SimpleNamespace(property=SimpleNamespace(against_player=attacked_player)),
                    GetToPlayer=lambda: defender,
                )
                self.assertEqual(all(condition(effect, message) for condition in ability.const_condition), expected)
                if expected:
                    ability.operation(effect, message)

        event.DealDamage.assert_called_once_with([villain], 4, effect)

    def test_evaluate_threat_discount_matches_only_the_selected_copy(self):
        from importlib import import_module
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        card = import_module('cards.pack.hercules.59028')
        selected = SimpleNamespace(card_id='selected-card', copy=1)
        other_copy = SimpleNamespace(card_id='selected-card', copy=2)
        player = Mock()
        register_temp = Mock(return_value=[])
        effect = SimpleNamespace(this=Mock(effect=SimpleNamespace(RegisterTemp=register_temp)))

        with patch.object(card.Search, 'PlayerCard', return_value=selected), \
                patch.object(card.Players, 'ForEachPlayer', side_effect=lambda effect, action: action(player)):
            card.GetAbilities()[1].operation(effect, Mock())

        player.GainCard.assert_called_once_with(selected, effect)
        cost_call, consume_call = register_temp.call_args_list
        self.assertTrue(cost_call.kwargs['until_phase_end'])
        for face, expected in [(selected, True), (other_copy, False)]:
            message = SimpleNamespace(
                to_player=player,
                play_face=face,
                check_effect=SimpleNamespace(this=face, ability=SimpleNamespace(is_play=True)),
            )
            for call in (cost_call, consume_call):
                conditions = call.args[0].const_condition
                self.assertEqual(all(condition(effect, message) for condition in conditions), expected)

    def test_ability_factory_star_import_exposes_cost_func(self):
        namespace = {}
        exec('from game.ability.factory import *', namespace)

        self.assertIn('CostFunc', namespace)
        self.assertIs(namespace['CostFunc'], __import__('game.ability.cost_func', fromlist=['CostFunc']).CostFunc)

    def test_ability_factory_resource_module_has_runtime_cost_func_binding(self):
        module = __import__('game.ability.factory.resources', fromlist=['AbilityFactoryResources'])
        self.assertTrue(hasattr(module, 'CostFunc'))
        self.assertIs(module.CostFunc, __import__('game.ability.cost_func', fromlist=['CostFunc']).CostFunc)
        self.assertTrue(callable(module.CostFunc.Custom))

    def test_the_best_offense_is_constant(self):
        from game.ability.ability_type import AbilityType
        module = __import__('cards.pack.fne.60052', fromlist=['GetAbilities'])
        ability_types = [ability.type for ability in module.GetAbilities()]
        self.assertIn(AbilityType.NonKeyword, ability_types)
        self.assertNotIn(AbilityType.HeroInterrupt, ability_types)

    def test_upgrade_cards_accept_def_printed_values(self):
        from cards.paper import Paper
        from game.card.face.card_type.upgrade import Upgrade

        paper = Paper(
            card_id='60038',
            pic_id='',
            type='Upgrade',
            is_unique=False,
            name='Innate Reflexes',
            subtitle='',
            desc={'DEF': '1'},
            traits=[],
            pack='fne',
            set_name='Fear No Evil',
            text='Your hero gets +1 DEF.'
        )
        upgrade = Upgrade(paper)
        upgrade.InitPrintedValue('DEF', '1')
        self.assertEqual(upgrade.printed_defense, 1)

    def test_attachment_factory_has_runtime_select_namespace(self):
        module = __import__('game.ability.factory.attachment', fromlist=['AbilityFactoryAttachment'])
        self.assertTrue(hasattr(module, 'AbilityFactoryAttachment'))
        self.assertTrue(callable(module.AbilityFactoryAttachment.AttachToFaceWhenPutIntoPlay))
        self.assertTrue(hasattr(__import__('game.selector', fromlist=['Select']), 'Select'))

    def test_cost_func_module_has_runtime_selectors(self):
        module = __import__('game.ability.cost_func', fromlist=['CostFunc'])
        self.assertTrue(hasattr(module, 'Select'))
        self.assertTrue(hasattr(module, 'Selector'))
        self.assertIsNotNone(module.Select.From)

    def test_ability_module_has_runtime_select_namespace(self):
        module = __import__('game.ability.ability', fromlist=['SELECT'])
        self.assertTrue(hasattr(module, 'SELECT'))
        self.assertTrue(hasattr(module.SELECT, 'HELPER_TYPE'))

    def test_version_exists_before_engine_initialize(self):
        from engine.lib.version import Ver

        self.assertTrue(hasattr(Ver, 'version'))
        self.assertIsNotNone(Ver.version)
        self.assertTrue(str(Ver.version).count('.') >= 3)

    def test_identity_uses_real_final_type_base(self):
        from game.card.face.card_type.identity import Hero, AlterEgo

        self.assertTrue(any(base.__module__ == 'game.card.face.base.final_type' for base in Hero.__bases__))
        self.assertTrue(any(base.__module__ == 'game.card.face.base.final_type' for base in AlterEgo.__bases__))

    def test_profile_profile(self):
        self.RunCases("profile_folder", release=False, profile=True)

    def test_profile_debug(self):
        self.RunCases("profile_folder", release=False, profile=False)

    def test_profile_release(self):
        self.RunCases("profile_folder")


