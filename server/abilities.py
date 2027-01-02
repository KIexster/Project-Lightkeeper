"""What a character can do besides shooting: the two abilities, the melee attack and the Super.

The client has all of it and shows it by itself. It wants to know from the server which skills there are and how much
energy they have, and it reports what they hit; what a hit costs and how long a Super lasts is the server's business.
Tables (runtime/tables, tools/tables.py; the last one with tools/livetable.py):
- ReliquaryData: the skills of a character (activeSkill_1 to _3, superAbility). The first of a list is the one on the
  button, the others take its place now and then;
- WeaponData: those of a weapon (weaponSkillLiteID and so on);
- SkillLite/SkillInfo: the button of a skill (FireType) and its recharge time (cd: seconds, or the name of a number);
- SkillLiteParamData: the numbers of the skills;
- SkillLiteTransformData: the Supers that last a while: how long, and the attack that the fire button has in them."""
import functools
import math
import time

import cn_tarik
import combat
import corruption
import crota
import hotfix
import inborn
import kits
import knives
import mutated
import osiris
import osiris_fight
import prologue
import pvp
import roaming
import roster
import surprises
import telesto
import traits

KEY_ID, KEY_CASTER, KEY_PARENT, KEY_HIT, KEY_PLACE, KEY_SPELL, KEY_OWNER = 1, 2, 3, 4, 7, 11, 50  # USkillLiteContextKey.LogicContextKeyCode
CMD_END = 15  # as prologue.CMD_EFFECT: an effect is over
SUPER_ENERGY, SUPER_SHOOT = 10, 60  # UConst.FireTypeEnum.TRANSFORM_POWER and SUPER_POWER_SHOOT: what the buttons of the Super
# and of the shots are while a Super lasts
LATER = 53, 54, 55  # UConst.SECOND_RELIQUARY_FIRETYPE: a second use that the server offers for a moment. Not yet
ABILITY_BUTTONS = 9, 10  # UConst.UIEnum
HEAVY, PARRY = 5, 14  # the same: the heavy blow with a sword and the parry
# SkillEventEnum: how far the use of a skill is (key 57 of a CMD_SKILL). A skill that can be held begins (CMD_START) when the button goes down; LET_GO is when
# it comes up again, and at REAL it happens. One that he takes back while he holds it ends with one of BACK, and never had a REAL
KEY_PHASE, LET_GO, REAL, OVER, BACK = 57, 2, 3, 5, (6, 7, 8)
GONE = 10, 11, 13, 15  # the commands with which an effect ends
# SkillInfo.costType (UConst.SkillLiteUseEnergyType): when a use takes its energy. 1: at REAL, 2: at the end, 3: when the button comes up; 0: it has its own way.
# The client takes one use off by itself at REAL, so what we say before that is taken off twice (the two uses of Jaren's Emergency Evasion)
AT_ONCE, AT_LET_GO = 0, 3
DRAWN, LAST_SHOT, GROWTH = 0.7, 0.25, "@104_a1_02"  # seconds; OURS: how the shots of a Super with a gun of its own grow with its level, as roster_kit.CURVE
EXIT_AFTER = 3.0  # seconds the client has to come out of a Super; it finishes a blow first
# The effects (spells) that hurt whom they hit: the number that says how much -> their ids. The others fly, look for a target
# or push. The client's copy of the spells does not say it; it follows from their names and from the descriptions.
HURTS = {spell: "@" + name for name, spells in {
    "common_melee_01": [1194], "common_melee_02": [185], "common_melee_03": [192],  # the fists: Hunter, Warlock, Titan
    "102_a1_03": [48], "102_a2_02": [924, 928], "102_s1_04": [960],  # Ikora: Mini Nova, Satellites, Supernova
    "103_a1_03": [2065], "103_a1_05": [871], "103_a2_03": [170, 759], "103_s1_03": [2064],  # Gwynn: Verdict and her spirits
    "104_a1_02": [1218],  # Tan-2: Sunset
    "105_a1_07": [1028], "105_s1_02": [1897],  # Attal: Arc Missile, Arc Light
    "108_a2_02": [1434], "108_s1_04": [1652],  # Estela
    "109_a2_02": [375],  # Rossi-11: threads
    "115_a1_04": [754], "115_a1_06": [950], "115_a2_11": [944], "115_s1_06": [804],  # Ikora, the Hidden
    "202_a2_02": [1103], "202_s1_06": [1135], "202_s1_02": [1405],  # Kabr
    "204_a1_02": [214], "204_a2_03": [1173],  # Jolder: her shield thrown, and slammed on the ground
    "205_a1_01": [1712], "205_a1_02": [1727], "205_s1_02": [1730], "205_s1_03": [1729],  # Xuan Wei
    "206_a2_02": [947], "206_a2_06": [952], "206_s1_02": [1067, 1107],  # Maru: her cannon
    "207_a2_02": [1572], "207_s1_04": [2173],  # Finnala
    "210_a1_04": [675], "210_s1_01": [664],  # Cassian: his hammer
    "211_a2_02": [748, 905], "211_s1_02": [1072],  # Kabr (211): the end of his beam, and the shot of his Super
    "301_b2_01": [596], "301_b1_03": [835], "301_s1_01": [404], "301_s1_02": [590],  # Siorra
    "303_a1_05": [1475, 1622, 1623, 1624, 1625, 1855], "303_a2_09": [1148], "303_s1_08": [189, 1121],  # Jaren: Blazing Shot, the Duel
    "305_a2_04": [940, 1316], "305_s1_04": [426, 427, 1070, 1104],  # Ning Fei: his staff
    "308_a1_04": [1284, 1283], "308_a2_03": [1143, 1425, 1423], "308_s1_04": [1245],  # Wolf: strike, Flames, blow of the Super
    "309_a2_05": [107, 1972], "309_a2_17": [125],  # Helhest
    "310_a1_05": [485], "310_a1_08": [503], "310_s1_05": [296, 459], "310_s1_07": [428, 463],  # Umeko: her shuriken
    "311_a1_01": [661, 662], "311_a2_04": [401], "311_a2_12": [874], "311_s1_09": [688],  # Tariq: his scimitars
    "312_a2_02": [480], "312_a2_03": [557, 656], "312_s1_02": [478], "312_s1_03": [476],  # Efrideet: her javelin
}.items() for spell in spells} | osiris.HURTS
BURNS = {spell: ("@308_a2_05", "@308_a2_04") for spell in (1143, 1425, 1423)}  # these set him on fire: what it costs in a second, and how long it lasts
FIRE = 1002  # SkillLite/BuffInfo: how that looks
GROWS = {1245: ("@308_s1_06", "@308_s1_07", "@308_s1_05"), 1729: ("@205_s1_05", "@205_s1_06", 99),
         804: ("@115_s1_08", "@115_s1_09", 10)}  # one after the other costs him more: by how much, at most, and within how many seconds
