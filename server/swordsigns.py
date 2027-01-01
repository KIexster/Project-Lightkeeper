"""The symbols on the swords of the Bridge, harder form of Crota's End (200606). docs/crota.md

As in https://www.youtube.com/watch?v=dVvSBWIhogE (13:27 to 17:42): a bearer has a symbol over his head, which goes when he dies. Over there his sword
belongs on the pedestal with the same symbol. After the first one two bearers come at a time, and only one of them has the symbol of a pedestal. Who
carries the sword of the other one dies as soon as he crosses the bridge. So those on both sides have to tell each other what they see.

From the level script: one bearer first, then four pairs, the symbol that each has (`HiveCollectRune`), and five pedestals (`HiveSwordAltar`)."""
import random
import re

import crota
import deathsingers
import missions
import strikes

ALTAR, SIGN = re.compile(r"刀剑底座\d$"), re.compile(r"负剑者(\d)-(\d)绑定符文$")


def found(things):
    """What the level script has of it: the pedestals in their order, and the symbols of each round. Nothing in the normal form."""
    names = {crota.name(thing): key for key, thing in things.items()}
    rounds = {}
    for label in sorted(filter(SIGN.match, names)):
        rounds.setdefault(int(SIGN.match(label)[1]), []).append(names[label])
    altars = [names[label] for label in sorted(filter(ALTAR.match, names))]
    return {"altars": altars, "signs": list(rounds.values())} if altars and rounds else {}


class Signs(deathsingers.Crossing):
    """One round after the other. Nobody gets stuck: who has died with the wrong sword finds only the right one there."""
    def __init__(self, session, altars, signs, stands, **more):
        # The pedestals have the button themselves (from 3 metres). `stands` are the buttons of the normal form at the same places, and not needed
        self.altars, self.signs = random.sample(altars, len(altars)), signs
        self.runes, self.over, self.wrong = [], {}, set()  # which symbol each pedestal has; bearer -> the symbol over his head; whose sword kills
        super().__init__(session, stands=self.altars, **more)

    def more(self):
        """The next round, when everything of the last one is gone."""
        if not self.runes:
            self.runes = random.sample(crota.RUNES, self.count)
            for altar, rune in zip(self.altars, self.runes):
                self.session.acts.set(altar, {"runeIndex": rune})
        if self.came == self.count or self.coming or self.blades:
            return
        signs = self.signs[min(self.came, len(self.signs) - 1)]
        false = [rune for rune in crota.RUNES if rune not in self.runes]
        runes = [self.runes[self.came], *random.sample(false, len(signs) - 1)]
        places = self.bearers[:1] if len(signs) < 2 else random.sample(self.bearers[1:], len(signs))
        for key, rune, guard in zip(signs, runes, places):
            self.coming.add(eid := self.bring(guard))
            self.safe[eid] = tuple(guard[1])
            self.over[eid] = self.session.create_in_space(deathsingers.RUNE, {
                **missions.ids(self.script, key), "charid": crota.RUNE_MODEL, "runeIndex": rune, "onlyCanSeeOnMonster": True,
                "carryOwnerID": eid.decode()}, guard[1])
            if rune != runes[0]:
                self.wrong.add(eid)
        if len(self.session.crew.members()) < 2:
            self.bring(self.knights[self.came % len(self.knights)])
        self.came += 1

    def next(self, player):
        text, done, total = super().next(player)
        if not self.plate.held:
            return text, done, total
        if blade := self.held_by(player):
            if blade.ready:
                text = "Place the sword on the pedestal with its symbol."
            elif not blade.guard:
                text = "Carry the sword across if a pedestal there has its symbol. Any other sword kills you on the bridge."
        elif self.coming and not any(blade.sword and not blade.own for blade in self.blades):
            text = ("Kill the Knight whose symbol is on a pedestal over there. Remember the symbol." if self.wrong else
                    "Kill the Knight with the sword. Remember his symbol.")
        return text, done, total

    def offer(self):
        """No mark: he has to know the symbol."""
        if any(blade.ready for blade in self.blades):
            self.session.acts.set(self.stands[0], strikes.usable(deathsingers.SAVE, 0, None))

    def gone(self, enemy):
        false = enemy.eid in self.wrong
        self.wrong.discard(enemy.eid)
        self.hide(self.over.pop(enemy.eid, None))
        super().gone(enemy)
        if false:
            self.blades[-1].false = True

    def hide(self, sign):
        if sign in self.session.guids:
            self.session.remove_entity(sign)

    def turned_back(self, who, back):
        blade = self.held_by(who)
        if blade and blade.false and not who.combat.dead and who.arrived and self.beyond(who, back):
            self.blades.remove(blade)
            blade.drop()
            who.combat.fall(*back)
            return True
        return super().turned_back(who, back)

    def place(self, blade):
        """With it the round is over: the other bearer and his sword go."""
        for eid in list(self.wrong):
            self.coming.discard(eid)
            self.hide(self.over.pop(eid, None))
            if enemy := self.session.enemies.find(eid):
                self.session.enemies.vanish(enemy)
        self.wrong.clear()
        for other in [one for one in self.blades if one.false]:
            self.blades.remove(other)
            other.drop()
        super().place(blade)

    def leave(self):
        super().leave()
        for sign in self.over.values():
            self.hide(sign)
        for altar in self.altars:
            if (eid := self.session.acts.scene.get(altar)) in self.session.guids:
                self.session.set_props(eid, {"runeIndex": 0})
