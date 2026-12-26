"""What the talents of a character do in a fight (docs/upgrades.md).

Which ones he has unlocked is in relics.py; their numbers are in SkillLiteParamData ("308_t3_03": the third talent of Wolf). A note there says what
each number is and names the ability, which is how SkillInfo calls one of the character's own. The server has those that make one ability hurt more,
those with a new recharge time for one, and Wolf's longer fire. The others are listed in docs/upgrades.md.

Ours: that they multiply what the ability does otherwise."""
import abilities
import relics

ONE, TWO, SUPER = "activeSkill_1", "activeSkill_2", "superAbility"  # Abilities.place
# character: [(which talent, the ability that hurts more, by how much)]
STRONGER = {
    "h102": [(6, ONE, "102_t6_01")],  # Ikora: Satellites
    "h115": [(4, ONE, "115_t4_01"), (5, SUPER, "115_t5_01")],  # Ikora, the Hidden
    "h202": [(5, ONE, "202_t5_11")],  # Kabr
    "h205": [(5, TWO, "205_t5_01")],  # Xuan Wei
    "h206": [(5, TWO, "206_t5_01")],  # Maru
    "h207": [(2, ONE, "207_t2_01")],  # Finnala
    "h211": [(4, TWO, "211_t4_01")],  # Kabr (211)
    "h301": [(5, SUPER, "301_t5_01")],  # Siorra
    "h308": [(3, TWO, "308_t3_03")],  # Wolf: his strike
    "h310": [(3, ONE, "310_t3_02"), (4, SUPER, "310_t4_01")],  # Umeko
    "h312": [(3, SUPER, "312_t3_01")],  # Efrideet
}
# character: [(which talent, the ability, how many seconds it takes now)]
SOONER = {
    "h202": [(4, TWO, "202_t4_11")],  # Kabr
    "h204": [(4, TWO, "204_t4_11")],  # Jolder
    "h205": [(3, TWO, "205_t3_01")],  # Xuan Wei
    "h211": [(3, ONE, "211_t3_01"), (5, SUPER, "211_t5_01")],  # Kabr (211)
    "h301": [(3, TWO, "301_t3_01")],  # Siorra
    "h308": [(4, SUPER, "308_t4_02")],  # Wolf
}
LONGER = {1143: ("h308", 3, "308_t3_01")}  # the effect that sets an enemy on fire: for how many seconds then


def number(name):
    return abilities.number("@" + name)


class Talents:
    """Those of the character that a session's player is."""
    def __init__(self, session):
        self.session = session

    @property
    def role(self):
        return self.session.characters.role

    def has(self, role, talent):
        """Whether he has unlocked it: 1 to 6. From what is saved, because the login asks before relics.py has filled in its levels."""
        levels = self.session.relics.saved(role).get("reliquaryData", {}).get("levelData", {})
        return levels.get(str([*relics.TALENTS][talent - 1]), 0) > 0

    def stronger(self, place):
        """How much more an ability hurts. place: Abilities.place."""
        return 1 + sum(number(name) for talent, where, name in STRONGER.get(self.role, ()) if where == place and self.has(self.role, talent))

    def burning(self, spell, seconds):
        """How long an enemy burns."""
        role, talent, name = LONGER.get(spell, (None, 0, ""))
        return number(name) if role and role == self.role and self.has(role, talent) and number(name) else seconds

    def quicken(self, made):
        """The skills that he gets (prologue.skills) with their new recharge times. Returns them."""
        for talent, place, name in SOONER.get(self.role, ()):
            first = (relics.abilities(self.role, {ONE: relics.FIRST, TWO: relics.SECOND, SUPER: relics.SUPER}[place]) or ["0"])[0]
            for slot in made.get("Slot_slotData", {}).values():
                if slot["skillID"] == int(first) and self.has(self.role, talent) and number(name):
                    slot["rateData"]["base"]["rate"] = slot["maxEnergy"] / number(name)
        return made