AGAIN = {1284: 1743, 1283: 1743}  # the skill is ready again at once if this kills
HEALS = {205: "@105_a2_02", 1147: "@210_a2_02"}  # skills that give the player health: Attal's, Cassian's
SUPER_GUARD = 0.5  # what hits the player in a Super costs him only that much; ours, the game just says "high damage resistance"


@functools.lru_cache(None)
def number(name, level=1):
    """A number of a skill: "@308_a1_01" is one in SkillLiteParamData. What hurts and what heals grows with the level."""
    if isinstance(name, str) and name.startswith("@"):
        data = combat.table("SkillLiteParamData").get(name[1:], {})
        return data.get(f"PVEVal_{level}", data.get("PVEVal", 0.0))
    return name or 0.0

# Jaren's first ability, Blazing Shot: while the button is held the client marks up to six enemies (303_a1_02), and when it is let go it shoots
# six bullets (HURTS) at them, each of which it reports. VOW is the first of them. AIMS: how far from where he looks he still marks (the cone
# of effect 1474). See docs/jaren.md
VOWS, VOW, AIMS = 1896, 1475, math.radians(17)
# His Super, High Noon Duel (TransformData): the effect that looks for his target and marks it. It does not begin by itself
DUEL, DUEL_AIM = 8, 283
# Estela's: where what she has thrown comes to rest. effect -> the skill (Abilities.lands)
LANDS = {1547: 2212, 1652: 2374}
SHOWN = 1771, 1770  # the beam of her Violent Reverie and the flash at its end: only to be seen, the server counts what it does (kits_warlocks.py)
OURS = 9000000  # the numbers of the effects that we begin: far from those that the client counts

BESIDES = {952: 1160}  # a Super -> a skill that it brings along, which SkillLiteTransformData does not name: Shadow Cross

MOVES = 8  # SkillInfo.funcTagsList: a movement ability. The client has no name for it that we know, but all 13 with it move the character

def info(skill):
    return combat.table("SkillLite/SkillInfo").get(str(skill), {})


@functools.lru_cache(None)
def form(skill):
    """What this skill makes of the player, if it is a Super that lasts."""
    return next((t for t in combat.table("SkillLiteTransformData").get("Data", {}).values()
                 if t.get("skillID") == skill and t.get("TransformType") == 1 and t.get("keepEnergy")), None)


@functools.lru_cache(None)
def of(role):
    """The skills of a character, one for each FireType: his way to hit, the two abilities and the Super. {skill: button}"""
    character, buttons, taken = combat.table("ReliquaryData").get(role[1:], {}), {}, set(() if role == osiris.ROLE else LATER)
    for name in ("activeSkill_3", "activeSkill_1", "activeSkill_2", "superAbility"):
        skills = character.get(name) or []
        for skill in map(int, skills if isinstance(skills, list) else [skills]):
            if info(skill) and info(skill)["FireType"] not in taken:
                taken.add(info(skill)["FireType"])
                buttons[skill] = info(skill).get("buttonEnum", 0)
    for skill in [BESIDES[skill] for skill in buttons if skill in BESIDES]:
        if info(skill) and info(skill)["FireType"] not in taken:
            buttons[skill] = info(skill).get("buttonEnum", 0)
    first = [int(character[name][0]) for name in ("activeSkill_1", "activeSkill_2") if character.get(name)]
    for skill in first:  # Tan-2 has three for one button, and which one it is depends on her passive skill
        if buttons.get(skill, 0) < 0:
            buttons[skill] = next(b for b in ABILITY_BUTTONS if b not in buttons.values())
    if role == cn_tarik.ROLE and info(cn_tarik.PASSIVE).get("FireType") == cn_tarik.SLOT:
        buttons[cn_tarik.PASSIVE] = 0
    if role == corruption.ROLE and info(corruption.PASSIVE):
        buttons[corruption.PASSIVE] = 0
    if role == osiris.ROLE and info(osiris_fight.PASSIVE):
        buttons.update({skill: 0 for skill in (osiris_fight.PASSIVE, osiris_fight.MASTERY)})
    return buttons or {prologue.MELEE_SKILL: info(prologue.MELEE_SKILL).get("buttonEnum", 0)}


def shots(weapon):
    """The skills of a weapon: to shoot, or those of a sword: a blow, a heavy one and the parry."""
    data = combat.table("WeaponData").get(weapon, {})
    more = [data[name] for name in ("weaponRSkillLiteID", "weaponDefenseSkillLiteID") if data.get(name)]
    return [data.get("weaponSkillLiteID", prologue.SHOOT_SKILL), *more]


