"""The explosives of "Eye for an Eye" in the Front Lines (docs/frontlines.md, "The tasks"): "Seize the Incendior's explosives to destroy the Cabal charging
device."

From https://www.youtube.com/watch?v=2NWIMkeyarg: the Incendior leaves it where he falls ("Take"). One player carries it to the tank, for which he has 25
seconds, and there it is put down ("Place"). Then it has to be shot, and the tank bursts. That happens twice.
Ours: who is too late finds it where it was."""
import time

import frontbatteries
import strikes

FORM, LOOKS = "10020", "o3951"  # SkillLiteTransformData, who carries a bomb of the Cabal; its model, the one of the level script
TAKE, PLACE = 84, 10031  # InteractData
LASTS = 25.0  # seconds


class Fuses(frontbatteries.Batteries):
    """A battery that goes to a place of its own in each step. Step.battery: where the Incendior comes, Step.fuse: where his explosive has to be."""
    who, form = "_Incendior_", FORM

    def __init__(self, plan):
        super().__init__(plan)
        self.until, self.placed = 0.0, False

    def begin(self, spot):
        super().begin(spot)
        self.placed = False
        self.sweep()

    @property
    def socket(self):
        return self.plan.steps[self.plan.number].fuse

    def tick(self, alive, coming):
        if self.holder and time.monotonic() > self.until:
            self.put_back()
        super().tick(alive, coming)

    def falls(self):
        """Nothing is behind a barrier here."""
        return self.last if self.last and self.near_home(self.last) else self.home

    def wall(self):
        """Where it has to be, for everybody who is there and does not have that yet."""
        if self.placed or not self.home:
            return
        key, thing = self.things[self.socket]
        for one in self.there():
            if self.walls.get(one, (None,))[0] != one.space_id:
                self.walls[one] = one.space_id, None, one.create_in_space("InteractSubmitorEntity", {
                    **self.plan.ids({key: thing}, key), "charid": thing["Property"]["charid"], "Status_state": strikes.READY, "Interact_open": 1,
                    **strikes.usable(PLACE, 0, (4, ""), transformsLiteExit=[int(FORM)])}, self.place(self.socket))

    def looks(self):
        return {"charid": LOOKS, **strikes.usable(TAKE, 0, None, pickUpLiteTransformID=int(FORM))}

    def taken(self):
        self.until = time.monotonic() + LASTS

    def set_down(self):
        """Now it can be shot (Plan.row)."""
        self.placed = True
        self.sweep()

    def sweep(self):
        for one, (space, *there) in self.walls.items():
            for eid in there if one.space_id == space else ():
                if eid:
                    one.remove_entity(eid)
        self.walls = {}

    def end(self):
        self.empty_hands()
        self.over()
        self.sweep()
