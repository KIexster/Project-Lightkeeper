"""Bosses of the Front Lines whom others protect (docs/frontlines.md, "The bosses"): now and then nothing hurts the boss, until his guards are defeated.

What there is to do and who stands where is what the level scripts say. Ours: at how much of his health it changes, and which guards come first."""
import re
import typing

import fights
import frontbeams
import fugitive
import missions
import steps
from fronttasks import Plan, Step


class Part(typing.NamedTuple):
    step: Step
    until: float = 0.0  # as much of his health is left when the next part begins
    guards: str = ""  # what the names of those are like who protect him: the part is over when they are dead
    to: str = ""  # the way (MonsterAIPath) to where he goes meanwhile


DEVIL = Part(Step("WXSeSgb9LgZ4MqrKbfKPg5", ("魔鬼炮舰", "怪物初始.*")), until=0.7), Part(
    Step("7HkdQvbPeMDiSFRgH9M8xi", ("增援怪物A.",), beam="连线特效[123]"), guards="魔眼[123]", to="前往左侧"), Part(
    Step("9jtBmquZRt29ka8rkcuGne"), until=0.35), Part(
    Step("tyJPhh3SFQH7rUgeaxY45m", ("增援怪物B.",), beam="连线特效[456]"), guards="魔眼[456]", to="前往右侧"), Part(
    Step("wJXGM8oQqSo3spkXhoyGib"))
BOSSES = {"JSM_Frontline_station_Boss_01": ("Destination_FlashPoint_Fallen_HeavyShank_Turret_Boss", DEVIL)}


class Boss(Plan):
    def __init__(self, front, script, race):
        prefab, self.parts = BOSSES[script]
        self.captain = fugitive.Fugitive(front, prefab)
        self.guards = []  # (prefabs, place) of those who protect him now
        super().__init__(front, script, race, [part.step for part in self.parts])

    @property
    def part(self):
        return self.parts[self.number]

    @property
    def goal(self):
        """Where the players have to go now."""
        return tuple(self.captain.enemy.pos) if self.captain.enemy else None

    def point(self, name):
        thing = next(thing for thing in steps.level(self.script).values() if fights.name(thing) == name)
        return list(thing["Property"]["nodeList"][-1]["Property"]["node"]) if thing["Type"] == "MonsterAIPath" else list(missions.place(thing))

    def go_on(self):
        """Those of a part who have not come yet come with the next one."""
        first = self.number < 0
        late = [] if first else [group for wave in self.front.waiting for group in wave]
        super().go_on()
        if first:  # he comes before the others: frontlines.py knows him by that
            self.front.waiting = [[group for wave in self.front.waiting for group in wave]]
            return
        groups = [*(group for wave in self.front.waiting for group in wave), *late]
        self.front.waiting, self.front.coming = [groups] if groups else [], bool(groups)
        if self.part.guards:
            import frontlines
            things = steps.level(self.script).values()
            self.guards = [([thing["PrefabID"]], frontlines.spot(self.script, thing)) for thing in things
                           if thing["Type"] == "Monster" and re.fullmatch(self.part.guards, fights.name(thing))]
            self.front.crowds += [self.captain.bring(*guard, frontbeams.names(self.script, *guard)) for guard in self.guards]

    def guarded(self, alive):
        """Whether one of his guards still lives, or comes once more because whoever had him is gone."""
        kinds = {prefab for prefabs, _ in self.guards for prefab in prefabs}
        return any(enemy.prefab_id in kinds for enemy in alive) or any(
            kinds & set(prefabs) for wave in self.front.waiting for prefabs, _ in wave)

    def tick(self, now, alive, waiting, coming=False):
        if self.captain.look(alive, self.part.until, bool(self.part.guards)):
            if self.part.guards:
                self.links.show(self.part.step.beam)
                self.captain.run([self.point(self.part.to)])
                if not self.guarded(alive):
                    self.go_on()
            elif self.part.until and self.captain.health <= self.part.until + 0.001:
                self.go_on()
                self.captain.keep(self.part.until, True)
        self.tell(self.steps[self.number].text)
        return True