class Abilities:
    """Those of a session's player."""
    def __init__(self, session):
        self.session = session
        self.own, self.known = {}, {}  # the skills of the character, and those that the client has got from us
        self.spells, self.skills = {}, {}  # the number of an effect -> its spell, and the skill it comes from
        self.uses = {}  # the number of an effect -> that of the use of a skill (CMD_START) which it comes from
        self.waiting = {}  # skill -> [the number of its use, the phase in which it counts]
        self.blasts = set()  # the numbers of those that are explosions of the weapon (telesto.py)
        self.began = {}  # spell -> when he has done it last
        self.swung, self.blow = 0.0, 1.0  # the last heavy blow with a sword, and how much of a light one it was
        self.marked = []  # whom the last Blazing Shot of Jaren was for
        self.knife_effect = None
        self.unshot = False  # a Blazing Shot of a new character has shot nobody so far
        self.given = False  # it has its energy back for that
        self.aiming = OURS  # the last effect that has marked a target for his Super
        self.fires = {}  # enemy -> until when he burns, when it hurts next, and how much
        self.blows = {}  # enemy -> how many in a row he has got, and when the last one
        self.form, self.until, self.leaving = None, 0.0, False  # the Super he is in, and when it ends
        self.own_slot = None  # of the weapon that he had before the gun of his Super
        self.draws = None  # when the client is told to put that gun into his hands
        self.charged = {}  # button -> (its energy, when that was so)
        self.early = {}  # skill in use -> whether something has given back energy meanwhile
        self.part = None  # which part of an enemy the last hit has struck
        self.rates = {}  # button -> how fast its energy comes back when nothing uses it up (drain)
        self.silent, self.shown = 0.0, 0.0  # until when he is suppressed, and until when the client thinks so
        self.osiris = osiris_fight.Fight(session)
        self.corruption = corruption.Corruption(session)
        self.inborn = inborn.Inborn(session)
        self.roam = roaming.Roam(self)  # a Super of a new character in which he goes where he likes

    def set(self, *path, value):
        self.session.set_attr(self.session.avatar_id, list(path), value)

    def first(self, role, weapon):
        """The skills for the login."""
        self.own = of(role)
        self.rates = {}
        self.known = self.session.talents.quicken(prologue.skills([*shots(weapon), *self.own], buttons=self.own))
        if role == cn_tarik.ROLE:
            cn_tarik.loadout(self, self.known)
        if role == osiris.ROLE:
            self.osiris.loadout(self.known)
        if corruption.PASSIVE in self.own:
            self.corruption.loadout(self.known)
        self.inborn.gun = telesto.passive(weapon)
        self.inborn.loadout(self.known)
        self.session.arms.loadout()
        return self.known

    def become(self, role, weapon):
        self.speak()
        if cn_tarik.PASSIVE in self.own:
            cn_tarik.reset(self.session.feats)
        if osiris_fight.PASSIVE in self.own:
            self.osiris.reset()
        if corruption.PASSIVE in self.own:
            self.corruption.reset()
        self.inborn.reset()
        self.own = of(role)
        self.rates = {}
        self.waiting.clear()
        self.charged.clear()
        self.hold(weapon)

    def hold(self, weapon):
        """The player has this weapon in his hands: its skills and those of the character are the ones he has now."""
        new = self.session.talents.quicken(prologue.skills([*shots(weapon), *self.own], buttons=self.own))
        if cn_tarik.PASSIVE in self.own:
            cn_tarik.loadout(self, new)
        if osiris_fight.PASSIVE in self.own:
            self.osiris.loadout(new)
        if corruption.PASSIVE in self.own:
            self.corruption.loadout(new)
        self.inborn.gun = telesto.passive(weapon)
        self.inborn.loadout(new)
        self.session.research.quicken(new)
        self.session.arms.loadout()
        self.hone(new)
        maps = [(name, new.get(name, {}), self.known.get(name, {})) for name in ("SkillLite_skillData", "Slot_slotData")]
        for name, now, before in maps:
            for key in before:
                if key not in now or now[key]["skillID"] != before[key]["skillID"]:
                    self.set(name, key, value=None)
        for name, now, before in maps:
            for key in now:
                if key not in before or any(now[key].get(part) != before[key].get(part) for part in ("skillID", "rateData", "maxEnergy")):
                    self.set(name, key, value=now[key])
        self.known = new
        if self.silent:
            self.disable(True)

    def number(self, name):
        """The same, at the level of the ability that it belongs to (relics.py). In a match all have the number that is meant against players."""
        if self.session.others.pvp.equal and isinstance(name, str):
            return combat.table("SkillLiteParamData").get(name[1:], {}).get("PVPVal", 0.0)
        skill = isinstance(name, str) and combat.table("SkillLiteParamData").get(name[1:], {}).get("skillID")
        return number(name, self.session.relics.level(skill) if skill else 1)

    def spell(self, data):
        """An effect of the player begins."""
        self.session.exotics.bonds.flies(data)
        if KEY_SPELL in data and KEY_ID in data:
            number, skill = data[KEY_ID], info(self.skills.get(data.get(KEY_PARENT)))
            if skill.get("FireType") == 0:  # the ray of a trace rifle has one, too, but it is a shot
                return
            if data[KEY_SPELL] == telesto.BLAST and self.session.ammo.get(self.session.slot, (None, None))[1] == telesto.WEAPON:
                self.blasts.add(number)  # what the rifle has fired goes off: an explosion of the weapon
                return
            self.spells[number], self.skills[number] = data[KEY_SPELL], self.skills.get(data.get(KEY_PARENT))
            self.uses[number] = self.uses.get(data.get(KEY_PARENT), data.get(KEY_PARENT))
            self.began[data[KEY_SPELL]] = time.monotonic()
            if data[KEY_SPELL] in LANDS:
                self.lands(LANDS[data[KEY_SPELL]], data)
            if data[KEY_SPELL] == VOW:
                self.marked, self.unshot = self.mark(), False
                if knives.single(self.session):
                    self.marked, self.knife_effect = knives.aimed(self.session, data) or self.marked[:1], number
                knives.thrown(self.session, self.marked, data)
                if self.given:  # it shoots after all: what was over was another ability, so he pays
                    self.given = False
                    self.refund(VOWS, -1.0)
            for known in self.spells, self.skills, self.uses:
                known.pop(number - 1000, None)  # long gone
            if traits.fine(place := (data.get(KEY_HIT) or {}).get(KEY_PLACE)):
                self.session.traits.kit.lands(data[KEY_SPELL], tuple(place))

    def armed(self, effect):
        """Whether an effect that has hit is the weapon in his hands: a shot, or a blow with a sword. Not an ability."""
        return effect not in self.spells or info(self.skills.get(effect)).get("clsName") == "SkillSword"

    def wields(self, effect):
        """Whether a skill is a blow with a sword, light or heavy and not its parry. What it takes of the ammunition is in blades.price."""
        skill = info(self.skills.get(effect))
        if skill.get("clsName") != "SkillSword" or skill["FireType"] == PARRY:
            return False
        self.session.perks.heavy = skill["FireType"] == HEAVY
        return True

    def wield(self, effect):
        """The blow of a sword that has hit: how much of the sword's damage it does. All of it if it is something else."""
        skill = info(self.skills.get(effect))
        blow = skill.get("clsName") == "SkillSword"
        self.session.perks.heavy = blow and skill["FireType"] == HEAVY
        return (self.blow if self.session.perks.heavy else 1.0) * (self.session.blades.dull if blow else 1.0)

    def lands(self, skill, data):
        """Where something of a skill has come to rest: the place that the effect is for, or that of its parent."""
        above = data.get(4) if isinstance(data.get(4), dict) else {}
        spot = next((one for one in (data.get(22), above.get(7), above.get(22), data.get(27), data.get(7), data.get(106)) if traits.fine(one)), None)
        if spot and 1.0 < math.dist(spot, self.session.position) <= traits.FAR and self.session.traits.usable:
            self.happens(data[KEY_ID])
            self.session.traits.kit.placed(skill, tuple(spot), None)

    def hit(self, effect, enemy, hit):
        """An enemy was hit. How much of the weapon's damage that costs him: all of it if it was a shot, nothing if it was an
        effect of an ability, because those have their own numbers."""
        spell, skill, now = self.spells.get(effect), info(self.skills.get(effect)), time.monotonic()
        if spell in knives.BULLETS and knives.single(self.session):
            # The client still reports the rest of Blazing Shot. Only one impact can trigger damage or perks.
            if spell != VOW or self.knife_effect != effect:
                return 0.0
            self.knife_effect = None
            self.marked = [enemy]
        knives.hit(self.session, spell, enemy, hit)
        alive, self.part = self.session.monsters.get(enemy, 0) > 0, hit.get(combat.KEY_HIT_PART)
        if spell in HURTS:
            self.happens(effect)
        part = self.wield(effect)
        if self.skills.get(effect) in osiris_fight.SKILLS:
            self.osiris.hit(effect, enemy, hit)
            return 0.0
        if skill.get("mutatedShieldTag"):
            self.session.mutated.strike(enemy, self.skills[effect])
            return 0.0
        if self.skills.get(effect) in crota.BLOWS:
            if duel := self.session.crew.lead.acts.duel:
                duel.strike(enemy, hit, self.skills[effect], self.session)
            return 0.0
        if self.skills.get(effect) in surprises.BLOWS:
            self.session.damage(enemy, hit, surprises.BLOW * surprises.BLOWS[self.skills[effect]], how=self.skills[effect])
            return 0.0
        if spell is None:
            return 1.0
        if spell in SHOWN:
            return 0.0
        if self.session.characters.role == cn_tarik.ROLE and cn_tarik.contact(self, effect, enemy, hit):
            return 0.0
        if skill.get("clsName") == "SkillSword":
            return part
        cost = self.number(HURTS.get(spell)) or prologue.FIST_DAMAGE
        if spell == VOW and knives.single(self.session):
            cost *= 4.5  # 268 at level one becomes 1206 before bonuses
        if spell in GROWS:
            more, most, seconds = map(self.number, GROWS[spell])
            row, last = self.blows.get(enemy, (0, 0.0))
            row = row + 1 if now - last < seconds else 0
            self.blows[enemy] = row, now
            cost *= 1 + min(row * more, most)
        stronger = self.session.combat.skilled(self.place(self.skills.get(effect)))
        stronger *= self.session.traits.skill(enemy, self.skills.get(effect), spell)
        if spell in HURTS:
            if self.session.characters.role == cn_tarik.ROLE:
                sid = self.skills.get(effect)
                self.session.damage(enemy, hit, cost * stronger, how=sid, tariq=dict(skill_id=sid, spell=spell))
            else:
                self.session.damage(enemy, hit, cost * stronger, how=self.skills.get(effect))
                if self.session.characters.role == osiris.ROLE and self.form:
                    self.osiris.slash(enemy, hit, cost * stronger)
        self.session.traits.landed(enemy, self.skills.get(effect), cost * (spell in HURTS), spell)
        if spell in AGAIN and alive and self.session.monsters.get(enemy, 0) <= 0:  # not for a body, or for what is no enemy
            self.refund(AGAIN[spell], 1.0)
        if spell in BURNS:
            cost, seconds = map(self.number, BURNS[spell])
            self.burn(enemy, cost * stronger, self.session.talents.burning(spell, seconds), self.skills.get(effect))
        return 0.0

    def against(self, effect, who):
        """A player was hit by something else than a shot. What it costs him, and the skill (pvp.py)."""
        spell, sid, now = self.spells.get(effect), self.skills.get(effect), time.monotonic()
        if info(sid).get("clsName") == "SkillSword":
            return pvp.sword(self.session.ammo.get(self.session.slot, (None, None))[1]) * (self.blow if info(sid)["FireType"] == HEAVY else 1.0), None
        cost = self.number(HURTS.get(spell))
        if cost:
            self.happens(effect)
        if cost and spell in GROWS:
            more, most, seconds = map(self.number, GROWS[spell])
            row, last = self.blows.get(who, (0, 0.0))
            row = row + 1 if now - last < seconds else 0
            self.blows[who] = row, now
            cost *= 1 + min(row * more, most)
        return cost, sid

    def burn(self, enemy, cost, seconds, skill):
        now = time.time()
        self.fires[enemy] = [time.monotonic() + seconds, time.monotonic() + 1, cost, skill]
        self.session.feats.afflict(enemy, seconds)
        self.session.set_attr(enemy, ["BuffLite_syncBuffData", FIRE], {
            "cid": FIRE, "buffID": FIRE, "buffLevel": 1, "stackNum": 1, "casterID": self.session.avatar_id.decode()})
        self.session.set_attr(enemy, ["BuffLite_detailBuffData", FIRE], {
            "cid": FIRE, "maxStackNum": 1, "startTime": now, "endTime": now + seconds, "duration": seconds, "effectInterval": 1.0,
            "targetID": enemy.decode()})

    def charge(self, conf, energy):
        """The energy of a skill. From here on the client counts by itself (see prologue.skills)."""
        self.charged[conf["FireType"]] = float(energy), time.monotonic()
        self.set("Slot_slotData", conf["FireType"], "curEnergy", value=float(energy))
        self.set("Slot_slotData", conf["FireType"], "refreshTime", value=time.time())
        self.session.entity_call("Slot.UpdateSlot", [conf["FireType"]], True, eid=self.session.avatar_id)

    def energy(self, kind):
        """What a button has by now: what the client has counted since its last use. Without a use it is full."""
        slot = self.known.get("Slot_slotData", {}).get(kind)
        if not slot or kind not in self.charged:
            return slot["maxEnergy"] if slot else 0.0
        energy, since = self.charged[kind]
        return min(slot["maxEnergy"], energy + slot["rateData"]["base"]["rate"] * (time.monotonic() - since))

    def refund(self, skill, share):
        """An ability gets back a share of the energy that one use takes."""
        skill = roster.mine(self.session.characters.role, skill)
        if skill in osiris_fight.SKILLS:  # they all live on the same energy
            self.osiris.gain(share * osiris_fight.COST)
            return
        conf = info(skill)
        slot = self.known.get("Slot_slotData", {}).get(conf.get("FireType"))
        if share and slot and conf["FireType"] in self.charged:  # without a use it is full
            one = conf.get("useEnergy") or conf["maxEnergy"]
            self.recharge(skill, min(slot["maxEnergy"], self.energy(conf["FireType"]) + share * one))
            if skill in self.early:
                self.early[skill] = True

    def hasten(self, share, seconds, *skills):
        """For so long these have come back so much faster. Not the Super while he is in it."""
        slots = self.known.get("Slot_slotData", {})
        for kind in {info(skill).get("FireType") for skill in skills}:
            if kind in self.charged and kind in slots and not self.form and (energy := self.energy(kind)) < slots[kind]["maxEnergy"]:
                more = slots[kind]["rateData"]["base"]["rate"] * share * seconds
                self.charge({"FireType": kind}, min(slots[kind]["maxEnergy"], energy + more))

    def ended(self, effect):
        """The use of a skill is over. The client takes its energy off once more then, by itself: what was given back before that it has forgotten."""
        skill = self.skills.get(effect)
        if effect == self.session.mythics.parrying:
            self.session.mythics.parrying = None
        self.session.traits.kit.let_go(skill)
        if self.early.pop(skill, False):
            self.recharge(skill, self.energy(info(skill)["FireType"]))

    def drain(self, skill, seconds):
        """While it is used the energy of this one runs out, all of it in so many seconds. 0: from now on it comes back again."""
        kind = info(skill)["FireType"]
        slot, energy = self.known["Slot_slotData"][kind], max(0.0, self.energy(kind))
        usual = self.rates.setdefault(kind, slot["rateData"]["base"]["rate"])
        rate = -slot["maxEnergy"] / seconds if seconds else usual
        slot["rateData"]["base"]["rate"] = rate
        self.set("Slot_slotData", kind, "rateData", "base", "rate", value=rate)
        self.charge(info(skill), energy)

    def faster(self, share):
        """All that he has used get so much of their energy back, but not the Super."""
        slots = self.known.get("Slot_slotData", {})
        for kind in [kind for kind in self.charged if kind != SUPER_ENERGY and kind in slots]:
            most = slots[kind]["maxEnergy"]
            if (energy := self.energy(kind)) < most:
                self.charge({"FireType": kind}, min(most, energy + share * most))

    def recharge(self, skill, energy):
        """The same for the one that shares its uses with it."""
        for one in {skill, kits.TWINS.get(skill, skill)}:
            if one == skill or one in self.own:
                self.charge(info(one), energy)

    def prolong(self, share):
        """The Super that he is in gets a share of its energy back, or loses one (less than 0)."""
        if share and self.form and not self.leaving:
            now, lasts, full = time.monotonic(), self.form["keepEnergy"], float(self.form["maxEnergy"])
            self.until = min(now + lasts, self.until + share * lasts)
            self.set("Slot_slotData", SUPER_ENERGY, "curEnergy", value=max(0.0, full * (self.until - now) / lasts))
            self.set("Slot_slotData", SUPER_ENERGY, "refreshTime", value=time.time())
            self.session.entity_call("Slot.UpdateSlot", [SUPER_ENERGY], True, eid=self.session.avatar_id)

    def place(self, skill):
        """Which of the character's skills this is (ReliquaryData): activeSkill_3 is his way to hit, superAbility the Super."""
        skill = roster.mine(self.session.characters.role, skill)
        character = combat.table("ReliquaryData").get(self.session.characters.role[1:], {})
        for name in ("activeSkill_3", "activeSkill_1", "activeSkill_2", "superAbility"):
            skills = character.get(name) or []
            if skill in map(int, skills if isinstance(skills, list) else [skills]):
                return name
        return "superAbility" if self.form and skill in self.form["ReplaceSkills"] or skill in BESIDES.values() else None

    def cast(self, skill, effect):
        """The player uses a skill."""
        if self.session.characters.role == cn_tarik.ROLE:
            if skill == cn_tarik.PASSIVE:
                return
            cn_tarik.cast(self.session.feats, skill, self.place(skill))
        if self.osiris.press(skill, effect):
            return
        if skill in osiris_fight.SKILLS and not self.osiris.cast(skill, effect) or skill == corruption.PASSIVE:
            return
        conf = info(skill)
        self.skills[effect] = skill
        self.skills.pop(effect - 1000, None)
        if conf.get("clsName", "").startswith("SkillSword") and conf["FireType"] == PARRY:
            self.session.mythics.parrying = effect
        self.session.traits.kit.pressed(skill)
        if (phase := self.counts_at(skill)) is None:
            self.use(skill)
        else:
            self.waiting[skill] = [effect, phase]

    def counts_at(self, skill):
        """In which phase the use of a skill counts; None if it does at once: that of a weapon, the attacks in a Super, those with a way of their own."""
        place, kind = self.place(skill), info(skill).get("costType", 1)
        if self.session.characters.role in (cn_tarik.ROLE, osiris.ROLE) or kind == AT_ONCE or place not in (*kits.SIGNATURES, kits.SUPER):
            return None
        if place == kits.SUPER and self.form:
            return None
        return LET_GO if kind == AT_LET_GO or form(skill) else REAL  # OURS: a Super that lasts begins as soon as he lets go

    def phase(self, command, data):
        """The client says how far the use of a skill is (CMD_SKILL), or that an effect is over."""
        effect, phase = data.get(KEY_ID), data.get(KEY_PHASE)
        for skill, (waits, needs) in list(self.waiting.items()):
            if waits == effect:
                if command in GONE or phase in BACK:
                    del self.waiting[skill]  # he has taken it back
                elif phase in (needs, REAL, OVER):
                    self.happens(effect)

    def happens(self, effect):
        """A use counts now, if it has not yet: also when something of it does before the client has said so."""
        effect = self.uses.get(effect, effect)
        for skill in [skill for skill, one in self.waiting.items() if one[0] == effect]:
            del self.waiting[skill]
            self.use(skill)

    def use(self, skill):
        """The skill happens."""
        conf = info(skill)
        self.corruption.cast(skill, self.place(skill))
        if self.place(skill):
            self.session.arms.ability()
        if self.session.traits.kit.repeated(skill):
            return
        if self.form and self.form.get("minUseEnergy") and form(skill) is self.form:  # Cassian's Super ends when he presses it again
            self.leave()
            return
        had = self.energy(conf["FireType"]) if form(skill) and not self.form else 0.0
        self.spend(skill)
        self.given = self.given and roster.games(skill) != VOWS
        self.unshot = roster.games(skill) == VOWS and bool(roster.ROLE.fullmatch(self.session.characters.role or ""))
        if self.unshot:
            self.knife_effect = None
        if conf.get("clsName") == "SkillSword" and conf["FireType"] == HEAVY:
            self.swing()
        self.session.feats.mend(self.number(HEALS.get(roster.games(skill))))
        self.session.mutated.cast(skill)
        if mutated.tag(skill):
            self.session.emanare.cast()
        if form(skill) and not self.form and not (form(skill).get("tmpUseWeapon") and prologue.strikes.HAND in self.session.ammo):
            self.enter(form(skill), had / conf["maxEnergy"] if form(skill).get("minUseEnergy") else 1.0)

    def silence(self, seconds):
        """Something suppresses the player: for so long he cannot use his abilities or his Super. That he can still hit, and that a Super he is in goes
        on, is ours. The client has a state for it, too (ForbidSkill), but that one takes his weapons as well."""
        now, me = time.monotonic(), self.session.avatar_id
        if not self.silent:
            self.disable(True)
        self.silent = max(self.silent, now + seconds)
        if self.silent > self.shown + 0.5:  # a beam hits many times in a second
            self.unmark()
            self.shown, begin, seconds = self.silent, time.time(), self.silent - now
            self.set("BuffLite_syncBuffData", combat.SUPPRESSION, value={
                "cid": combat.SUPPRESSION, "buffID": combat.SUPPRESSION, "buffLevel": 1, "stackNum": 1, "casterID": me.decode()})
            self.set("BuffLite_detailBuffData", combat.SUPPRESSION, value={
                "cid": combat.SUPPRESSION, "maxStackNum": 1, "startTime": begin, "endTime": begin + seconds, "duration": seconds,
                "effectInterval": 0.0, "targetID": me.decode()})

    def speak(self):
        """He can use them again."""
        if self.silent:
            self.silent = 0.0
            self.disable(False)
            self.unmark()

    def unmark(self):
        if self.shown:
            self.shown = 0.0
            for name in ("BuffLite_syncBuffData", "BuffLite_detailBuffData"):  # in this order: the client looks at the second when the first goes
                self.set(name, combat.SUPPRESSION, value=None)

    def disable(self, on):
        """The client greys out the button of such a slot and does not use its skill."""
        for kind, slot in self.known.get("Slot_slotData", {}).items():
            if self.place(slot["skillID"]) in ("activeSkill_1", "activeSkill_2", "superAbility"):
                slot["disable"] = on
                self.set("Slot_slotData", kind, "disable", value=on)

    def over(self):
        """The client says that an ability is over (State.Handle 305). Blazing Shot does not shoot without a target. The game's text says that bullets which
        hurt nobody give energy back; so far only the new characters get it, all of it and only if there was no bullet at all."""
        self.roam.over()
        if self.unshot:
            self.unshot, self.given = False, True
            self.refund(VOWS, 1.0)

    def mark(self):
        """Whom Jaren has marked, as far as we can tell: the client shoots at them, but does not say how many they are."""
        session, found = self.session, []
        for group in session.enemies.near():
            for enemy in group.members:
                away = math.dist(enemy.pos, session.position)
                turn = math.atan2(enemy.pos[0] - session.position[0], enemy.pos[2] - session.position[2]) - session.yaw
                turn = abs(math.remainder(turn, 2 * math.pi))
                if session.monsters.get(enemy.eid, 0) > 0 and enemy.in_sight and away < number("@303_a1_10") and (turn < AIMS or away < 3):
                    found.append((turn, enemy.eid))
        return [enemy for _, enemy in sorted(found)[:int(number("@303_a1_02"))]]

    def aim(self, on):
        """The client begins to mark the target of Jaren's Super, or stops."""
        me = self.session.avatar_id
        self.aiming += on
        what = {KEY_ID: self.aiming, KEY_PARENT: 0, KEY_SPELL: DUEL_AIM, KEY_CASTER: me.decode(), KEY_OWNER: me.decode()} if on else {KEY_ID: self.aiming}
        self.session.entity_call("SkillLite.HandleTotalSkillLiteEventFromRPC", [[me.decode(), prologue.CMD_EFFECT if on else CMD_END, what]], eid=me)

    def spend(self, skill):
        """What comes with the use of a skill: its energy, and all that waits for one."""
        conf = info(skill)
        if not self.form and self.place(skill) == "superAbility":
            self.session.bounties.super = 0
            self.session.handbook.diaries.happened("SuperAbility", 1, {})
            if self.session.trove.data:
                self.session.research.happened("SkillUse", fireType=3)
        if not self.form:  # the attacks in a Super are not another one
            self.session.nine.gifts.cast(self.place(skill))
            self.session.enchant.cast(self.place(skill))
            self.session.feats.cast(self.place(skill), MOVES in (conf.get("funcTagsList") or ()))
        if not self.form or self.place(skill) in ("activeSkill_1", "activeSkill_2"):
            self.session.traits.cast(skill, self.place(skill))
        elif not self.roam.press(skill):
            self.session.traits.blow(skill)
        if self.place(skill) in ("activeSkill_1", "activeSkill_2"):
            self.session.quests.helped()
        if conf.get("useEnergy") and skill not in osiris_fight.SKILLS:
            full = self.energy(conf["FireType"]) or float(conf["maxEnergy"])
            self.recharge(skill, max(0.0, full - conf["useEnergy"]))
            self.early[skill] = False

    def swing(self):
        """A heavy blow with a sword. It takes all the energy of the sword (the bar under the crosshair, which is that of the
        parry); if that was full, it hurts much more."""
        parry, now = info(self.known["Slot_slotData"][PARRY]["skillID"]), time.monotonic()
        full = now - self.swung > self.whets
        arm, _ = combat.weapon(self.session.ammo[self.session.slot][1])
        name = "maxChargedDamageRatio" if full else "maxNonChargedDamageRatio"
        self.swung, self.blow = now, arm.get(name + "PVE" if not self.session.others.pvp.equal else name, 1.0)
        self.session.perks.swing(full)
        self.hone(self.known)
        self.charge(parry, 0.0)

    @property
    def sharp(self):
        """Whether a sword is in his hands and has all its energy."""
        slot = self.known.get("Slot_slotData", {}).get(PARRY)
        return bool(slot) and time.monotonic() - self.swung > self.whets

    def sharpen(self, points=None):
        """The sword gets so much of its energy back, or all."""
        if slot := self.known.get("Slot_slotData", {}).get(PARRY):
            parry, now = info(slot["skillID"]), time.monotonic()
            seconds, most = self.whets, float(slot["maxEnergy"])
            has = most if points is None else min(most, most * min(1.0, (now - self.swung) / seconds) + points)
            self.swung = now - seconds * has / most - (0.01 if has >= most else 0.0)
            self.charge(parry, has)

    @property
    def whets(self):
        """How many seconds a sword takes to get all its energy back: the cd of its parry. OURS: that Charge Efficiency makes it faster in the
        measure in which it makes the energy of the parry come back faster (FixPerkData), and that the cd is that of the sword without anything."""
        slot = self.known.get("Slot_slotData", {}).get(PARRY)
        if not slot:
            return math.inf
        ammo = self.session.ammo.get(self.session.slot) or (None, None)
        arm, own = combat.weapon(ammo[1])[0], combat.table("WeaponData").get(ammo[1], {}).get("advChargeEfficiency", 0.0)
        base, each = arm.get("swordDefenseEnergyRecoveryRate", 0.0), arm.get("swordDefenseEnergyRecoveryRateCoe", 0.0)
        rate = base + each * own
        more = self.session.fittings.sum(ammo[0], "advChargeEfficiency")
        return number(info(slot["skillID"])["cd"]) / (1 + each * more / rate if rate else 1.0) / self.session.mythics.whet()

    def hone(self, made):
        """So fast the bar of a sword fills up for the client. made: the skills that he has or is about to get. Returns them."""
        slot = made.get("Slot_slotData", {}).get(PARRY)
        if slot and slot.get("maxEnergy") and "rateData" in slot:
            before, self.known = self.known, made
            rate = slot["maxEnergy"] / self.whets
            self.known = before
            if abs(rate - slot["rateData"]["base"]["rate"]) > 1e-3:
                slot["rateData"]["base"]["rate"] = rate
                if made is before:
                    self.set("Slot_slotData", PARRY, "rateData", value={"base": {"rate": rate, "endTime": -1.0}})
        return made

    @property
    def guard(self):
        """How much of a hit gets through to the player."""
        return (SUPER_GUARD if self.form else 1.0) * self.osiris.guard

    def enter(self, new, share=1.0):
        """The Super begins. A button shows the last skill it was given, so the fire button now has its attack. share: of its energy, for
        one that can begin before it is full."""
        self.osiris.mode = 0
        self.osiris.begin()
        self.form, self.until = new, time.monotonic() + new["keepEnergy"] * share
        if self.session.characters.role == osiris.ROLE:
            self.osiris.arrange()  # before the Super has the buttons: later it would take them back
        full = float(new["maxEnergy"])
        self.set("Slot_slotData", SUPER_ENERGY, value={
            "fireType": SUPER_ENERGY, "skillID": 0, "curEnergy": full * share, "maxEnergy": full, "useEnergy": 0.0,
            "rateData": {"base": {"rate": -full / new["keepEnergy"], "endTime": -1.0}}, "refreshTime": time.time(),
            "disable": False, "forbid": False, "stopRecover": False})
        attacks = prologue.skills(new["ReplaceSkills"])
        for skill in new["ReplaceSkills"]:
            self.set("SkillLite_skillData", skill, value=attacks["SkillLite_skillData"][skill])
            self.set("Slot_slotData", info(skill)["FireType"], value=attacks["Slot_slotData"][info(skill)["FireType"]])
        if self.gun:
            self.own_slot = prologue.strikes.hand(self.session, self.gun, True)
            self.hold(self.gun)
        self.session.set_props(self.session.avatar_id, {"SuperAbility_transformID": new["TransformID"]})
        if self.gun:
            self.draws = time.monotonic() + DRAWN
            self.session.set_props(self.session.avatar_id, {"Weapon_usingSlot": prologue.strikes.HAND})
        if new["TransformID"] == DUEL:
            self.aim(True)
        if said := self.roam.on:
            hotfix.send(self.session, hotfix.seen_from_behind(True, new.get("cameraConfig", {}).get("stand"), (said["speed"], said["walk"])))

    # ---- a Super with a gun of its own (roster.armed) ----
    @property
    def gun(self):
        """The weapon that he has only for his Super, while it lasts."""
        return self.form.get("tmpUseWeapon") if self.form and self.form["TransformID"] > roster.FORMS else None  # others of the game carry something too

    def draw(self):
        """The gun into his hands, whatever the client still waits for (the last argument): it waits for the end of a skill, but is not told that
        of the Super. While that lasts (hotfix.BLANK) it does not do it at all."""
        self.draws = None
        self.session.entity_call("Weapon.ServerSetWeapon", prologue.strikes.HAND, True, True, eid=self.session.avatar_id)

    def flew(self, weapon):
        """A bullet of that weapon has landed: he still has his own in his hands."""
        if self.gun and self.draws is None and weapon != self.gun:
            self.draws = time.monotonic()

    def fired(self):
        """A shot, hit or miss. After the last one it is over, as soon as that has landed and he has lowered the gun."""
        if self.gun and self.session.slot == prologue.strikes.HAND:
            self.session.traits.blow(self.form["skillID"])
            left = self.session.ammo[self.session.slot][2]
            self.session.log(f"Super: shot, {left} left")
            if left <= 0:
                self.until = min(self.until, time.monotonic() + LAST_SHOT)

    def shot(self, enemy, hit, prefab_id, closed=()):
        """What such a shot costs: a number of the ability, which grows with its level, and more at a weak spot. Not of the weapons and what makes them stronger."""
        skill, (_, bullet) = self.form["skillID"], combat.weapon(self.gun)
        first, level = number(GROWTH), self.session.relics.level(skill)
        cost = bullet["maxHitDamageMonster"] * (number(GROWTH, level) / first if first else 1.0)
        _, weak = self.session.combat.strength({"weaponID": self.gun}, False, prefab_id, hit, 1.0, closed)
        stronger = self.session.combat.skilled("superAbility") * self.session.traits.skill(enemy, skill, None) * (bullet.get("hitRatio", 1.0) if weak else 1.0)
        self.session.damage(enemy, hit, cost * stronger, weak, how=skill)
        self.session.traits.landed(enemy, skill, cost)

    def put_away(self):
        """He has his own weapon in his hands again."""
        self.draws = None
        session, me, hand = self.session, self.session.avatar_id, prologue.strikes.HAND
        if session.ammo.pop(hand, None):
            session.slot = self.own_slot
        if self.own_slot in session.equipped:
            self.hold(session.equipped[self.own_slot][1])
        session.entity_call("Weapon.ServerSetWeapon", self.own_slot, True, eid=me)
        session.set_props(me, {"Weapon_usingSlot": self.own_slot})

    def tick(self, now):
        """Ten times a second."""
        if self.silent and now > self.silent:
            self.speak()
        self.osiris.tick(now)
        self.corruption.tick(now)
        self.inborn.tick()
        knives.tick(self.session, now, lambda share: self.refund(VOWS, share))
        self.roam.tick(now)
        if self.gun and self.draws is not None and now >= self.draws:
            self.draw()
        for enemy, (until, again, cost, skill) in list(self.fires.items()):
            if self.session.monsters.get(enemy, 0) <= 0:  # the client puts out the fires of the dead
                del self.fires[enemy]
            elif now >= again:
                self.fires[enemy][1] += 1
                x, y, z = self.session.places[enemy]
                self.session.damage(enemy, {prologue.KEY_HIT_POS: [x, y + 1.0, z]}, cost, how=skill)
                if again >= until and self.fires.pop(enemy):
                    self.session.set_attr(enemy, ["BuffLite_syncBuffData", FIRE], None)
                    self.session.set_attr(enemy, ["BuffLite_detailBuffData", FIRE], None)
        if self.form and self.roam.busy:
            pass
        elif self.form and now > self.until + (0 if self.gun or self.roam.on else EXIT_AFTER):
            self.leave()
        elif self.form and now > self.until and not self.leaving:
            self.leaving = True
            self.session.set_props(self.session.avatar_id, {"SuperAbility_preExiting": True})

    def leave(self):
        """The Super is over: the client has said so, or did not answer."""
        if self.form:
            old, gun, roamed, self.form, self.leaving = self.form, self.gun, self.roam.on, None, False
            self.roam.clear()
            left = max(0.0, self.until - time.monotonic()) / old["keepEnergy"]
            if left and old.get("minUseEnergy"):  # what is left stays for the next one
                self.recharge(old["skillID"], left * info(old["skillID"])["maxEnergy"])
            self.osiris.hover(time.monotonic())  # at once: until then he hangs in the air with his gun
            self.blows.clear()
            if old["TransformID"] == DUEL:
                self.aim(False)
            if gun:
                self.put_away()
            self.session.entity_call("SuperAbility.ExitTransformServer", old["TransformID"], eid=self.session.avatar_id)
            self.session.set_props(self.session.avatar_id, {"SuperAbility_preExiting": False, "SuperAbility_transformID": 0})
            for skill in old["ReplaceSkills"]:
                self.set("SkillLite_skillData", skill, value=None)
                self.set("Slot_slotData", info(skill)["FireType"], value=None)
            self.set("Slot_slotData", SUPER_ENERGY, value=None)
            if roamed:
                hotfix.send(self.session, hotfix.seen_from_behind(False, old.get("cameraConfig", {}).get("stand"), hotfix.PACES))
                # the button of the step is that of an ability again: it shows the last skill that it was given
                for skill, one in self.known.get("SkillLite_skillData", {}).items():
                    if self.place(skill) in ("activeSkill_1", "activeSkill_2"):
                        self.set("SkillLite_skillData", skill, value=one)
                        self.session.entity_call("Slot.UpdateSlot", [info(skill)["FireType"]], True, eid=self.session.avatar_id)
            if self.session.characters.role == osiris.ROLE:
                self.osiris.arrange()
                self.osiris.repeat()
