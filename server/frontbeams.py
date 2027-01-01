"""The beams between two things of a Front Lines fight: between a Servitor and the boss that it protects, or and its terminal (docs/frontlines.md).

A beam is a LinkEffectMgrEntity. The level script says which two things it joins, by their keys, and the client does the rest: it waits until both are
there, and takes the beam away when one of them dies. So enemies need the key that they have in the script (names)."""
import functools
import re

import fights
import steps

NOTHING = "s3127"  # the model of many marks in the scripts: there is nothing to see


@functools.lru_cache(None)
def named(script):
    """[(prefab, place, its properties)] of those who stand in the script themselves."""
    import frontlines  # which needs this file itself
    return [(thing["PrefabID"], frontlines.spot(script, thing), {"belongEtsName": script, "entityKey": key, "instanceID": key})
            for key, thing in steps.level(script).items() if thing["Type"] == "Monster" and thing.get("PrefabID")]


def names(script, prefabs, place):
    """The properties by which the client knows an enemy of the script. One who has moved and comes once more: if he is the only one of his kind."""
    alike = [(spot, props) for prefab, spot, props in named(script) if [prefab] == list(prefabs)]
    there = [props for spot, props in alike if tuple(spot) == tuple(place)] or [props for _, props in alike if len(alike) == 1]
    return there[0] if there else {}


class Beams:
    def __init__(self, plan):
        self.plan, self.shown = plan, {}  # session -> (space, its entities)

    def links(self, pattern):
        return [(key, thing) for key, thing in steps.level(self.plan.script).items() if thing["Type"] == "LinkEffectMgrEntity" and re.fullmatch(pattern, fights.name(thing))]

    def show(self, pattern):
        """Those with such names, for everybody who is there and does not have them yet."""
        import frontlines
        things, links = steps.level(self.plan.script), self.links(pattern)
        # An end that is no enemy is a mark that nobody sees
        ends = {end for _, thing in links for link in thing["Property"]["linkEffectDataList"]
                for end in (link["Property"]["selectStartEntityKey"], link["Property"]["selectEndEntityKey"]) if things[end]["Type"] != "Monster"}
        for lines in self.plan.front.people:
            one = lines.session
            if lines.there() and self.shown.get(one, (None,))[0] != one.space_id:
                self.shown[one] = one.space_id, [
                    *(one.create_in_space("SceneModelEffect", {**self.plan.ids(things, key), "charid": NOTHING}, frontlines.spot(self.plan.script, things[key]))
                      for key in sorted(ends)),
                    *(one.create_in_space("LinkEffectMgrEntity", {**self.plan.ids(things, key), "takeEffectID": -1}, frontlines.spot(self.plan.script, thing)) for key, thing in links)]

    def clear(self):
        for one, (space, there) in self.shown.items():
            if one.space_id == space:
                for eid in there:
                    one.remove_entity(eid)
        self.shown = {}
