"""Corrections for the running client, through its own call for them (PlayerAvatar.Hotfix, Account.Hotfix).

The client runs what it gets there: base64 of 16 bytes (a checksum it does not look at) and a marshalled code object. Its Python
(3.11) refuses to compile text ("Please compile the script in advance"), and it has its own numbers for the instructions. They
come from the user's copy of the game: runtime/opmap.json (tools/opmap.py). Without that file nothing is sent.
Only for small things that no message or property can do; each one is written out here."""
import base64
import json
import marshal
import os

import gate
import knives
import osiris
import roaming
import roster
import roster_story

OPMAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "runtime", "opmap.json")


LONG_TIME_OPEN = "TID_GameEvent_PY_All_LongTimeOpen"  # "Long term": the client's own text, which some events have, in all its languages
COMPARE = {"<": 0, "==": 2, "!=": 3, ">": 4}
STACK = 12


class Code(bytes):
    """A marshalled code object, as a constant of another one."""


def function(table, name, arguments, *instructions, values=(), rest=False):
    """A code object as CPython 3.11 marshals it. instructions: (name, argument), where the argument is the constant, name or variable
    itself, and for a jump the text of the label (a text on its own) to go to. values: the other variables besides the arguments.
    rest: the last three arguments are one that is only given by its name, *args and **kwargs."""
    numbers = {name: int(number, 16) for number, name in table["opnames"].items()}
    caches = {int(number, 16): count for number, count in table["caches"].items()}
    consts, names, variables = [], [], [*arguments, *values]

    def index(items, item):
        if not any(type(old) is type(item) and old == item for old in items):
            items.append(item)
        return next(i for i, old in enumerate(items) if type(old) is type(item) and old == item)
    places, at, lines = {}, 0, []
    for line in instructions:
        if isinstance(line, str):
            places[line] = at
            continue
        at += 1 + caches.get(numbers[line[0]], 0)
        lines.append((at, *line))
    text = b""
    for after, instruction, argument in lines:
        if instruction == "LOAD_CONST":
            argument = index(consts, argument)
        elif instruction in ("LOAD_FAST", "STORE_FAST"):
            argument = variables.index(argument)
        elif instruction == "COMPARE_OP":
            argument = COMPARE[argument]
        elif "JUMP" in instruction or instruction == "FOR_ITER":
            argument = abs(places[argument] - after)
        elif isinstance(argument, str):
            argument = index(names, argument)
        text += bytes([numbers[instruction], argument]) + bytes(2 * caches.get(numbers[instruction], 0))

    def dump(value):
        return bytes(value) if isinstance(value, Code) else marshal.dumps(value, 2)

    def number(value):
        return value.to_bytes(4, "little")
    flags = 3 if variables else 0  # CO_OPTIMIZED | CO_NEWLOCALS
    if rest:
        flags |= 12  # CO_VARARGS | CO_VARKEYWORDS
    return Code(b"c" + number(len(arguments) - 3 * rest) + number(0) + number(int(rest)) + number(STACK) + number(flags) + dump(text) +
                b"(" + number(len(consts)) + b"".join(map(dump, consts)) + dump(tuple(names)) + dump(tuple(variables)) +
                dump(b"\x20" * len(variables)) + dump("lightkeeper") + dump(name) * 2 + number(1) + dump(b"") * 2)


def call(method, *arguments, count=None):
    """A method of what is on the stack. count: how many arguments these instructions make, if it is not one each."""
    count = len(arguments) if count is None else count
    return [("LOAD_METHOD", method), *arguments, ("PRECALL", count), ("CALL", count)]


def replace(table, module, owner, name, new, package="NewGUI.GUIView.GachaUI", more=()):
    """The function `name` of a module (of the draws' screen), or of its class `owner`, becomes `new`; the old one is its last argument.
    more: what the arguments before that are if the caller leaves them out."""
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", (module,)), ("IMPORT_NAME", package),
                    ("IMPORT_FROM", module), *([("LOAD_ATTR", owner)] if owner else []), ("STORE_NAME", "owner"), ("POP_TOP", 0),
                    *[("LOAD_CONST", value) for value in more],
                    ("LOAD_NAME", "owner"), ("LOAD_ATTR", name), ("BUILD_TUPLE", len(more) + 1), ("LOAD_CONST", new), ("MAKE_FUNCTION", 1),
                    ("LOAD_NAME", "owner"), ("STORE_ATTR", name), ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def replace_whole(table, package, owner, name, new):
    """The same for a method of the class `owner` in the module `package`, whatever arguments it is called with: new is a function with rest, and gets the old one as old."""
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", (owner,)), ("IMPORT_NAME", package),
                    ("IMPORT_FROM", owner), ("STORE_NAME", "owner"), ("POP_TOP", 0),
                    ("LOAD_CONST", "old"), ("LOAD_NAME", "owner"), ("LOAD_ATTR", name), ("BUILD_MAP", 1), ("LOAD_CONST", new), ("MAKE_FUNCTION", 2),
                    ("LOAD_NAME", "owner"), ("STORE_ATTR", name), ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def opnames():
    """The user's table of the instructions, or None."""
    try:
        with open(OPMAP, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return None


def prices(leaves):
    """Goods that the client would sell for money cost Lumia Leaves: {its number for them: how many}.

    UIRechargeUtils.GetRechargeData, what there is to know about them:
        def goods(key, old):
            return GOODS.get(key) or old(key)

    The client writes "currency_name currency" on the button. It only sells what has a productID, which nobody but the server gets to see."""
    table = opnames()
    if not table or not leaves:
        return []
    known = {key: {"productID": "lightkeeper." + key, "currency": str(number), "currency_name": "Lumia Leaf", "kind": "Normal"}
             for key, number in leaves.items()}
    goods = function(table, "goods", ("key", "old"), ("RESUME", 0), ("LOAD_CONST", known), *call("get", ("LOAD_FAST", "key")),
                     ("JUMP_IF_TRUE_OR_POP", "end"), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "key"), ("PRECALL", 1), ("CALL", 1),
                     "end", ("RETURN_VALUE", 0))
    return [replace(table, "UIRechargeUtils", None, "GetRechargeData", goods, package="Core.UI")]


GHOST_LOWER = 89  # how far the bubble of Zev is below where the client puts that of a Ghost: right above his name, as in the recording
MINUS, DIVIDED = 10, 11  # BINARY_OP


def ghost_bubble(images):
    """The pictures that only Zev shows are in the bubble of a Ghost, with the green frame and beside him, not in that of a player.

    NpcTalkBubbleUI.RefreshData, what a bubble looks like:
        def bubble(self, data, old):
            if data.get("image") in IMAGES:
                data["exData"] = {"bubbleType": 1}  # Ghost
                data["offset"] = None  # a used bubble is moved over his head after this, as for a player
                self.setPosition(self.basePosition)  # and a new one before
                self.setPositionY(self.getPositionY() - GHOST_LOWER)
            old(self, data)

    By itself the client only asks for this one in an effect of a skill (CreateTalkBubble), and for text."""
    table = opnames()
    if not table:
        return []
    bubble = function(
        table, "bubble", ("self", "data", "old"), ("RESUME", 0), ("LOAD_FAST", "data"), *call("get", ("LOAD_CONST", "image")),
        ("LOAD_CONST", tuple(images)), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("LOAD_CONST", {"bubbleType": 1}), ("LOAD_FAST", "data"), ("LOAD_CONST", "exData"), ("STORE_SUBSCR", 0),
        ("LOAD_CONST", None), ("LOAD_FAST", "data"), ("LOAD_CONST", "offset"), ("STORE_SUBSCR", 0),
        ("LOAD_FAST", "self"), *call("setPosition", ("LOAD_FAST", "self"), ("LOAD_ATTR", "basePosition"), count=1), ("POP_TOP", 0),
        ("LOAD_FAST", "self"), *call("setPositionY", ("LOAD_FAST", "self"), *call("getPositionY"), ("LOAD_CONST", GHOST_LOWER),
                                     ("BINARY_OP", MINUS), count=1), ("POP_TOP", 0),
        "end", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "data"), ("PRECALL", 2), ("CALL", 2), ("RETURN_VALUE", 0))
    return [replace(table, "NpcTalkBubbleUI", "NpcTalkBubbleUI", "RefreshData", bubble, package="NewGUI.GUIView.NameBarUI")]


def long_term(pool):
    """For one pool of the draws that never closes: no countdown and no dates.

    GachaUtil.GetPoolRemindTimeStr, the time that is left:
        def label(pool, old):
            return (LONG_TIME_OPEN, {}) if pool == POOL else old(pool)

    DetailTitleItemUI.SetData, the text of DETAILS. Its first line only says when the draws start and end; the label keeps it with the
    names of the parts of the dates. A language where they are elsewhere keeps the whole text:
        def details(self, data, old):
            old(self, data)
            if data["poolID"] == POOL:
                first, line, rest = self.txtContent.getString().partition("\\n")
                if "{end_year}" in first and rest and "{" not in rest:
                    self.txtContent.setStringEx(rest)
                    self.setContentHeight(self.txtContent.getVirtualRendererSize().height + 122)  # as SetData does

    GachaRuleUI.SwitchPool, the line above the draw history, which has the same dates:
        def history(self, pool, old):
            old(self, pool)
            if pool == POOL:
                self["PanelMove.TxtDepict"].setStringByKey(LONG_TIME_OPEN)"""
    table = opnames()
    if not table:
        return []
    otherwise, end = ("POP_JUMP_FORWARD_IF_FALSE", "end"), ["end", ("LOAD_CONST", None), ("RETURN_VALUE", 0)]
    this_pool = [("LOAD_CONST", pool), ("COMPARE_OP", "=="), otherwise]
    text = [("LOAD_FAST", "self"), ("LOAD_ATTR", "txtContent")]

    def old(argument):
        return [("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", argument), ("PRECALL", 2), ("CALL", 2),
                ("POP_TOP", 0)]
    label = function(table, "label", ("pool", "old"), ("RESUME", 0), ("LOAD_FAST", "pool"), *this_pool,
                     ("LOAD_CONST", LONG_TIME_OPEN), ("BUILD_MAP", 0), ("BUILD_TUPLE", 2), ("RETURN_VALUE", 0),
                     "end", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "pool"), ("PRECALL", 1), ("CALL", 1), ("RETURN_VALUE", 0))
    details = function(
        table, "details", ("self", "data", "old"), *old("data"), ("LOAD_FAST", "data"), ("LOAD_CONST", "poolID"), ("BINARY_SUBSCR", 0), *this_pool,
        *text, *call("getString"), *call("partition", ("LOAD_CONST", "\n")),
        ("UNPACK_SEQUENCE", 3), ("STORE_FAST", "first"), ("STORE_FAST", "line"), ("STORE_FAST", "rest"),
        ("LOAD_CONST", "{end_year}"), ("LOAD_FAST", "first"), ("CONTAINS_OP", 0), otherwise, ("LOAD_FAST", "rest"), otherwise,
        ("LOAD_CONST", "{"), ("LOAD_FAST", "rest"), ("CONTAINS_OP", 1), otherwise,
        *text, *call("setStringEx", ("LOAD_FAST", "rest")), ("POP_TOP", 0),
        ("LOAD_FAST", "self"), ("LOAD_METHOD", "setContentHeight"), *text, *call("getVirtualRendererSize"), ("LOAD_ATTR", "height"),
        ("LOAD_CONST", 122), ("BINARY_OP", 0), ("PRECALL", 1), ("CALL", 1), ("POP_TOP", 0), *end, values=("first", "line", "rest"))
    history = function(
        table, "history", ("self", "pool", "old"), *old("pool"), ("LOAD_FAST", "pool"), *this_pool,
        ("LOAD_FAST", "self"), ("LOAD_CONST", "PanelMove.TxtDepict"), ("BINARY_SUBSCR", 0),
        *call("setStringByKey", ("LOAD_CONST", LONG_TIME_OPEN)), ("POP_TOP", 0), *end)
    return [replace(table, "GachaUtil", None, "GetPoolRemindTimeStr", label),
            replace(table, "GachaRuleUI", "DetailTitleItemUI", "SetData", details),
            replace(table, "GachaRuleUI", "GachaRuleUI", "SwitchPool", history)]


def fishing_last():
    """At a pond the client offers to fish twice a second, over whatever else is there to be used or picked up (PlayerFishComponent.
    OnCanFishChanged sets customEntityInteracting). It has a second kind of offer that gives way to the others, and this makes it one:

        def offer(self, before, pond, old):
            who, timer = self.entity.InteractAvatar, self.entity.Timer
            if pond and who.sendProxyDataLen and timer.HasTimer("CheckCanFish"):
                return  # something else is offered; the timer asks again
            who.customEntityInteractingLowPriority = False
            old(self, before, pond)
            if not who.customEntityInteracting:
                who.RefreshInteractUI(None)  # old has offered nothing: away with the button that is still there
            elif timer.HasTimer("CheckCanFish"):
                who.customEntityInteracting = False
                who.customEntityInteractingLowPriority = True

    The client takes its button away when customEntityInteracting goes from True to False. Here it is False already, so without that line "Fish"
    stayed on the screen until something else was offered."""
    table = opnames()
    if not table:
        return []
    done = [("LOAD_CONST", None), ("RETURN_VALUE", 0)]
    who, low = ("LOAD_FAST", "who"), "customEntityInteractingLowPriority"
    waits = [("LOAD_FAST", "self"), ("LOAD_ATTR", "entity"), ("LOAD_ATTR", "Timer"), *call("HasTimer", ("LOAD_CONST", "CheckCanFish"))]

    def unless(label):
        return "POP_JUMP_FORWARD_IF_FALSE", label
    offer = function(
        table, "offer", ("self", "before", "pond", "old"), ("RESUME", 0),
        ("LOAD_FAST", "self"), ("LOAD_ATTR", "entity"), ("LOAD_ATTR", "InteractAvatar"), ("STORE_FAST", "who"),
        ("LOAD_FAST", "pond"), unless("ask"), who, ("LOAD_ATTR", "sendProxyDataLen"), unless("ask"), *waits, unless("ask"), *done,
        "ask", ("LOAD_CONST", False), who, ("STORE_ATTR", low),
        ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "before"), ("LOAD_FAST", "pond"),
        ("PRECALL", 3), ("CALL", 3), ("POP_TOP", 0),
        who, ("LOAD_ATTR", "customEntityInteracting"), unless("away"), *waits, unless("end"),
        ("LOAD_CONST", False), who, ("STORE_ATTR", "customEntityInteracting"), ("LOAD_CONST", True), who, ("STORE_ATTR", low),
        "end", *done,
        "away", who, *call("RefreshInteractUI", ("LOAD_CONST", None)), ("POP_TOP", 0), *done, values=("who",))
    return [replace(table, "PlayerFishComponent", "PlayerFishComponent", "OnCanFishChanged", offer, "Component.PlayerAvatarComponent")]


def mouse_in_films():
    """In a film the client does nothing with the buttons of the mouse, only with the keyboard (MouseBase.DoKeyCodeFunc asks whether the
    camera may turn). So whoever has Interact on a mouse button cannot draw the sword of the prologue, which waits for it:

        def press(self, event, key, old):
            result = old(self, event, key)
            for functions in self._inputfuncs.get(event, {}).get(key, {}).values():
                for do in functions:
                    if do.__name__ == "Interact" and not Game.Player.Movie.CanRotateCamInPCorGamepad():
                        do()
            return result

    Game is not among the globals of ours, but among those of the old one."""
    table = opnames()
    if not table:
        return []
    press = function(
        table, "press", ("self", "event", "key", "old"), ("RESUME", 0),
        ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "event"), ("LOAD_FAST", "key"), ("PRECALL", 3), ("CALL", 3),
        ("STORE_FAST", "result"),
        ("LOAD_FAST", "self"), ("LOAD_ATTR", "_inputfuncs"), *call("get", ("LOAD_FAST", "event"), ("LOAD_CONST", {})),
        *call("get", ("LOAD_FAST", "key"), ("LOAD_CONST", {})), *call("values"), ("GET_ITER", 0),
        "lists", ("FOR_ITER", "end"), ("GET_ITER", 0),
        "one", ("FOR_ITER", "lists again"), ("STORE_FAST", "do"),
        ("LOAD_FAST", "do"), ("LOAD_ATTR", "__name__"), ("LOAD_CONST", "Interact"), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "next"),
        ("LOAD_FAST", "old"), ("LOAD_ATTR", "__globals__"), ("LOAD_CONST", "Game"), ("BINARY_SUBSCR", 0),
        ("LOAD_ATTR", "Player"), ("LOAD_ATTR", "Movie"), *call("CanRotateCamInPCorGamepad"),
        ("POP_JUMP_FORWARD_IF_TRUE", "next"),
        ("PUSH_NULL", 0), ("LOAD_FAST", "do"), ("PRECALL", 0), ("CALL", 0), ("POP_TOP", 0),
        "next", ("JUMP_BACKWARD", "one"),
        "lists again", ("JUMP_BACKWARD", "lists"),
        "end", ("LOAD_FAST", "result"), ("RETURN_VALUE", 0), values=("result", "do"))
    return [replace(table, "MouseController", "MouseBase", "DoKeyCodeFunc", press, "Core.Input")]


def peaceful_places():
    """Where nobody fights, as in Haven, there is a button to throw what the player carries, and it is only seen then. The fire key of the PC
    controls presses it all the same, and he shoots a blue ray with his bare hands. CombatInNoCombatUI.CmdShot, what the button does:

        def shot(self, old):
            if self["PanelShoot"].isVisible():
                old(self)"""
    table = opnames()
    if not table:
        return []
    shot = function(
        table, "shot", ("self", "old"), ("RESUME", 0), ("LOAD_FAST", "self"), ("LOAD_CONST", "PanelShoot"), ("BINARY_SUBSCR", 0),
        *call("isVisible"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("PRECALL", 1), ("CALL", 1), ("POP_TOP", 0),
        "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0))
    return [replace(table, "CombatInNoCombatUI", "CombatInNoCombatUI", "CmdShot", shot, "NewGUI.GUIView.MainUI")]


AIM = 7  # UConst.UIEnum.AIM


def no_aim_in_supers():
    """While a Super lasts there is no button to aim: its data says so (disableActionList, by the numbers of the buttons). The aim key of the PC
    controls does not look there, and the weapon of the Super is gone from the hands while it is held. PlayerWeaponComponent.CmdOpenScope,
    what the key does:

        def aim(self, isAuto, old):
            if AIM not in self.entity.SuperAbility.GetTransformData().get("disableActionList", ()):
                return old(self, isAuto)"""
    table = opnames()
    if not table:
        return []
    aim = function(
        table, "aim", ("self", "isAuto", "old"), ("RESUME", 0), ("LOAD_CONST", AIM),
        ("LOAD_FAST", "self"), ("LOAD_ATTR", "entity"), ("LOAD_ATTR", "SuperAbility"), *call("GetTransformData"),
        *call("get", ("LOAD_CONST", "disableActionList"), ("LOAD_CONST", ())), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "may"),
        ("LOAD_CONST", None), ("RETURN_VALUE", 0),
        "may", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "isAuto"), ("PRECALL", 2), ("CALL", 2), ("RETURN_VALUE", 0))
    return [replace(table, "PlayerWeaponComponent", "PlayerWeaponComponent", "CmdOpenScope", aim, "Component.PlayerAvatarComponent", more=(False,))]


def one_shot_a_press(table, guns):
    """The gun of a Super (roster.armed) shoots once for each press. Whether a weapon goes on while the button is held is not in its row, but in how
    the player wants that kind to shoot, and a gun does not even ask the weapon. OperatorGun.IsAuto:

        def auto(self, old):
            weapon = self.entity.Weapon.weapon
            return False if weapon and weapon.weaponID in GUNS else old(self)"""
    auto = function(
        table, "auto", ("self", "old"), ("RESUME", 0), ("LOAD_FAST", "self"), ("LOAD_ATTR", "entity"), ("LOAD_ATTR", "Weapon"), ("LOAD_ATTR", "weapon"),
        ("STORE_FAST", "weapon"), ("LOAD_FAST", "weapon"), ("POP_JUMP_FORWARD_IF_FALSE", "other"),
        ("LOAD_FAST", "weapon"), ("LOAD_ATTR", "weaponID"), ("LOAD_CONST", guns), ("CONTAINS_OP", 0),
        ("POP_JUMP_FORWARD_IF_FALSE", "other"), ("LOAD_CONST", False), ("RETURN_VALUE", 0),
        "other", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("PRECALL", 1), ("CALL", 1), ("RETURN_VALUE", 0), values=("weapon",))
    return replace(table, "OperatorGun", "OperatorGun", "IsAuto", auto, "Scene.Entities.Skill")


SHOT_FIRE = "e303a1fire", "e303a1firefps"  # what the client plays on the gun with each bullet of Blazing Shot, in third and in first person
SHOT_BEAM = "e303a1beam"  # and along the way of the bullet


def no_fire_in_hand(table, own):
    """Who throws something with Blazing Shot ("release") has no gun there that the fire of the shots could come from. The bullets do not need it.
    WeaponSFXComponent.PlayEffectWhenValid, that of the guns:

        def quiet(self, effectId, *args, old, **kwargs):
            if effectId in SHOT_FIRE and self.entity.holder.Role.roleID in OWN: return None
            return old(self, effectId, *args, **kwargs)"""
    quiet = function(
        table, "quiet", ("self", "effectId", "old", "args", "kwargs"), ("RESUME", 0),
        ("LOAD_FAST", "effectId"), ("LOAD_CONST", SHOT_FIRE), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "other"),
        ("LOAD_FAST", "self"), ("LOAD_ATTR", "entity"), ("LOAD_ATTR", "holder"), ("LOAD_ATTR", "Role"), ("LOAD_ATTR", "roleID"),
        ("LOAD_CONST", tuple(own)), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "other"), ("LOAD_CONST", None), ("RETURN_VALUE", 0),
        "other", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "effectId"), ("BUILD_TUPLE", 2), ("LOAD_FAST", "args"),
        ("BINARY_OP", 0), ("LOAD_FAST", "kwargs"), ("CALL_FUNCTION_EX", 1), ("RETURN_VALUE", 0), rest=True)
    return replace_whole(table, "Component.WeaponSystemComponent.WeaponSFXComponent", "WeaponSFXComponent", "PlayEffectWhenValid", quiet)


def unseen_shots(table, own):
    """The bullets of who throws something with Blazing Shot fly unseen, and as fast as that: the hit comes when it is there. BulletManager.CreateBulletByCAID:

        def unseen(self, bulletCAID, args, *more, old, **kwargs):
            if args.get("trajectoryEffectID") == SHOT_BEAM and Game.Player.Role.roleID in OWN:
                args["trajectoryEffectID"] = ""
                args["bulletSpeed"] = args["initSpeed"] = knives.SPEED
            return old(self, bulletCAID, args, *more, **kwargs)"""
    package = "Scene.Entities.Bullet.BulletManager"
    unseen = function(
        table, "unseen", ("self", "bulletCAID", "args", "old", "more", "kwargs"), ("RESUME", 0),
        ("LOAD_FAST", "args"), *call("get", ("LOAD_CONST", "trajectoryEffectID")), ("LOAD_CONST", SHOT_BEAM), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "shoot"),
        ("LOAD_CONST", 0), ("LOAD_CONST", ("Game",)), ("IMPORT_NAME", package), ("IMPORT_FROM", "Game"), ("LOAD_ATTR", "Player"), ("LOAD_ATTR", "Role"),
        ("LOAD_ATTR", "roleID"), ("STORE_FAST", "role"), ("POP_TOP", 0),
        ("LOAD_FAST", "role"), ("LOAD_CONST", tuple(own)), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "shoot"),
        *(one for name, value in (("trajectoryEffectID", ""), ("bulletSpeed", knives.SPEED), ("initSpeed", knives.SPEED))
          for one in (("LOAD_CONST", value), ("LOAD_FAST", "args"), ("LOAD_CONST", name), ("STORE_SUBSCR", 0))),
        "shoot", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "bulletCAID"), ("LOAD_FAST", "args"), ("BUILD_TUPLE", 3), ("LOAD_FAST", "more"),
        ("BINARY_OP", 0), ("LOAD_FAST", "kwargs"), ("CALL_FUNCTION_EX", 1), ("RETURN_VALUE", 0), values=("role",), rest=True)
    return replace_whole(table, package, "BulletManager", "CreateBulletByCAID", unseen)


def one_lock(table, own):
    """Who throws a single knife marks only one enemy: the one nearest to where he looks, and another one as he turns. Effect 1474 sorts whom it finds by their
    angle to the camera, 20 times a second, and takes the first six. LogicArgFunc.SortEntityIDListByCameraAngle, which only this effect uses:

        def nearest(entityIDList, checkWeakBone, old):
            found = old(entityIDList, checkWeakBone)
            if found and Game.Player.Role.roleID in OWN: return [found[0]]
            return found"""
    nearest = function(
        table, "nearest", ("entityIDList", "checkWeakBone", "old"), ("RESUME", 0),
        ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "entityIDList"), ("LOAD_FAST", "checkWeakBone"), ("PRECALL", 2), ("CALL", 2), ("STORE_FAST", "found"),
        ("LOAD_FAST", "found"), ("POP_JUMP_FORWARD_IF_FALSE", "all"),
        ("LOAD_CONST", 0), ("LOAD_CONST", ("Game",)), ("IMPORT_NAME", "Scene.Entities.Bullet.BulletManager"), ("IMPORT_FROM", "Game"), ("LOAD_ATTR", "Player"),
        ("LOAD_ATTR", "Role"), ("LOAD_ATTR", "roleID"), ("STORE_FAST", "role"), ("POP_TOP", 0),
        ("LOAD_FAST", "role"), ("LOAD_CONST", tuple(own)), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "all"),
        ("LOAD_FAST", "found"), ("LOAD_CONST", 0), ("BINARY_SUBSCR", 0), ("BUILD_LIST", 1), ("RETURN_VALUE", 0),
        "all", ("LOAD_FAST", "found"), ("RETURN_VALUE", 0), values=("found", "role"))
    return replace(table, "LogicArgFunc", None, "SortEntityIDListByCameraAngle", nearest, package="Scene.Entities.Skill.SkillLite")


RANGE = "hn14"  # DestinationMapData: the Training Ground on the map of Haven, MapUITool.SHOOTING_TARGETS


def picture(skill, button, icon):
    """Another picture for an ability of the player and for its button; None: its own again. The client has this for its buffs (LogicEffect.ChangeSkillBtnIcon),
    but only that of Wolf brings one, and no message does:
        Game.Player.SkillLite.GetSkillObjBySkillID(skill).SetCustomIcon(icon)  # for when the buttons are made anew
        if Game.CombatUI: Game.CombatUI.combatCommon.combatUIBtnsController.OverWriteIcon(button, icon)"""
    if not (table := opnames()):
        return []
    game, buttons = ("LOAD_NAME", "Game"), [("LOAD_ATTR", name) for name in ("CombatUI", "combatCommon", "combatUIBtnsController")]
    return [function(
        table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("Game",)), ("IMPORT_NAME", "Scene.Entities.Manager.EntityManager"),
        ("IMPORT_FROM", "Game"), ("STORE_NAME", "Game"), ("POP_TOP", 0),
        game, ("LOAD_ATTR", "Player"), ("LOAD_ATTR", "SkillLite"), *call("GetSkillObjBySkillID", ("LOAD_CONST", skill)),
        *call("SetCustomIcon", ("LOAD_CONST", icon)), ("POP_TOP", 0),
        game, buttons[0], ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        game, *buttons, *call("OverWriteIcon", ("LOAD_CONST", button), ("LOAD_CONST", icon)), ("POP_TOP", 0),
        "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0))]


PACES = 7.2, 4.75  # metres a second, running and otherwise: Const.AvatarStandSpeeds of the client, and the most that it allows with any bonus
MOST_PACES = 10.5, 6.4
WALKS_MOST = 6.0  # Const.AvatarWalkSpeedMax: EntityBehavior.SetMoveSpeed cuts off a second time


def seen_from_behind(on, camera=None, paces=None):
    """While a Super with "roam" lasts one sees him, as in the game's own ones: who plays in first person would only see arms. The client has a lock for it,
    with a name for each who wants it, and goes back to the player's own view with the last one (CameraManager.SetLockTpsMode):
        Game.CameraManager.SetLockTpsMode("lightkeeper", on)
    The weapon of the kit's own Super, such as the scythe of Gwynn, is not on his back meanwhile. It has to be in his row: without one the client makes no player.
        Game.Player.Weapon.SetCarryWeaponVisible("lightkeeper", not on)
    camera: that of his Super (roster.camera). As soon as the movement of the cast is over the client forces the one of every day, whatever stands above it
    (PlayerWeaponComponent.SwitchCameraNew). So that one is ours as long as it lasts, and has its own name again before the lock is gone:
        CameraLocationDataEnum.ENUM_TPS_STAND = camera  # or "TPS_STAND"
        Game.CamMachine.CamPlacer.Enter(camera)  # or Exit, after the other two
    paces: how fast he runs and how fast he is otherwise, as long as it lasts. The factors of the form do nothing in a "roam": the client reads them once
    SuperAbility.EnterTransform has run, which the movement of our blank skill does not call. And attributes (incFlexibleSpeed) end at half as much again:
        Const.AvatarStandSpeeds = 0, 3.375, walk, run
        Const.AvatarSpeedSprintLimit, Const.AvatarSpeedWalkLimit = (6.8, most), (0, most)
        Const.AvatarWalkSpeedMax = most
        Game.Player.Behavior.UpdateSpeed()"""
    if not (table := opnames()):
        return []
    run, walk = paces if on and paces else PACES
    most = [max(pair) for pair in zip((run, walk), MOST_PACES)]
    return [function(
        table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("Game",)), ("IMPORT_NAME", "Scene.Entities.Manager.EntityManager"),
        ("IMPORT_FROM", "Game"), ("STORE_NAME", "Game"), ("POP_TOP", 0),
        *([("LOAD_CONST", 0), ("LOAD_CONST", ("CameraLocationDataEnum",)), ("IMPORT_NAME", "Component.PlayerAvatarComponent.PlayerWeaponComponent"),
           ("IMPORT_FROM", "CameraLocationDataEnum"), ("STORE_NAME", "names"), ("POP_TOP", 0),
           ("LOAD_CONST", camera if on else "TPS_STAND"), ("LOAD_NAME", "names"), ("STORE_ATTR", "ENUM_TPS_STAND")] if camera else []),
        ("LOAD_NAME", "Game"), ("LOAD_ATTR", "CameraManager"), *call("SetLockTpsMode", ("LOAD_CONST", "lightkeeper"), ("LOAD_CONST", on)), ("POP_TOP", 0),
        *[("LOAD_NAME", "Game"), ("LOAD_ATTR", "Player"), ("LOAD_ATTR", "Weapon")], *call("SetCarryWeaponVisible", ("LOAD_CONST", "lightkeeper"), ("LOAD_CONST", not on)), ("POP_TOP", 0),
        *([("LOAD_CONST", 0), ("LOAD_CONST", ("Const",)), ("IMPORT_NAME", "Component.PlayerAvatarComponent.PlayerBehavior"), ("IMPORT_FROM", "Const"), ("STORE_NAME", "Const"), ("POP_TOP", 0),
           *[step for name, value in (("AvatarStandSpeeds", (0.0, 3.375, walk, run)), ("AvatarSpeedSprintLimit", (6.8, most[0])), ("AvatarSpeedWalkLimit", (0, most[1])),
                                        ("AvatarWalkSpeedMax", max(walk, WALKS_MOST)))
             for step in (("LOAD_CONST", value), ("LOAD_NAME", "Const"), ("STORE_ATTR", name))],
           ("LOAD_NAME", "Game"), ("LOAD_ATTR", "Player"), ("LOAD_ATTR", "Behavior"), *call("UpdateSpeed"), ("POP_TOP", 0)] if paces else []),
        *([("LOAD_NAME", "Game"), ("LOAD_ATTR", "CamMachine"), ("LOAD_ATTR", "CamPlacer"), *call("Enter" if on else "Exit", ("LOAD_CONST", camera)), ("POP_TOP", 0)] if camera else []),
        ("LOAD_CONST", None), ("RETURN_VALUE", 0))]


def range_on_map():
    """The map of Haven shows the way to the Training Ground only to who is in a clan, and there are no clans here. RadarMapComponent.GetEntranceArgs,
    what the map asks about such a place:

        def entrance(self, target, old):
            found = old(self, target)
            if target == RANGE:
                found["visible"] = True
            return found"""
    table = opnames()
    if not table:
        return []
    entrance = function(
        table, "entrance", ("self", "target", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"),
        ("LOAD_FAST", "target"), ("PRECALL", 2), ("CALL", 2), ("STORE_FAST", "found"), ("LOAD_FAST", "target"), ("LOAD_CONST", RANGE),
        ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "end"), ("LOAD_CONST", True), ("LOAD_FAST", "found"), ("LOAD_CONST", "visible"),
        ("STORE_SUBSCR", 0), "end", ("LOAD_FAST", "found"), ("RETURN_VALUE", 0), values=("found",))
    return [replace(table, "RadarMapComponent", "RadarMapComponent", "GetEntranceArgs", entrance, "Component.PlayerAvatarComponent")]


LUMIA_ROW, LEAF = 1000, 2200001  # the number of the row, after all others


def lumia(leaves):
    """Lumia Leaves on top of what some rewards hold (rewards.leaves), wherever the client shows what is in them. leaves: {reward: how many}.
    RewardManager.GetRewardConfigList, the rows of a reward for a reward level:

        def rows(self, reward, level, with_keys, old):
            found = old(self, reward, level, with_keys)
            if with_keys and reward in LEAVES:  # only for the previews
                found.append(LEAVES[reward])
            return found"""
    table = opnames()
    if not table or not leaves:
        return []
    added = {reward: (LUMIA_ROW, {"dropID": str(LEAF), "dropWeight": float(number), "noCostCull": False, "number": reward, "source": reward})
             for reward, number in leaves.items()}
    more = function(
        table, "rows", ("self", "reward", "level", "with_keys", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"),
        ("LOAD_FAST", "self"), ("LOAD_FAST", "reward"), ("LOAD_FAST", "level"), ("LOAD_FAST", "with_keys"), ("PRECALL", 4), ("CALL", 4),
        ("STORE_FAST", "found"), ("LOAD_FAST", "with_keys"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("LOAD_FAST", "reward"), ("LOAD_CONST", added), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("LOAD_FAST", "found"), *call("append", ("LOAD_CONST", added), ("LOAD_FAST", "reward"), ("BINARY_SUBSCR", 0), count=1), ("POP_TOP", 0),
        "end", ("LOAD_FAST", "found"), ("RETURN_VALUE", 0), values=("found",))
    return [replace(table, "RewardManager", "RewardManager", "GetRewardConfigList", more, "NewGUI.GUIManager", more=(False,))]


MARKER = "/sdcard/lightkeeper-preview-role"


def osiris_mark(text):
    """Tells the loader where he is to be seen besides the world (own_body.c): the character ("h113") on the character screen, "film" in a film,
    as the most valuable player and on the results screen, and nothing elsewhere."""
    return [("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "builtins"),
            *call("open", ("LOAD_CONST", MARKER), ("LOAD_CONST", "w")), *call("write", text), ("POP_TOP", 0)]


def osiris_mark_after(was, now):
    """The same, but only if it said `was` until now: another screen may have written it since. Needs a variable "file"."""
    return [("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "builtins"),
            *call("open", ("LOAD_CONST", MARKER), ("LOAD_CONST", "a+")), ("STORE_FAST", "file"),
            ("LOAD_FAST", "file"), *call("seek", ("LOAD_CONST", 0)), ("POP_TOP", 0),
            ("LOAD_FAST", "file"), *call("read"), ("LOAD_CONST", was), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
            *osiris_mark(("LOAD_CONST", now)), "end"]


def osiris_preview_role(table, own):
    """Write a local marker when the character screen selects or hides a role. own: the characters with a body of their own."""
    def report(module, method, role):
        code = function(
            table, "report_preview_role", ("self", "old"),
            ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"),
            ("PRECALL", 1), ("CALL", 1), ("STORE_FAST", "result"),
            *role, ("LOAD_CONST", own), ("CONTAINS_OP", 0),
            ("POP_JUMP_FORWARD_IF_FALSE", "other"),
            *role, ("JUMP_FORWARD", "write"),
            "other", ("LOAD_CONST", ""),
            "write", ("STORE_FAST", "marker"),
            *osiris_mark(("LOAD_FAST", "marker")), ("LOAD_FAST", "result"), ("RETURN_VALUE", 0),
            values=("result", "marker"))
        return replace(table, module, module, method, code, package="NewGUI.GUIView.CharacterUI")

    return [
        report("CharacterUIManager", "_ChangeTopRole", [("LOAD_FAST", "self"), ("LOAD_ATTR", "roleID")]),
        report("CharacterMainUI", "OnUIHide", [("LOAD_CONST", None)]),
    ]


def osiris_result(table, own):
    """No sword beside him after an activity: his relic is his bracers, and those are on his body. The new characters (own) have that of their kit.

    ResultViceWorldController._CreateRelics, what the characters there have with them:
        def relics(self, avatar, data, role, old):
            if role == ROLE:
                self.reliquaryActor[avatar] = []  # _AttachReliquary looks there for everybody
                mark("film")
                return
            if role in OWN:
                mark("film")
            old(self, avatar, data, role)

    ResultViceWorldController.Destroy:
        def over(self, old):
            mark("")
            old(self)"""
    relics = function(
        table, "relics", ("self", "avatar", "data", "role", "old"), ("RESUME", 0),
        ("LOAD_FAST", "role"), ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "other"),
        ("BUILD_LIST", 0), ("LOAD_FAST", "self"), ("LOAD_ATTR", "reliquaryActor"), ("LOAD_FAST", "avatar"), ("STORE_SUBSCR", 0),
        *osiris_mark(("LOAD_CONST", "film")), ("LOAD_CONST", None), ("RETURN_VALUE", 0),
        "other", ("LOAD_FAST", "role"), ("LOAD_CONST", own), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "all"), *osiris_mark(("LOAD_CONST", "film")),
        "all", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), *[("LOAD_FAST", name) for name in ("self", "avatar", "data", "role")],
        ("PRECALL", 4), ("CALL", 4), ("RETURN_VALUE", 0))
    over = function(
        table, "over", ("self", "old"), ("RESUME", 0), *osiris_mark(("LOAD_CONST", "")),
        ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("PRECALL", 1), ("CALL", 1), ("RETURN_VALUE", 0))
    screen = "ResultViceWorldController"
    return [replace(table, screen, screen, name, new, package="NewGUI.GUIView.ResultUI") for name, new in (("_CreateRelics", relics), ("Destroy", over))]


def osiris_film(table, own):
    """The film of the most valuable player is that of Tan-2: he has the same moves, and none of his own. The same for the new characters.

    MovieComponent.PlayMVPMontagePersonal, which takes the film from the fightMontage of a character. His is empty, so that he does not come
    in with it on the character screen:
        def film(self, roleID, dressID, readyCallback=None, old=old):  # called by these names
            if roleID in OWN:
                roleID = LIKE
                mark("film")
            else:
                mark("")
            old(self, roleID, dressID, readyCallback)"""
    film = function(
        table, "film", ("self", "roleID", "dressID", "readyCallback", "old"), ("RESUME", 0),
        ("LOAD_FAST", "roleID"), ("LOAD_CONST", own), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "other"),
        ("LOAD_CONST", osiris.LIKE), ("STORE_FAST", "roleID"), *osiris_mark(("LOAD_CONST", "film")), ("JUMP_FORWARD", "play"),
        "other", *osiris_mark(("LOAD_CONST", "")),
        "play", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), *[("LOAD_FAST", name) for name in ("self", "roleID", "dressID", "readyCallback")],
        ("PRECALL", 4), ("CALL", 4), ("RETURN_VALUE", 0))
    return replace(table, "MovieComponent", "MovieComponent", "PlayMVPMontagePersonal", film, package="Component.PlayerAvatarComponent",
                   more=(None,))


def osiris_films(table):
    """In the films of missions and strikes the player's character has the body of the menus, as in that of the most valuable player.

    MovieComponent._OnEnterMovie and _OnLeaveMovie, for every film:
        def movie(self, movie, old):
            if "tan2" not in movie and not movie.startswith("ui_"):  # her own missions, and what the menus play
                file = open(MARKER, "a+")
                file.seek(0)
                if file.read() == WAS:  # not while the character screen is there
                    mark(NOW)
            old(self, movie)"""
    def movie(name, was, now):
        code = function(
            table, "movie", ("self", "movie", "old"), ("RESUME", 0),
            ("LOAD_CONST", "tan2"), ("LOAD_FAST", "movie"), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_TRUE", "end"),
            ("LOAD_FAST", "movie"), *call("startswith", ("LOAD_CONST", "ui_")), ("POP_JUMP_FORWARD_IF_TRUE", "end"),
            *osiris_mark_after(was, now),
            ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "movie"), ("PRECALL", 2), ("CALL", 2),
            ("RETURN_VALUE", 0), values=("file",))
        return replace(table, "MovieComponent", "MovieComponent", name, code, package="Component.PlayerAvatarComponent")
    return [movie("_OnEnterMovie", "", "film"), movie("_OnLeaveMovie", "film", "")]


def fireteam_page(table):
    """The page of the fireteam has the body of the menus as well, so the loader has to know when it is there.

    TeamViceWorld, its scene:
        def create(self, widget, finished, ready, old):
            mark("film")
            old(self, widget, finished, ready)
        def visible(self, on, old):
            if on:
                mark("film")
            elif file.read() == "film":  # not what the screen after it has written
                mark("")
            old(self, on)
        def destroy(self, old):
            the same as for visible(False)"""
    def wrapped(name, arguments, *before, more=()):
        code = function(
            table, "team", ("self", *arguments, "old"), ("RESUME", 0), *before,
            ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), *[("LOAD_FAST", argument) for argument in arguments],
            ("PRECALL", len(arguments) + 1), ("CALL", len(arguments) + 1), ("RETURN_VALUE", 0), values=("file",))
        return replace(table, "TeamViceWorld", "TeamViceWorld", name, code, package="NewGUI.GUIView.TeamUI", more=more)
    here, gone = osiris_mark(("LOAD_CONST", "film")), osiris_mark_after("film", "")
    return [wrapped("CreateTeamViceWorld", ("widget", "finished", "ready"), *here, more=(None, None)),
            wrapped("SetVisible", ("on",), ("LOAD_FAST", "on"), ("POP_JUMP_FORWARD_IF_FALSE", "off"), *here, ("JUMP_FORWARD", "end"), "off", *gone),
            wrapped("Destroy", (), *gone)]


GHOST_ASIDE = (.2, .25, 0.)  # metres, from where she flies beside the others


def osiris_ghost(table):
    """On the character screen Sagira flies the way of the Ghost of Tan-2, which comes down where he has his hand and the crystal of his idle.
    So she flies it higher and further out.

    RoleActor._OnAllActorReadyToAppear and NeedAttachGhost, which bind a Ghost to the root of the character:
        def aside(self, argument, old):
            old(self, argument)
            ghost = self.actors.get("ghost")
            if self.roleID == ROLE and ghost and ghost.instance and ghost.instance.Tach:
                place = ghost.instance.Tach.Transform
                place.translation = MType.Vector3(*GHOST_ASIDE)
                ghost.instance.Tach.Transform = place"""
    def aside(name, argument, more=()):
        tach = [("LOAD_FAST", "ghost"), ("LOAD_ATTR", "instance"), ("LOAD_ATTR", "Tach")]
        code = function(
            table, "aside", ("self", argument, "old"), ("RESUME", 0),
            ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", argument), ("PRECALL", 2), ("CALL", 2), ("POP_TOP", 0),
            ("LOAD_FAST", "self"), ("LOAD_ATTR", "roleID"), ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
            ("LOAD_FAST", "self"), ("LOAD_ATTR", "actors"), *call("get", ("LOAD_CONST", "ghost")), ("STORE_FAST", "ghost"),
            ("LOAD_FAST", "ghost"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
            ("LOAD_FAST", "ghost"), ("LOAD_ATTR", "instance"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
            *tach, ("POP_JUMP_FORWARD_IF_FALSE", "end"),
            *tach, ("LOAD_ATTR", "Transform"), ("STORE_FAST", "place"),
            ("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "MType"), *call("Vector3", *[("LOAD_CONST", v) for v in GHOST_ASIDE]),
            ("LOAD_FAST", "place"), ("STORE_ATTR", "translation"), ("LOAD_FAST", "place"), *tach, ("STORE_ATTR", "Transform"),
            "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0), values=("ghost", "place"))
        return replace(table, "ViceWorldRole", "RoleActor", name, code, package="NewGUI.GUICommon", more=more)
    return [aside("_OnAllActorReadyToAppear", "needFireEvent", (True,)), aside("NeedAttachGhost", "needAttach")]


HOVERS = 100  # the form of his Super (SkillLiteTransformData)
NO_GRAVITY = -0.01  # what the client makes of no gravity at all, so that it still finds out about the ground
HOVER = {"hover": True}  # what the server says for osiris_float: the client only takes a dict there


def osiris_hover(table):
    """He does not sink in his Super.

    The Super takes his gravity away, but GravityKeyMotion.SetGravity makes -0.01 of 0, and the speed of the fall adds up in every
    frame: three metres in 25 seconds, and he stood on the ground for the rest of it. The game does so for everybody, but it only shows
    in something this long. GravityKeyMotion.FrameTickUpdate:
        def hover(self, dt, old):
            if self.gravity == NO_GRAVITY and self.realVelocity.y < 0 and self.realVelocity.y > -1:  # a dive is faster
                entity = self.GetEntity()
                if entity.isPlayerAvatar and entity.SuperAbility.transformID == HOVERS:
                    self.realVelocity = self.realVelocity * 0.0
            old(self, dt)"""
    speed = ("LOAD_FAST", "self"), ("LOAD_ATTR", "realVelocity")
    hover = function(
        table, "hover", ("self", "dt", "old"), ("RESUME", 0),
        ("LOAD_FAST", "self"), ("LOAD_ATTR", "gravity"), ("LOAD_CONST", NO_GRAVITY), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        *speed, ("LOAD_ATTR", "y"), ("LOAD_CONST", 0.0), ("COMPARE_OP", "<"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        *speed, ("LOAD_ATTR", "y"), ("LOAD_CONST", -1.0), ("COMPARE_OP", ">"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("LOAD_FAST", "self"), *call("GetEntity"), ("STORE_FAST", "entity"),
        ("LOAD_FAST", "entity"), ("LOAD_ATTR", "isPlayerAvatar"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("LOAD_FAST", "entity"), ("LOAD_ATTR", "SuperAbility"), ("LOAD_ATTR", "transformID"), ("LOAD_CONST", HOVERS), ("COMPARE_OP", "=="),
        ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        *speed, ("LOAD_CONST", 0.0), ("BINARY_OP", 5), ("LOAD_FAST", "self"), ("STORE_ATTR", "realVelocity"),
        "end", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "dt"), ("PRECALL", 2), ("CALL", 2),
        ("RETURN_VALUE", 0), values=("entity",))
    return replace(table, "GravityKeyMotion", "GravityKeyMotion", "FrameTickUpdate", hover, package="Component.EntityComponent.Motion")


def osiris_float(table):
    """He hovers with his gun (osiris_fight.rise_with_gun). The client goes into the form with the sword by itself, and leaving that ends his
    hovering. Nothing that the server can say begins it again, so SuperAbility.ExitTransform hears one more word:
        def leave(self, transformID, args, old):
            if args == HOVER:
                EnterSkillFloatState(None, self.entity, -1.0, 0.0, False)  # as SkillEvent5184: without end and without gravity
            elif args is None: old(self, transformID)
            else: old(self, transformID, args)"""
    start = "EnterSkillFloatState"
    leave = function(
        table, "leave", ("self", "transformID", "args", "old"), ("RESUME", 0),
        ("LOAD_FAST", "args"), ("LOAD_CONST", HOVER), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "other"),
        ("LOAD_CONST", 0), ("LOAD_CONST", (start,)), ("IMPORT_NAME", "Scene.Entities.Skill.SkillLite.LogicEffect.LogicEffectState"),
        ("IMPORT_FROM", start), ("STORE_FAST", "start"), ("POP_TOP", 0),
        ("PUSH_NULL", 0), ("LOAD_FAST", "start"), ("LOAD_CONST", None), ("LOAD_FAST", "self"), ("LOAD_ATTR", "entity"), ("LOAD_CONST", -1.0),
        ("LOAD_CONST", 0.0), ("LOAD_CONST", False), ("PRECALL", 5), ("CALL", 5), ("RETURN_VALUE", 0),
        "other", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "transformID"),
        ("LOAD_FAST", "args"), ("POP_JUMP_FORWARD_IF_NONE", "short"),
        ("LOAD_FAST", "args"), ("PRECALL", 3), ("CALL", 3), ("RETURN_VALUE", 0),
        "short", ("PRECALL", 2), ("CALL", 2), ("RETURN_VALUE", 0), values=("start",))
    return replace(table, "SuperAbility", "SuperAbilityComponent", "ExitTransform", leave, package="Component.AvatarComponent", more=(None,))


def blow_rings(table, skills):
    """The button of the blow shows how far these are recharged, as it does for some of the game's own (SkillCloseFireUIActor.CheckStrengthen):
        SkillUIConst.SPECIAL_CLOSE_FIRE_SKILL.extend(SKILLS)"""
    return function(
        table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("SkillUIConst",)), ("IMPORT_NAME", "NewGUI.GUIView.MainUI.SkillUI"),
        ("IMPORT_FROM", "SkillUIConst"), ("LOAD_ATTR", "SPECIAL_CLOSE_FIRE_SKILL"), *call("extend", ("LOAD_CONST", tuple(skills))), ("POP_TOP", 0),
        ("LOAD_CONST", None), ("RETURN_VALUE", 0))


# How the button of a blank ability works, in the client's own words: a press (gesture 1) begins it at once (phase 2), on the ground and in the air.
# What an ability of the game has besides is left out: it would take his weapon, the camera, the jump or his direction
BLANK = {"Type": "SkillBase", "skillClsName": "SkillBase", "initComponentByTrack": None,
         "SkillGestureAbilityComponent": {"Type": "SkillGestureAbilityComponent", "gestureToPhaseMaps": [{"gesture": 1, "phase": 2}], "HoldTimeThreshold": 0.0,
                                          "needCacheSameSkill": False, "IsIconChangeCorlor": False, "CrosshairID": ""},
         "SkillCanUseAbilityComponent": {"Type": "SkillCanUseAbilityComponent", "skillFilterCommon": "SkillCommon", "skillFilterType": 1, "useEditorFilter": False,
                                         "USE_ON_LAND": True, "USE_IN_AIR": True},
         "SkillBreakAbilityComponent": {"Type": "SkillBreakAbilityComponent", "skillBreakInExitTransform": False,
                                        "nextFireInvalidWithoutEnergy": True},
         "SkillUIAbilityComponent": {"Type": "SkillUIAbilityComponent", "resetRunLock": False},
         "SkillMoveAbilityComponent": {"Type": "SkillMoveAbilityComponent"}}  # moves nobody by itself: the frames FALLS and GLIDES below ask it to
# One that goes on as long as the button is held: to let go (gesture 2) is its end (phase 5), which the client then tells the server. So is the end of his form
HELD = {**BLANK, "SkillGestureAbilityComponent": {**BLANK["SkillGestureAbilityComponent"], "gestureToPhaseMaps": [{"gesture": 1, "phase": 2}, {"gesture": 2, "phase": 5}]},
        "SkillBreakAbilityComponent": {**BLANK["SkillBreakAbilityComponent"], "skillBreakInExitTransform": True}}
# The step: what lets a frame stop his walking (STANDS) belongs to the part for the body. All else of that part is off, or it would take his weapon and his pose
STEPPED = {**BLANK, "SkillActionAbilityComponent": {
    "Type": "SkillActionAbilityComponent", "MAX_SPEED_LEVEL": -1, "MOVE_SPEED_CHANGE_SMOOTH": 0.02, "ACTION_MOTION_SCALE": [1, 1, 1], "GRAPH_ACTION_INDEX": 0, "TEMPLATE": 0,
    "buildActionTemplate": None, "enterBlendTime": 0.1, "exitBlendTime": 0.1, "RECOVER_IK_BLEND_TIME": 0.1, "HIDE_CARRY_WEAPON_TIME": 0.0, "customShowWeaponTime": 0.0,
    **dict.fromkeys(("ACTION_TPS", "CAN_WITH_DJUMP_RIGHT_SHOOT", "DISABLE_DOUBLE_JUMP", "DISABLE_FOOT_FIT", "DISABLE_IK", "DISABLE_JUMP", "ENABLE_DEMO_ACTION",
                     "FULL_MODE_FILTER_MOTION", "FULL_MODE_WEAPON", "HIDE_CARRY_WEAPON", "HIDE_WEAPON", "IS_MELEE_SHARE", "PREPARE_CANCEL_BY_DOUBLE_JUMP",
                     "SET_FULL_MODE_IN_AIR", "SET_FULL_MODE_WHEN_IDLE", "STOP_SLIP_FIRE", "STOP_SLIP_PREPARE", "skillEndDelayShowWeapon"), False)}}


def same_timeline(like, number):
    """See moved_skill: the two modules of a skill are there for another number too."""
    skills = "Data.SunshineData.RoleSkillData"
    same = [("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "sys"), ("STORE_NAME", "sys")]
    for package, name in ((skills, "%s"), (f"{skills}.GenerateTimelineData", "timeline_%s_data")):
        same += [("LOAD_CONST", 0), ("LOAD_CONST", ("Data",)), ("IMPORT_NAME", f"{package}.{name % like}"), ("STORE_NAME", "module"),
                 ("LOAD_NAME", "module"), ("LOAD_NAME", "sys"), ("LOAD_ATTR", "modules"), ("LOAD_CONST", f"{package}.{name % number}"), ("STORE_SUBSCR", 0),
                 ("LOAD_NAME", "module"), ("LOAD_CONST", 0), ("LOAD_CONST", ("Data",)), ("IMPORT_NAME", package), ("STORE_ATTR", name % number)]
    return same


def moved_skill(table, like, number, fire):
    """An ability of the game on another button (roster.moved). The client finds the code of a skill, its timeline and what it needs of the player by the
    number, so ours stands for the same ones:

        old = SkillMeta.GetSkill(like)
        SkillMeta.SkillID2Class[number] = old.__class__("Skill<number>", (old,), {**old.__dict__, "SkillID": number, "FireType": fire})
        for package, name in ...:  # RoleSkillData.<number> and GenerateTimelineData.timeline_<number>_data
            sys.modules[f"{package}.{name % number}"] = module = import_module(f"{package}.{name % like}")
            setattr(import_module(package), name % number, module)

    The class has all that the old one does in its own __dict__, because LogicFlowContextNewClient.TriggerLogicFlow looks only there."""
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("SkillMeta",)), ("IMPORT_NAME", "Universal.CommonMods.LogicFlow"),
                    ("IMPORT_FROM", "SkillMeta"), ("STORE_NAME", "meta"), ("POP_TOP", 0),
                    ("LOAD_NAME", "meta"), *call("GetSkill", ("LOAD_CONST", like)), ("STORE_NAME", "old"),
                    ("PUSH_NULL", 0), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__class__"), ("LOAD_CONST", f"Skill{number}"), ("LOAD_NAME", "old"), ("BUILD_TUPLE", 1),
                    ("BUILD_MAP", 0), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__dict__"), ("DICT_UPDATE", 1),
                    ("LOAD_CONST", {"SkillID": number, "FireType": fire}), ("DICT_UPDATE", 1), ("PRECALL", 3), ("CALL", 3),
                    ("LOAD_NAME", "meta"), ("LOAD_ATTR", "SkillID2Class"), ("LOAD_CONST", number), ("STORE_SUBSCR", 0), *same_timeline(like, number),
                    ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def osiris_mark_place(table):
    """His weak point, and the mark that shows it, in the middle of the enemy instead of somewhere on it. Buff2711 (AddWeak) draws two numbers with
    random.uniform: how far to the side, from -1 to 1, and how high. Nothing else in its module uses random, and Umeko's has its own, so there:
        def middle(low, high): return (low + high) / 2
        Buff113.random = middle; middle.uniform = middle"""
    middle = function(table, "middle", ("low", "high"), ("RESUME", 0), ("LOAD_FAST", "low"), ("LOAD_FAST", "high"), ("BINARY_OP", 0),
                      ("LOAD_CONST", 2), ("BINARY_OP", 11), ("RETURN_VALUE", 0))
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("Buff113",)), ("IMPORT_NAME", "Data.SkillLite.BuffCls"),
                    ("IMPORT_FROM", "Buff113"), ("STORE_NAME", "buffs"), ("POP_TOP", 0),
                    ("LOAD_CONST", middle), ("MAKE_FUNCTION", 0), ("STORE_NAME", "middle"),
                    ("LOAD_NAME", "middle"), ("LOAD_NAME", "middle"), ("STORE_ATTR", "uniform"),
                    ("LOAD_NAME", "middle"), ("LOAD_NAME", "buffs"), ("STORE_ATTR", "random"), ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def texts(said):
    """Texts of our own in the languages of the game: {number of the language: {what stands in the table: how it is there}}. The client has a way to
    correct its texts (LocalizeManager.SetHotFixData), which also holds when the player changes the language. It looks for a text by what stands in
    the table: for ours that is the English one, so that is its name here."""
    table = opnames()
    if not table or preparing():
        return []
    return [function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("LocalizeManager",)), ("IMPORT_NAME", "Public.Localize"),
                     ("IMPORT_FROM", "LocalizeManager"), ("STORE_NAME", "manager"), ("POP_TOP", 0),
                     ("LOAD_NAME", "manager"), *call("Instance"), *call("SetHotFixData", ("LOAD_CONST", {language: known})), ("POP_TOP", 0),
                     ("LOAD_CONST", None), ("RETURN_VALUE", 0)) for language, known in said.items()]


def osiris_small_picture(table):
    """The smallest size of his own portrait, which has a name of its own.

    CharacterUtil.GetNewRoleTextureXS, the name of the picture of a character and "_xs":
        def small(role, old):
            name = old(role)
            return SMALL if name == HIS + "_xs" else name"""
    small = function(
        table, "small", ("role", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "role"), ("PRECALL", 1), ("CALL", 1),
        ("STORE_FAST", "name"), ("LOAD_FAST", "name"), ("LOAD_CONST", osiris.PICTURES["newRoleIcon"] + "_xs"), ("COMPARE_OP", "=="),
        ("POP_JUMP_FORWARD_IF_FALSE", "end"), ("LOAD_CONST", osiris.SMALL), ("RETURN_VALUE", 0),
        "end", ("LOAD_FAST", "name"), ("RETURN_VALUE", 0), values=("name",))
    return replace(table, "CharacterUtil", None, "GetNewRoleTextureXS", small, package="NewGUI.GUIView.CharacterUI")


NOBODY = "role_head_yx_h000"  # the empty picture that the client puts under a moving one


def osiris_frames(parent, width):
    """His moving portrait on a widget, as the last lines of a function: leaves it in the local variable `sprite`. The client makes those of the
    others from sprite frames, which come from a file in its packages; it can neither make one from a picture (cc.SpriteFrame.create gives
    None) nor read such a file from elsewhere. So for him a sprite shows one part of a picture after the other:
        sprite = cc.Sprite.create()
        sprite.updateWithFile(MOVING + ".png", cc.Rect(*FRAMES[0]))
        parent.addChild(sprite)
        steps = []
        for frame in FRAMES:
            steps.append(cc.CallFunc.create(functools.partial(sprite.setTextureRect, cc.Rect(*frame))))
            steps.append(cc.DelayTime.create(1 / 15))
        sprite.runAction(cc.RepeatForever.create(cc.Sequence.create(steps)))
        sprite.setAnchorPoint(cc.Vec2(0, 0))
        sprite.setScale(width / SIDE)"""
    side = osiris.CELL - 2 * osiris.BORDER
    frames = tuple((n % osiris.IN_A_LINE * osiris.CELL + osiris.BORDER, n // osiris.IN_A_LINE * osiris.CELL + osiris.BORDER, side, side)
                   for n in range(osiris.FRAMES))
    cc, sprite = ("LOAD_FAST", "cc"), ("LOAD_FAST", "sprite")

    def new(kind, *arguments):
        return [cc, ("LOAD_ATTR", kind), *call("create", *arguments, count=int(bool(arguments)))]

    def made(kind, numbers):
        return [("PUSH_NULL", 0), cc, ("LOAD_ATTR", kind), numbers, ("CALL_FUNCTION_EX", 0)]

    def step(action):
        return [("LOAD_FAST", "steps"), *call("append", *action, count=1), ("POP_TOP", 0)]
    return [
        ("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "cc"), ("STORE_FAST", "cc"), *new("Sprite"), ("STORE_FAST", "sprite"),
        sprite, *call("updateWithFile", ("LOAD_CONST", osiris.MOVING + ".png"), *made("Rect", ("LOAD_CONST", frames[0])), count=2), ("POP_TOP", 0),
        *parent, *call("addChild", sprite), ("POP_TOP", 0),
        ("BUILD_LIST", 0), ("STORE_FAST", "steps"), ("LOAD_CONST", frames), ("GET_ITER", 0),
        "next", ("FOR_ITER", "end"), ("STORE_FAST", "frame"),
        *step(new("CallFunc", ("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "functools"),
                  *call("partial", sprite, ("LOAD_ATTR", "setTextureRect"), *made("Rect", ("LOAD_FAST", "frame")), count=2))),
        *step(new("DelayTime", ("LOAD_CONST", 1 / 15))), ("JUMP_BACKWARD", "next"),
        "end", sprite, *call("runAction", *new("RepeatForever", *new("Sequence", ("LOAD_FAST", "steps"))), count=1), ("POP_TOP", 0),
        sprite, *call("setAnchorPoint", *made("Vec2", ("LOAD_CONST", (0, 0))), count=1), ("POP_TOP", 0),
        sprite, *call("setScale", *width, ("LOAD_CONST", side), ("BINARY_OP", DIVIDED), count=1), ("POP_TOP", 0)]


def osiris_moving_picture(table):
    """His moving portrait, for his sixth talent.

    CommonRoleSlotBaseUI.SetDynamicAvatorSprite, what every place with a moving portrait calls (but one, see osiris_ring), for the character in data:
        def moving(image, data, premium=None, old=old):
            if data["roleID"] != ROLE:
                return old(image, data) if premium is None else old(image, data, premium)
            if not data.get("forceShowDynamic") and not (data.get("showDynamic") and CharacterUtil.GetShowDynamic(ROLE)):
                return None
            LOAD_UI_TEXTURE(image, NOBODY)
            sprite = ...    # osiris_frames, as wide as image.getLayoutSize()
            return sprite"""
    image = ("LOAD_FAST", "image")

    def other(*names):
        return [("PUSH_NULL", 0), ("LOAD_FAST", "old"), *[("LOAD_FAST", name) for name in names], ("PRECALL", len(names)), ("CALL", len(names)),
                ("RETURN_VALUE", 0)]

    def said(name):
        return [("LOAD_FAST", "data"), *call("get", ("LOAD_CONST", name))]
    moving = function(
        table, "moving", ("image", "data", "premium", "old"), ("RESUME", 0),
        ("LOAD_FAST", "data"), ("LOAD_CONST", "roleID"), ("BINARY_SUBSCR", 0), ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="),
        ("POP_JUMP_FORWARD_IF_TRUE", "his"), ("LOAD_FAST", "premium"), ("POP_JUMP_FORWARD_IF_NOT_NONE", "premium"), *other("image", "data"),
        "premium", *other("image", "data", "premium"),
        "his", *said("forceShowDynamic"), ("POP_JUMP_FORWARD_IF_TRUE", "show"), *said("showDynamic"), ("POP_JUMP_FORWARD_IF_FALSE", "still"),
        ("LOAD_CONST", 0), ("LOAD_CONST", ("CharacterUtil",)), ("IMPORT_NAME", "NewGUI.GUIView.CharacterUI"), ("IMPORT_FROM", "CharacterUtil"),
        ("STORE_FAST", "util"), ("POP_TOP", 0), ("LOAD_FAST", "util"), *call("GetShowDynamic", ("LOAD_CONST", osiris.ROLE)),
        ("POP_JUMP_FORWARD_IF_TRUE", "show"), "still", ("LOAD_CONST", None), ("RETURN_VALUE", 0),
        "show", ("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "builtins"),
        *call("LOAD_UI_TEXTURE", image, ("LOAD_CONST", NOBODY)), ("POP_TOP", 0),
        *osiris_frames([image], [image, *call("getLayoutSize"), ("LOAD_ATTR", "width")]),
        ("LOAD_FAST", "sprite"), ("RETURN_VALUE", 0), values=("util", "cc", "sprite", "steps", "frame"))
    return replace(table, "CommonItemUI", "CommonRoleSlotBaseUI", "SetDynamicAvatorSprite", moving, package="NewGUI.GUIView.CommonUI", more=(None,))


def osiris_ring(table):
    """The same portrait in the ring below the sixth talent, which has a way of its own to the sprite frames.

    CharacterTreeUI.ShowDynamicAvatar:
        def ring(self, roleID, itemID=None, old=old):
            if roleID != ROLE:
                return old(self, roleID, itemID)
            old(self, LIKE, None)    # shows the ring and clears what was in it
            if self.dynamicAvatarSprite:
                self.dynamicAvatarSprite.stopAllActions()
                self.dynamicAvatarSprite.removeFromParent()
            sprite = ...             # osiris_frames, in self.dynamicAvatarNode["PanelRole"]
            self.dynamicAvatarSprite = sprite"""
    this = ("LOAD_FAST", "self")
    panel = [this, ("LOAD_ATTR", "dynamicAvatarNode"), ("LOAD_CONST", "PanelRole"), ("BINARY_SUBSCR", 0)]
    was = [this, ("LOAD_ATTR", "dynamicAvatarSprite")]

    def old(*arguments):
        return [("PUSH_NULL", 0), ("LOAD_FAST", "old"), this, *arguments, ("PRECALL", 3), ("CALL", 3)]
    ring = function(
        table, "ring", ("self", "roleID", "itemID", "old"), ("RESUME", 0),
        ("LOAD_FAST", "roleID"), ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_TRUE", "his"),
        *old(("LOAD_FAST", "roleID"), ("LOAD_FAST", "itemID")), ("RETURN_VALUE", 0),
        "his", *old(("LOAD_CONST", osiris.LIKE), ("LOAD_CONST", None)), ("POP_TOP", 0), *was, ("POP_JUMP_FORWARD_IF_FALSE", "clear"),
        *was, *call("stopAllActions"), ("POP_TOP", 0), *was, *call("removeFromParent"), ("POP_TOP", 0),
        "clear", *osiris_frames(panel, [*panel, *call("getContentSize"), ("LOAD_ATTR", "width")]),
        ("LOAD_FAST", "sprite"), this, ("STORE_ATTR", "dynamicAvatarSprite"), ("LOAD_CONST", None), ("RETURN_VALUE", 0),
        values=("cc", "sprite", "steps", "frame"))
    return replace(table, "CharacterTreeUI", "CharacterTreeUI", "ShowDynamicAvatar", ring, package="NewGUI.GUIView.CharacterUI", more=(None,))


def signatures(table, own):
    """The signature on the page where one ascends. The client has the names in the table of the characters' stories. Osiris and the new characters
    are not in it and would get a white square: that place stays empty, but for the signature of Osiris.

    CharacterStoryTools.GetRoleSignImg:
        def signature(role, old):
            return PICTURES[role] if role in PICTURES else old(role)"""
    pictures = {role: osiris.SIGNATURE_PICTURE if role == osiris.ROLE and os.path.isfile(osiris.SIGNATURE) else NOBODY for role in own}
    signature = function(
        table, "signature", ("role", "old"), ("RESUME", 0), ("LOAD_FAST", "role"), ("LOAD_CONST", pictures), ("CONTAINS_OP", 0),
        ("POP_JUMP_FORWARD_IF_FALSE", "other"), ("LOAD_CONST", pictures), ("LOAD_FAST", "role"), ("BINARY_SUBSCR", 0),
        ("RETURN_VALUE", 0), "other", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "role"), ("PRECALL", 1), ("CALL", 1), ("RETURN_VALUE", 0))
    return replace(table, "CharacterStoryTools", None, "GetRoleSignImg", signature, package="NewGUI.GUIView.CharacterStoryUI")


def osiris_draw_pictures(table):
    """Who can be chosen for a draw: the client makes the names of the pictures from the character, and there are none for him.

    GachaUtil.GetOptionalRoleAvatar and GetOptionalRoleTabImg:
        def picture(role, old):
            return PICTURE if role == ROLE else old(role)   # without a picture of his own: old(LIKE)"""
    def picture(own):
        his = [("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_CONST", osiris.LIKE), ("PRECALL", 1), ("CALL", 1)]
        return function(
            table, "picture", ("role", "old"), ("RESUME", 0), ("LOAD_FAST", "role"), ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="),
            ("POP_JUMP_FORWARD_IF_FALSE", "other"), *([("LOAD_CONST", own)] if osiris.has_pictures() else his), ("RETURN_VALUE", 0),
            "other", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "role"), ("PRECALL", 1), ("CALL", 1), ("RETURN_VALUE", 0))
    return [replace(table, "GachaUtil", None, name, picture(own)) for name, own in osiris.DRAW_PICTURES.items()]


# Whose banner has a single picture of the character, that picture and the one behind it, which is purple; and one of the Sun for Osiris
BANNER, BANNER_PICTURE, BANNER_BACK, SUN = "h301", "shop_role01_yx_h301_a", "bg_gacha_qualify_301", "bg_gacha_qualify_303"
SLOT = "h210"  # whose place among what came out of a draw he shares


def osiris_draws(table, picture):
    """The banner and the card of a draw for him. picture: his gachaImage.

    The items that stand for a character are in a list that the client makes when it starts:
        CharacterUtil.CONSTELLATION_ITEM_ID_TO_ROLE_ID.update({SELF: ROLE, CRYSTAL: ROLE})

    Each character has a layout for his banner, and he has none. So he takes the one of BANNER, with his own picture. The client keeps the
    layout for the next time, so BANNER gets the old picture back.
    GachaOptionalBannerUI.GetBgFileSuffix, the end of the name of the layout:
        def suffix(self, old):
            return BANNER[1:] if self.selectedRoleID == ROLE else old(self)
    GachaOptionalBannerUI.OnBgNodeCreated, each time that it is shown:
        def shown(self, node, old):
            old(self, node)
            if self.selectedRoleID in PICTURES:
                LOAD_UI_TEXTURE(node["*ImgRole"], PICTURES[self.selectedRoleID])
                LOAD_UI_TEXTURE(node["*ImgBg"], BACKS[self.selectedRoleID])

    GachaRewardBaseUI._TryPlayMontage, how a character comes in before his card. There is nothing for him, and the client would wait 15 s:
        def montage(self, old):
            return self.StopRewardMontage() if self.rewardData.roleID == ROLE else old(self)

    A mythic character has a place of his own, with his picture, beside the other cards (_SetSSRInfo) and at the end (GachaSSRItemUI.SetData).
    Osiris takes that of SLOT. The place may be kept for the next draw, so SLOT gets its own picture back.
        def place(self, old):
            old(self)
            if self.rewardData.ssrData and self.rewardData.ssrData.roleID in PLACES:  # SetData: self.roleID
                self[CLIPPING].setVisible(True)
                # LOAD_UI_TEXTURE cannot do a Sprite. The pictures have this size; under his there is an empty strip
                self[CLIPPING + ".SpriteCharacter"].updateWithFile(PLACES[self.rewardData.ssrData.roleID], cc.Rect(0, 0, 2048, 1996))"""
    old = [("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("PRECALL", 1), ("CALL", 1), ("RETURN_VALUE", 0)]
    chosen = [("LOAD_FAST", "self"), ("LOAD_ATTR", "selectedRoleID")]
    known = function(
        table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("CharacterUtil",)), ("IMPORT_NAME", "NewGUI.GUIView.CharacterUI"),
        ("IMPORT_FROM", "CharacterUtil"), ("LOAD_ATTR", "CONSTELLATION_ITEM_ID_TO_ROLE_ID"),
        *call("update", ("LOAD_CONST", {osiris.SELF: osiris.ROLE, osiris.CRYSTAL: osiris.ROLE})), ("POP_TOP", 0), ("LOAD_CONST", None), ("RETURN_VALUE", 0))
    suffix = function(
        table, "suffix", ("self", "old"), ("RESUME", 0), *chosen, ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="),
        ("POP_JUMP_FORWARD_IF_FALSE", "other"), ("LOAD_CONST", BANNER[1:]), ("RETURN_VALUE", 0), "other", *old)
    pictures, backs = {osiris.ROLE: picture, BANNER: BANNER_PICTURE}, {osiris.ROLE: SUN, BANNER: BANNER_BACK}
    builtins = [("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "builtins")]

    def load(widget, path, names, role):
        return [*builtins, *call("LOAD_UI_TEXTURE", ("LOAD_FAST", widget), ("LOAD_CONST", path), ("BINARY_SUBSCR", 0),
                                 ("LOAD_CONST", names), *role, ("BINARY_SUBSCR", 0), count=2), ("POP_TOP", 0)]

    def place(arguments, path, role, *first):
        """first: what has to be true before one can ask for the character."""
        path, places = path + "NodeRole.PanelSsr.ClippingCharacter" + SLOT, {osiris.ROLE: picture + ".png", SLOT: f"gacha_yx_{SLOT}.png"}
        return function(
            table, "place", (*arguments, "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), *[("LOAD_FAST", name) for name in arguments],
            ("PRECALL", len(arguments)), ("CALL", len(arguments)), ("POP_TOP", 0), *first, *role, ("LOAD_CONST", tuple(places)), ("CONTAINS_OP", 0),
            ("POP_JUMP_FORWARD_IF_FALSE", "end"), ("LOAD_FAST", "self"), ("LOAD_CONST", path), ("BINARY_SUBSCR", 0),
            *call("setVisible", ("LOAD_CONST", True)), ("POP_TOP", 0),
            ("LOAD_FAST", "self"), ("LOAD_CONST", path + ".SpriteCharacter"), ("BINARY_SUBSCR", 0),
            *call("updateWithFile", ("LOAD_CONST", places), *role, ("BINARY_SUBSCR", 0), ("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "cc"),
                  *call("Rect", *[("LOAD_CONST", number) for number in (0, 0, 2048, 1996)]), count=2), ("POP_TOP", 0),
            "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0))
    mythic = [("LOAD_FAST", "self"), ("LOAD_ATTR", "rewardData"), ("LOAD_ATTR", "ssrData")]
    shown = function(
        table, "shown", ("self", "node", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "node"),
        ("PRECALL", 2), ("CALL", 2), ("POP_TOP", 0), *chosen, ("LOAD_CONST", tuple(pictures)), ("CONTAINS_OP", 0),
        ("POP_JUMP_FORWARD_IF_FALSE", "end"), *load("node", "*ImgRole", pictures, chosen), *load("node", "*ImgBg", backs, chosen),
        "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0))
    montage = function(
        table, "montage", ("self", "old"), ("RESUME", 0), ("LOAD_FAST", "self"), ("LOAD_ATTR", "rewardData"), ("LOAD_ATTR", "roleID"),
        ("LOAD_CONST", osiris.ROLE), ("COMPARE_OP", "=="), ("POP_JUMP_FORWARD_IF_FALSE", "other"),
        ("LOAD_FAST", "self"), *call("StopRewardMontage"), ("RETURN_VALUE", 0), "other", *old)
    return [known, replace(table, "GachaOptionalBannerUI", "GachaOptionalBannerUI", "GetBgFileSuffix", suffix),
            replace(table, "GachaOptionalBannerUI", "GachaOptionalBannerUI", "OnBgNodeCreated", shown),
            replace(table, "GachaPopMainUI", "GachaRewardBaseUI", "_TryPlayMontage", montage),
            replace(table, "GachaPopMainUI", "GachaRewardBaseUI", "_SetSSRInfo", place(
                ("self",), "NodeSsr.", [*mythic, ("LOAD_ATTR", "roleID")], *mythic, ("POP_JUMP_FORWARD_IF_FALSE", "end"))),
            replace(table, "GachaRewardUI", "GachaSSRItemUI", "SetData", place(("self", "data"), "", [("LOAD_FAST", "self"), ("LOAD_ATTR", "roleID")]))]


def small_pictures(table, names):
    """The small picture of a new character's head (roster.small_pictures) is the large one: no unused picture has a name that ends in "_xs".

    CharacterUtil.GetNewRoleTextureXS, the name of the picture of a character and "_xs":
        def small(role, old):
            name = old(role)
            return NAMES.get(name) or name"""
    small = function(
        table, "small", ("role", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "role"), ("PRECALL", 1), ("CALL", 1),
        ("STORE_FAST", "name"), ("LOAD_CONST", names), *call("get", ("LOAD_FAST", "name")), ("JUMP_IF_TRUE_OR_POP", "end"), ("LOAD_FAST", "name"),
        "end", ("RETURN_VALUE", 0), values=("name",))
    return replace(table, "CharacterUtil", None, "GetNewRoleTextureXS", small, package="NewGUI.GUIView.CharacterUI")


def item_pictures(table, icons):
    """The items of a new character with his own head (roster.item_pictures). Items ask for a picture with "_s", "_xs" or "_l" at the end, by size, and there
    is only the one without.

    ItemUtil.GetItemIconNoSuffix, GetItemIcon_S, GetItemIcon_XS, GetItemIcon_L, GetItemIcon_XL:
        def icon(item, old):
            return ICONS.get(item) or old(item)"""
    icon = function(table, "icon", ("item", "old"), ("RESUME", 0), ("LOAD_CONST", icons), *call("get", ("LOAD_FAST", "item")), ("JUMP_IF_TRUE_OR_POP", "end"),
                    ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "item"), ("PRECALL", 1), ("CALL", 1), "end", ("RETURN_VALUE", 0))
    return [replace(table, "ItemUtil", None, name, icon, package="Public.Utils")
            for name in ("GetItemIconNoSuffix", "GetItemIcon_S", "GetItemIcon_XS", "GetItemIcon_L", "GetItemIcon_XL")]


def relics_on_back(table, places):
    """The relics of new characters on the character screen: where roster.worn says, instead of in a hand that does not hold them.

    RoleActor._RefreshRelicsEffect, which comes after a relic is bound to the character. The same thing is used again for the next one on the screen,
    whose relic gets the points from the client, but not the rest:
        def wear(self, index, relic, talents, old):
            old(self, index, relic, talents)
            tach = relic.instance.Tach
            place = PLACES.get(self.roleID)
            if place:
                if not relic.__dict__.get("worn"):
                    relic.worn = (tach.ScaleMode,)
                tach.Hardpoint, tach.Basepoint, tach.ScaleMode = place[0], place[1], 1
            else:
                if not relic.__dict__.get("worn"):
                    return
                place = STANDARD
                tach.ScaleMode = relic.worn[0]
            at = tach.Transform
            at.translation = MType.Vector3(*place[2])
            at.roll, at.pitch, at.yaw = place[3]
            at.scale = MType.Vector3(place[4], place[4], place[4])
            tach.Transform = at
            relic.SetVisible("worn", place[5])

    On the page of the fireteam TeamViceWorld._AttachRelic, with the role of self.actors[owner]. Osiris has his on his body: nothing there."""
    standard = (None, None, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 1.0, True)
    before = [("LOAD_FAST", "relic"), ("LOAD_ATTR", "__dict__"), *call("get", ("LOAD_CONST", "worn"))]

    def part(*path):
        return [("LOAD_FAST", "place"), *[step for n in path for step in (("LOAD_CONST", n), ("BINARY_SUBSCR", 0))]]

    def put(value, thing, name):
        return [*value, ("LOAD_FAST", thing), ("STORE_ATTR", name)]

    def vector(*values):
        return [("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", "MType"), *call("Vector3", *[step for value in values for step in value], count=3)]

    def wear(places, arguments, *role):
        return function(
            table, "wear", ("self", *arguments, "old"), ("RESUME", 0),
            ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), *[("LOAD_FAST", argument) for argument in arguments],
            ("PRECALL", len(arguments) + 1), ("CALL", len(arguments) + 1), ("POP_TOP", 0),
            ("LOAD_FAST", "relic"), ("LOAD_ATTR", "instance"), ("LOAD_ATTR", "Tach"), ("STORE_FAST", "tach"),
            ("LOAD_CONST", places), *call("get", *role, ("LOAD_ATTR", "roleID"), count=1), ("STORE_FAST", "place"),
            ("LOAD_FAST", "place"), ("POP_JUMP_FORWARD_IF_FALSE", "others"),
            *before, ("POP_JUMP_FORWARD_IF_TRUE", "known"),
            *put([("LOAD_FAST", "tach"), ("LOAD_ATTR", "ScaleMode"), ("BUILD_TUPLE", 1)], "relic", "worn"),
            "known", *put(part(0), "tach", "Hardpoint"), *put(part(1), "tach", "Basepoint"), *put([("LOAD_CONST", 1)], "tach", "ScaleMode"),
            ("JUMP_FORWARD", "both"),
            "others", *before, ("POP_JUMP_FORWARD_IF_FALSE", "end"),
            ("LOAD_CONST", standard), ("STORE_FAST", "place"),
            *put([("LOAD_FAST", "relic"), ("LOAD_ATTR", "worn"), ("LOAD_CONST", 0), ("BINARY_SUBSCR", 0)], "tach", "ScaleMode"),
            "both", ("LOAD_FAST", "tach"), ("LOAD_ATTR", "Transform"), ("STORE_FAST", "at"),
            *put(vector(part(2, 0), part(2, 1), part(2, 2)), "at", "translation"),
            *put(part(3, 0), "at", "roll"), *put(part(3, 1), "at", "pitch"), *put(part(3, 2), "at", "yaw"),
            *put(vector(part(4), part(4), part(4)), "at", "scale"), *put([("LOAD_FAST", "at")], "tach", "Transform"),
            ("LOAD_FAST", "relic"), *call("SetVisible", ("LOAD_CONST", "worn"), *part(5), count=2), ("POP_TOP", 0),
            "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0), values=("tach", "place", "at"))
    page = wear(places, ("index", "relic", "talents"), ("LOAD_FAST", "self"))
    # A clip of his own is only for the character screen: here he moves like the game's body, and so does what he carries
    there = {role: (*place[:5], True) for role, place in places.items()}
    there[osiris.ROLE] = ("HP_weapon_back", "weapon_stow_anchor", *standard[2:5], False)
    team = wear(there, ("relic", "owner"), ("LOAD_FAST", "self"), ("LOAD_ATTR", "actors"), ("LOAD_FAST", "owner"), ("BINARY_SUBSCR", 0))
    return [*([replace(table, "ViceWorldRole", "RoleActor", "_RefreshRelicsEffect", page, package="NewGUI.GUICommon")] if places else []),
            replace(table, "TeamViceWorld", "TeamViceWorld", "_AttachRelic", team, package="NewGUI.GUIView.TeamUI")]


def no_sword_glow(table, own):
    """On the page of the fireteam the pose of Tan-2 has the glow of the sword in it, and those with a body of their own stand there with hers.

    TeamViceWorld._AttachRelic, which comes when somebody is ready to be seen there; the same actor can be somebody else later:
        def glow(self, relic, owner, old):
            old(self, relic, owner)
            actor = self.actors[owner]
            if actor.roleID in OWN:
                actor.SetEnableEffectPlay("own body", False)
            elif "own body" in actor.disableEffectPlayKeys:
                actor.SetEnableEffectPlay("own body", True)"""
    def plays(on):
        return [("LOAD_FAST", "actor"), *call("SetEnableEffectPlay", ("LOAD_CONST", "own body"), ("LOAD_CONST", on), count=2), ("POP_TOP", 0)]
    glow = function(
        table, "glow", ("self", "relic", "owner", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "self"), ("LOAD_FAST", "relic"),
        ("LOAD_FAST", "owner"), ("PRECALL", 3), ("CALL", 3), ("POP_TOP", 0),
        ("LOAD_FAST", "self"), ("LOAD_ATTR", "actors"), ("LOAD_FAST", "owner"), ("BINARY_SUBSCR", 0), ("STORE_FAST", "actor"),
        ("LOAD_FAST", "actor"), ("LOAD_ATTR", "roleID"), ("LOAD_CONST", tuple(own)), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "others"),
        *plays(False), ("JUMP_FORWARD", "end"),
        "others", ("LOAD_CONST", "own body"), ("LOAD_FAST", "actor"), ("LOAD_ATTR", "disableEffectPlayKeys"), ("CONTAINS_OP", 0),
        ("POP_JUMP_FORWARD_IF_FALSE", "end"), *plays(True),
        "end", ("LOAD_CONST", None), ("RETURN_VALUE", 0), values=("actor",))
    return replace(table, "TeamViceWorld", "TeamViceWorld", "_AttachRelic", glow, package="NewGUI.GUIView.TeamUI")


def own_words(table, words):
    """Names and texts of abilities that keep the game's number, on the pages of a new character (roster.words): the kit's own character has the same
    ones and keeps his. All pages ask CharacterUtil.GetSkillUIData for them, by the number alone, so whose page it is comes from who asks: the first
    one with a roleID. What has no text of its own is the game's, in the player's language, with this character's name instead of the kit's.

        def renamed(role, text):
            convert = cc.LangWidgetManager.getInstance().convertStringByKey
            text = convert(text)
            for kit in WORDS[role]["kits"]:
                text = re.sub("(?<![A-Za-z])" + re.escape(convert(RoleData.Data[kit]["name"])) + "(?![A-Za-z])", WORDS[role]["name"], text)
            return text
        CharacterUtil.renamed = renamed

        def owned(role, skill, found):
            found = dict(found)
            for key in ("tipDesc", "detailedDesc"):
                if key in found:
                    found[key] = CharacterUtil.renamed(role, found[key])
            found.update(WORDS[role]["skills"].get(int(skill), {}))
            return found
        CharacterUtil.owned = owned

        def said(skill, old):
            found, frame = old(skill), sys._getframe(1)
            while found and frame:
                role = frame.f_locals.get("roleID") or getattr(frame.f_locals.get("self"), "roleID", None)
                if role:
                    return CharacterUtil.owned(role, skill, found) if role in WORDS else found
                frame = frame.f_back
            return found

        def linked(role, link, level, pvp, others, old):  # GetSkillLinkText: what a marked word in such a text says
            found = old(role, link, level, pvp, others)
            return (CharacterUtil.renamed(role, found[0]), found[1]) if role in WORDS else found

        def lasts(role, skill, data, old):  # GetSkillCD: the seconds on the page
            return WORDS[role]["waits"].get(int(skill)) or old(role, skill, data) if role in WORDS else old(role, skill, data)"""
    package = "NewGUI.GUIView.CharacterUI"

    def module(name):
        return [("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", name)]

    def its(name):
        return [("LOAD_CONST", words), ("LOAD_FAST", "role"), ("BINARY_SUBSCR", 0), ("LOAD_CONST", name), ("BINARY_SUBSCR", 0)]

    def convert(*text):
        return [*module("cc"), ("LOAD_ATTR", "LangWidgetManager"), *call("getInstance"), *call("convertStringByKey", *text, count=1)]

    def ours():
        return [("LOAD_CONST", 0), ("LOAD_CONST", ("CharacterUtil",)), ("IMPORT_NAME", package), ("LOAD_ATTR", "CharacterUtil")]

    def again(*text):
        return [*ours(), *call("renamed", ("LOAD_FAST", "role"), *text, count=2)]

    def field(name):
        there = [("LOAD_FAST", "found"), ("LOAD_CONST", name), ("BINARY_SUBSCR", 0)]
        return [("LOAD_CONST", name), ("LOAD_FAST", "found"), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", f"no {name}"),
                *again(*there), ("LOAD_FAST", "found"), ("LOAD_CONST", name), ("STORE_SUBSCR", 0), f"no {name}"]
    theirs = convert(("LOAD_CONST", 0), ("LOAD_CONST", ("Data",)), ("IMPORT_NAME", "Data.RoleData"), ("LOAD_ATTR", "Data"),
                     ("LOAD_FAST", "kit"), ("BINARY_SUBSCR", 0), ("LOAD_CONST", "name"), ("BINARY_SUBSCR", 0))
    renamed = function(
        table, "renamed", ("role", "text"), ("RESUME", 0), *convert(("LOAD_FAST", "text")), ("STORE_FAST", "text"),
        *its("kits"), ("GET_ITER", 0), "next", ("FOR_ITER", "end"), ("STORE_FAST", "kit"),
        *module("re"), *call("sub", ("LOAD_CONST", "(?<![A-Za-z])"), *module("re"), *call("escape", *theirs, count=1), ("BINARY_OP", 0),
                             ("LOAD_CONST", "(?![A-Za-z])"), ("BINARY_OP", 0), *its("name"), ("LOAD_FAST", "text"), count=3),
        ("STORE_FAST", "text"), ("JUMP_BACKWARD", "next"), "end", ("LOAD_FAST", "text"), ("RETURN_VALUE", 0), values=("kit",))
    owned = function(
        table, "owned", ("role", "skill", "found"), ("RESUME", 0),
        ("BUILD_MAP", 0), ("LOAD_FAST", "found"), ("DICT_UPDATE", 1), ("STORE_FAST", "found"), *field("tipDesc"), *field("detailedDesc"),
        ("LOAD_FAST", "found"), *call("update", *its("skills"), *call("get", *module("builtins"), *call("int", ("LOAD_FAST", "skill")), ("BUILD_MAP", 0), count=2),
                                      count=1), ("POP_TOP", 0), ("LOAD_FAST", "found"), ("RETURN_VALUE", 0))
    said = function(
        table, "said", ("skill", "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "skill"), ("PRECALL", 1), ("CALL", 1),
        ("STORE_FAST", "found"), ("LOAD_FAST", "found"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        *module("sys"), *call("_getframe", ("LOAD_CONST", 1)), ("STORE_FAST", "frame"),
        "next", ("LOAD_FAST", "frame"), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        ("LOAD_FAST", "frame"), ("LOAD_ATTR", "f_locals"), *call("get", ("LOAD_CONST", "roleID")), ("STORE_FAST", "role"),
        ("LOAD_FAST", "role"), ("POP_JUMP_FORWARD_IF_TRUE", "found"),
        *module("builtins"), *call("getattr", ("LOAD_FAST", "frame"), ("LOAD_ATTR", "f_locals"), *call("get", ("LOAD_CONST", "self")),
                                   ("LOAD_CONST", "roleID"), ("LOAD_CONST", None), count=3), ("STORE_FAST", "role"),
        ("LOAD_FAST", "role"), ("POP_JUMP_FORWARD_IF_TRUE", "found"),
        ("LOAD_FAST", "frame"), ("LOAD_ATTR", "f_back"), ("STORE_FAST", "frame"), ("JUMP_BACKWARD", "next"),
        "found", ("LOAD_FAST", "role"), ("LOAD_CONST", words), ("CONTAINS_OP", 0), ("POP_JUMP_FORWARD_IF_FALSE", "end"),
        *ours(), *call("owned", ("LOAD_FAST", "role"), ("LOAD_FAST", "skill"), ("LOAD_FAST", "found")), ("RETURN_VALUE", 0),
        "end", ("LOAD_FAST", "found"), ("RETURN_VALUE", 0), values=("found", "frame", "role"))
    rest = ("role", "link", "level", "pvp", "others")
    linked = function(
        table, "linked", (*rest, "old"), ("RESUME", 0), ("PUSH_NULL", 0), ("LOAD_FAST", "old"), *[("LOAD_FAST", name) for name in rest],
        ("PRECALL", 5), ("CALL", 5), ("STORE_FAST", "found"), ("LOAD_FAST", "role"), ("LOAD_CONST", words), ("CONTAINS_OP", 0),
        ("POP_JUMP_FORWARD_IF_FALSE", "end"), *again(("LOAD_FAST", "found"), ("LOAD_CONST", 0), ("BINARY_SUBSCR", 0)),
        ("LOAD_FAST", "found"), ("LOAD_CONST", 1), ("BINARY_SUBSCR", 0), ("BUILD_TUPLE", 2), ("RETURN_VALUE", 0),
        "end", ("LOAD_FAST", "found"), ("RETURN_VALUE", 0), values=("found",))
    lasts = function(
        table, "lasts", ("role", "skill", "data", "old"), ("RESUME", 0), ("LOAD_FAST", "role"), ("LOAD_CONST", words), ("CONTAINS_OP", 0),
        ("POP_JUMP_FORWARD_IF_FALSE", "game"),
        *its("waits"), ("STORE_FAST", "found"), ("LOAD_FAST", "found"), *call("get", *module("builtins"), *call("int", ("LOAD_FAST", "skill")), count=1),
        ("STORE_FAST", "found"), ("LOAD_FAST", "found"), ("POP_JUMP_FORWARD_IF_FALSE", "game"), ("LOAD_FAST", "found"), ("RETURN_VALUE", 0),
        "game", ("PUSH_NULL", 0), ("LOAD_FAST", "old"), ("LOAD_FAST", "role"), ("LOAD_FAST", "skill"), ("LOAD_FAST", "data"), ("PRECALL", 3), ("CALL", 3),
        ("RETURN_VALUE", 0), values=("found",))
    makes = [function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", made), ("MAKE_FUNCTION", 0), *ours(), ("STORE_ATTR", name),
                      ("LOAD_CONST", None), ("RETURN_VALUE", 0)) for name, made in (("renamed", renamed), ("owned", owned))]
    return [*makes, replace(table, "CharacterUtil", None, "GetSkillUIData", said, package),
            replace(table, "CharacterUtil", None, "GetSkillLinkText", linked, package, more=(False, None)),
            replace(table, "CharacterUtil", None, "GetSkillCD", lasts, package, more=(None,))]


def role_items(table, items):
    """The items that stand for new characters (roster.items): the client makes its list of them when it starts, as for Osiris in osiris_draws:
        CharacterUtil.CONSTELLATION_ITEM_ID_TO_ROLE_ID.update(ITEMS)"""
    return function(
        table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("CharacterUtil",)), ("IMPORT_NAME", "NewGUI.GUIView.CharacterUI"),
        ("IMPORT_FROM", "CharacterUtil"), ("LOAD_ATTR", "CONSTELLATION_ITEM_ID_TO_ROLE_ID"), *call("update", ("LOAD_CONST", items)), ("POP_TOP", 0),
        ("LOAD_CONST", None), ("RETURN_VALUE", 0))


# Frames of the timelines of 501, 501, 1774, 2204 and 2204
FIRES, ENDS, FALLS = "C5R6sdih6jzybeoMZ2HVHK", "3qgkeW9emdhA2dtwfgGxre", "9KussDDhAJo6SexpKV2BtD"
GLIDES, STANDS = "M44aNby5muJJgrWCG2mQKF", "MwFuMHgyahJAfQb93knNNf"
FALL, REST = 0.07, 0.15  # seconds: from the top of a jump to the ground at 40 metres a second, and how long the ability goes on after that. Ours


def own_timeline(number, *frames):
    """The timeline of 501 with other frames, each (skill whose it is, its id, what is different). The frames themselves come out of the client's own modules:

        its = module(name); its.__dict__.update(old.__dict__)
        its.allFrame = {**old.allFrame, FALLS: {**kabr.allFrame[FALLS], "time": ...}, ENDS: {**old.allFrame[ENDS], "time": ...}}
        its.sortFrameList = its.PlayerSortFrameList = its.TRDSortFrameList = [FIRES, FALLS, ENDS]"""
    package, name = "Data.SunshineData.RoleSkillData.GenerateTimelineData", f"timeline_{number}_data"
    track = "xEYMHfEMQ7GokTqRmtUu2Q"  # the only one of 501
    code = []
    for skill in sorted({501, *(skill for skill, _, _ in frames)}):
        code += [("LOAD_CONST", 0), ("LOAD_CONST", ("allFrame",)), ("IMPORT_NAME", f"{package}.timeline_{skill}_data"), ("STORE_NAME", f"of{skill}")]
    code += [("PUSH_NULL", 0), ("LOAD_NAME", "sys"), ("LOAD_ATTR", "__class__"), ("LOAD_CONST", f"{package}.{name}"), ("PRECALL", 1), ("CALL", 1), ("STORE_NAME", "its"),
             ("LOAD_NAME", "its"), ("LOAD_ATTR", "__dict__"), *call("update", ("LOAD_NAME", "of501"), ("LOAD_ATTR", "__dict__"), count=1), ("POP_TOP", 0),
             ("BUILD_MAP", 0), ("LOAD_NAME", "of501"), ("LOAD_ATTR", "allFrame"), ("DICT_UPDATE", 1), ("STORE_NAME", "frames")]
    for skill, frame, its in frames:
        code += [("BUILD_MAP", 0), ("LOAD_NAME", f"of{skill}"), ("LOAD_ATTR", "allFrame"), ("LOAD_CONST", frame), ("BINARY_SUBSCR", 0), ("DICT_UPDATE", 1),
                 ("LOAD_CONST", {**its, "trackId": track, "timerKey": f"{number}_{frame}"}), ("DICT_UPDATE", 1),
                 ("LOAD_NAME", "frames"), ("LOAD_CONST", frame), ("STORE_SUBSCR", 0)]
    code += [("LOAD_NAME", "frames"), ("LOAD_NAME", "its"), ("STORE_ATTR", "allFrame")]
    for order in ("sortFrameList", "PlayerSortFrameList", "TRDSortFrameList"):
        code += [("LOAD_CONST", [frame for _, frame, _ in frames]), ("LOAD_NAME", "its"), ("STORE_ATTR", order)]
    return code + [("LOAD_NAME", "its"), ("LOAD_NAME", "sys"), ("LOAD_ATTR", "modules"), ("LOAD_CONST", f"{package}.{name}"), ("STORE_SUBSCR", 0),
                   ("LOAD_NAME", "its"), ("LOAD_CONST", 0), ("LOAD_CONST", (name,)), ("IMPORT_NAME", package), ("STORE_ATTR", name)]


def slam_timeline(number, impact):
    """For an ability that ends on the ground: the frame of Kabr's barricade that brings him straight down, if he is in the air. The game's jump alone takes
    1.1 seconds."""
    return own_timeline(number, (501, FIRES, {}), (1774, FALLS, {"time": round(impact - FALL, 3)}), (501, ENDS, {"time": round(impact + REST, 3)}))


def roam_timeline(number, roam):
    """For the two of a Super with "roam" (roaming.py). The blast: it is over when he lets go of the button (HELD), or after this time. The step: the frame that
    moves Osiris in his dash, with one speed from its beginning to its end and no fall meanwhile, the way that the stick is pushed (joystickInit), or ahead.
    His walking would come on top of that, so another frame of the dash stops it meanwhile (STEPPED): it is as long whether he stands or runs.
    The client moves him with it as with his own legs, so a wall stops him. Nothing else of the dash is there: no flames, no camera, no weapon."""
    if roster.games(number) == roster.BLANKS["blast"]:
        return own_timeline(number, (501, FIRES, {}), (501, ENDS, {"time": round(max(roam["charge"] + roam["waits"], roaming.GATHERS), 3)}))
    fast = round(roam["metres"] / roaming.GLIDE, 3)
    return own_timeline(number, (501, FIRES, {}), (2204, STANDS, {"time": 0.0, "FrameFilter": None}), (2204, GLIDES, {
        "time": 0.0, "duration": roaming.GLIDE, "endTimerKey": f"{number}_{GLIDES}_end", "FrameFilter": None, "joystickInit": 1, "defaultAngle": 0.0,
        "followActionYaw": False, "setHorizontalSpeed": True, "horizontalSpeed": fast, "maxHorizontalSpeed": fast, "horizontalAccSpeed": 0.0,
        "setVerticalSpeed": True, "verticalspeed": 0.0, "endMaxHorizontalSpeed": 0.0}), (501, ENDS, {"time": roaming.GLIDE + 0.05}))


def blank_skill(table, number, fire, button, impact=None, roam=None, element=None):
    """An ability that is all ours, on a button of the game (roster.BLANKS): the client has the button, the energy and the use, and nothing else happens
    in it. What it does is up to the server (roster_kit.Made.cast) and to the player's own clip.

        old = SkillMeta.GetSkill(1774)  # Kabr's barricade: an ordinary ability, and the only thing that its class does is OnStart, which puts it up
        its = {**old.__dict__, "SkillID": number, ...}
        its.pop("OnStart", None)
        SkillMeta.SkillID2Class[number] = old.__class__("Skill<number>", old.__bases__, its)

    Its timeline is that of 501, a skill of the game without any code: used at 0, over at 0.6 seconds, no movement, camera, effect or sound. 501 belongs to
    a drone and does not say how a button works, so RoleSkillData.<number> is a module of our own: {"skillData": BLANK, "trackList": that of 501}.
    element: his (skillTalentType), or the client gives the button, and the bar of a passive, the blue of Kabr's Arc.
    impact: when he is to be on the ground, for one that he jumps up with (slam_timeline). roam: for the two of such a Super (roam_timeline)."""
    package = "Data.SunshineData.RoleSkillData"
    works = {roster.BLANKS["blast"]: HELD, roster.BLANKS["step"]: STEPPED}.get(roster.games(number), BLANK)
    data = [("PUSH_NULL", 0), ("LOAD_NAME", "sys"), ("LOAD_ATTR", "__class__"), ("LOAD_CONST", f"{package}.{number}"), ("PRECALL", 1), ("CALL", 1), ("STORE_NAME", "its"),
            ("LOAD_CONST", {"skillData": works}), ("LOAD_NAME", "its"), ("STORE_ATTR", "Data"),
            ("LOAD_CONST", 0), ("LOAD_CONST", ("Data",)), ("IMPORT_NAME", f"{package}.501"), ("LOAD_ATTR", "Data"), ("LOAD_CONST", "trackList"), ("BINARY_SUBSCR", 0),
            ("LOAD_NAME", "its"), ("LOAD_ATTR", "Data"), ("LOAD_CONST", "trackList"), ("STORE_SUBSCR", 0),
            ("LOAD_NAME", "its"), ("LOAD_NAME", "sys"), ("LOAD_ATTR", "modules"), ("LOAD_CONST", f"{package}.{number}"), ("STORE_SUBSCR", 0),
            ("LOAD_NAME", "its"), ("LOAD_CONST", 0), ("LOAD_CONST", ("Data",)), ("IMPORT_NAME", package), ("STORE_ATTR", str(number))]
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("SkillMeta",)), ("IMPORT_NAME", "Universal.CommonMods.LogicFlow"),
                    ("IMPORT_FROM", "SkillMeta"), ("STORE_NAME", "meta"), ("POP_TOP", 0),
                    ("LOAD_NAME", "meta"), *call("GetSkill", ("LOAD_CONST", 1774)), ("STORE_NAME", "old"),
                    ("BUILD_MAP", 0), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__dict__"), ("DICT_UPDATE", 1),
                    ("LOAD_CONST", {"SkillID": number, "logicClassID": number, "FireType": fire, "buttonEnum": button, **({"skillTalentType": element} if element else {})}), ("DICT_UPDATE", 1), ("STORE_NAME", "its"),
                    ("LOAD_NAME", "its"), *call("pop", ("LOAD_CONST", "OnStart"), ("LOAD_CONST", None)), ("POP_TOP", 0),
                    ("PUSH_NULL", 0), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__class__"), ("LOAD_CONST", f"Skill{number}"), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__bases__"),
                    ("LOAD_NAME", "its"), ("PRECALL", 3), ("CALL", 3),
                    ("LOAD_NAME", "meta"), ("LOAD_ATTR", "SkillID2Class"), ("LOAD_CONST", number), ("STORE_SUBSCR", 0), *same_timeline(501, number), *data,
                    *(slam_timeline(number, impact) if impact else roam_timeline(number, roam) if roam else ()),
                    ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def fed_skill(table, number, shown):
    """The passive of one whose bar is ours (nourish.py): a class like that of Gwynn's, whose only work is to show the bar of his slot. The client has this one
    call for all its characters, and the looks of each bar in PassiveArgs:

        old = SkillMeta.GetSkill(221)
        its = {**old.__dict__, "SkillID": number, "logicClassID": number, "maxEnergy": ..., "OnStart": staticmethod(OnStart)}
        SkillMeta.SkillID2Class[number] = old.__class__("Skill<number>", old.__bases__, its)

        def OnStart(context):
            from Scene.Entities.Skill.SkillLite.LogicEffect.LogicEffectVisual import ShowPassiveSlotUINew
            ShowPassiveSlotUINew(context, context.GetLogicData().GetCaster(), shown, True)"""
    import nourish
    starts = function(table, "OnStart", ("context",), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("ShowPassiveSlotUINew",)),
                      ("IMPORT_NAME", "Scene.Entities.Skill.SkillLite.LogicEffect.LogicEffectVisual"), ("IMPORT_FROM", "ShowPassiveSlotUINew"), ("STORE_FAST", "show"), ("POP_TOP", 0),
                      ("PUSH_NULL", 0), ("LOAD_FAST", "show"), ("LOAD_FAST", "context"), ("LOAD_FAST", "context"), *call("GetLogicData"), *call("GetCaster"),
                      ("LOAD_CONST", shown), ("LOAD_CONST", True), ("PRECALL", 4), ("CALL", 4), ("POP_TOP", 0), ("LOAD_CONST", None), ("RETURN_VALUE", 0), values=("show",))
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("SkillMeta",)), ("IMPORT_NAME", "Universal.CommonMods.LogicFlow"),
                    ("IMPORT_FROM", "SkillMeta"), ("STORE_NAME", "meta"), ("POP_TOP", 0),
                    ("LOAD_NAME", "meta"), *call("GetSkill", ("LOAD_CONST", nourish.LIKE)), ("STORE_NAME", "old"),
                    ("BUILD_MAP", 0), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__dict__"), ("DICT_UPDATE", 1),
                    ("LOAD_CONST", {"SkillID": number, "logicClassID": number, "maxEnergy": roster.parts(f"h{number // roster.COPY}")["passive"]["bar"]["most"], "useEnergy": 0}),
                    ("DICT_UPDATE", 1), ("STORE_NAME", "its"),
                    ("PUSH_NULL", 0), ("LOAD_NAME", "staticmethod"), ("LOAD_CONST", starts), ("MAKE_FUNCTION", 0), ("PRECALL", 1), ("CALL", 1),
                    ("LOAD_NAME", "its"), ("LOAD_CONST", "OnStart"), ("STORE_SUBSCR", 0),
                    ("PUSH_NULL", 0), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__class__"), ("LOAD_CONST", f"Skill{number}"), ("LOAD_NAME", "old"), ("LOAD_ATTR", "__bases__"),
                    ("LOAD_NAME", "its"), ("PRECALL", 3), ("CALL", 3),
                    ("LOAD_NAME", "meta"), ("LOAD_ATTR", "SkillID2Class"), ("LOAD_CONST", number), ("STORE_SUBSCR", 0), ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def notice_picture(table, buff, icon):
    """Another picture for a notice. The client takes it from the class (BuffLiteUIInfo.LoadBuffClass), not from BuffInfo:
        SkillMeta.GetBuff(buff).BuffIcon = icon"""
    return function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("SkillMeta",)), ("IMPORT_NAME", "Universal.CommonMods.LogicFlow"),
                    ("IMPORT_FROM", "SkillMeta"), ("STORE_NAME", "meta"), ("POP_TOP", 0),
                    ("LOAD_CONST", icon), ("LOAD_NAME", "meta"), *call("GetBuff", ("LOAD_CONST", buff)), ("STORE_ATTR", "BuffIcon"), ("LOAD_CONST", None), ("RETURN_VALUE", 0))


def by_the_aim(what, action=None, **more):
    """One of the small displays beside the crosshair (CrossHairPrgType: 16 is IG_Aim_PrgSkill111, 17 IG_Aim_PrgSuper111, which the client has for Antonio and never
    shows). action: what it is to do, in its own words; None: it goes.
        proxy = Game.ProxyMgr.GetProxy(Game.ProxyMgr.ProxyEnum.CrossHairPrgUIProxy)
        proxy.ShowSkillPrg({"prgType": what, "action": action})  # or HideSkillPrg({"prgType": what})"""
    if not (table := opnames()):
        return []
    said = {"prgType": what, **({"action": action, **more} if action else {})}
    return [function(
        table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("Game",)), ("IMPORT_NAME", "Scene.Entities.Manager.EntityManager"),
        ("IMPORT_FROM", "Game"), ("STORE_NAME", "Game"), ("POP_TOP", 0),
        ("LOAD_NAME", "Game"), ("LOAD_ATTR", "ProxyMgr"),
        *call("GetProxy", ("LOAD_NAME", "Game"), ("LOAD_ATTR", "ProxyMgr"), ("LOAD_ATTR", "ProxyEnum"), ("LOAD_ATTR", "CrossHairPrgUIProxy"), count=1),
        *call("ShowSkillPrg" if action else "HideSkillPrg", ("LOAD_CONST", said)), ("POP_TOP", 0), ("LOAD_CONST", None), ("RETURN_VALUE", 0))]


def preparing():
    return os.environ.get("DRGATE_PREPARE") == "1"


def rows(new, worn=None, words=None):
    """More rows in the client's tables: {table: [(key of the row it is like, its own key, what is different)]}. worn, words: roster.worn, roster.words. The client's own way:

        CommonUtil.BeforeHotfixData()  # its tables cannot be changed otherwise
        table.Data[key] = {**table.Data[like], **row}
        table.roleToFragment[row["roleId"]] = key  # only RoleFragmentData, which has its rows a second time, by character
        CAReleaseUtils.AfterHotfix(table)  # forget which rows are published, as it was found out before
        CommonUtil.AfterHotfixData()

    Not while tools/prepare.py reads the tables (DRGATE_PREPARE=1): a changed row is not where the others are, and it would read nonsense."""
    table = opnames()
    if not table or preparing():
        return []

    def module(package, name):
        return [("LOAD_CONST", 0), ("LOAD_CONST", (name,)), ("IMPORT_NAME", package), ("IMPORT_FROM", name), ("STORE_NAME", name), ("POP_TOP", 0)]

    def data(name):
        return [("LOAD_NAME", name), ("LOAD_ATTR", "Data")]
    bodies = [function(
        table, "<module>", (), ("RESUME", 0), *module("Public.Utils", "CommonUtil"), *module("Universal.UPublic", "CAReleaseUtils"),
        *module(".".join(["Data", *folder]), name),
        ("LOAD_NAME", "CommonUtil"), *call("BeforeHotfixData"), ("POP_TOP", 0),
        ("BUILD_MAP", 0), *data(name), ("LOAD_CONST", like), ("BINARY_SUBSCR", 0), ("DICT_UPDATE", 1), ("LOAD_CONST", row), ("DICT_UPDATE", 1),
        *data(name), ("LOAD_CONST", key), ("STORE_SUBSCR", 0),
        *([("LOAD_CONST", key), ("LOAD_NAME", name), ("LOAD_ATTR", "roleToFragment"), ("LOAD_CONST", row["roleId"]), ("STORE_SUBSCR", 0)]
          if name == "RoleFragmentData" else []),
        ("LOAD_NAME", "CAReleaseUtils"), *call("AfterHotfix", ("LOAD_NAME", name)), ("POP_TOP", 0),
        ("LOAD_NAME", "CommonUtil"), *call("AfterHotfixData"), ("POP_TOP", 0), ("LOAD_CONST", None), ("RETURN_VALUE", 0))
        for path, more in new.items() for *folder, name in [path.split("/")] for like, key, row in more]
    bodies.extend(notice_picture(table, key, row["BuffIcon"]) for _, key, row in new.get("SkillLite/BuffInfo", ()) if "BuffIcon" in row)
    bodies.extend(fed_skill(table, key, key // roster.COPY) for _, key, row in new.get("SkillLite/SkillInfo", ()) if key != roster.games(key) == roster.BLANKS["bar"])
    bodies.extend(blank_skill(table, key, row["FireType"], row["buttonEnum"], roster.lands(key), roster.roaming_of(key), row.get("skillTalentType")) if roster.games(key) in roster.BLANKS.values() else
                  moved_skill(table, roster.games(key), key, row["FireType"]) for _, key, row in new.get("SkillLite/SkillInfo", ()) if roster.games(key) not in (key, roster.BLANKS["bar"]))
    if blows := [key for _, key, row in new.get("SkillLite/SkillInfo", ()) if roster.games(key) != key and row["FireType"] == 1]:
        bodies.append(blow_rings(table, blows))
    if guns := tuple(row["tmpUseWeapon"] for _, _, row in new.get(roster.FORM_TABLE, ()) if row.get("tmpUseWeapon")):
        bodies.append(one_shot_a_press(table, guns))
    own = tuple(key for like, key, _ in new.get("RoleData", ()) if key != like)  # not whom the game has and who only gets something else (archetypes.py)
    if throwers := tuple(key for key in own if roster.everybody().get(key, {}).get("parts", {}).get("first", {}).get("release") is not None):
        bodies.extend((no_fire_in_hand(table, throwers), unseen_shots(table, throwers)))
        if one := tuple(key for key in throwers if roster.everybody()[key]["parts"]["first"].get("singleKnife")):
            bodies.append(one_lock(table, one))
    if own:  # whoever has a body of his own: the loader has to know where he is to be seen
        bodies.extend((*osiris_preview_role(table, own), *osiris_result(table, own), osiris_film(table, own), *osiris_films(table),
                       *fireteam_page(table), *relics_on_back(table, worn or {}), no_sword_glow(table, own), signatures(table, own)))
    if words:
        bodies.extend(own_words(table, words))
    for language, known in roster.story_texts(new).items():
        for part in roster_story.pieces(known):
            bodies.extend(texts({language: part}))
    if others := {item: role for item, role in roster.items().items() if role in own}:
        bodies.append(role_items(table, others))
        if small := roster.small_pictures():
            bodies.append(small_pictures(table, small))
    if icons := {item: picture for item, picture in roster.item_pictures().items() if any(item == key for _, key, _ in new.get("ItemData", ()))}:
        bodies.extend(item_pictures(table, icons))
    if osiris.ROLE in own:
        bodies.extend((osiris_hover(table), osiris_float(table), osiris_mark_place(table),
                       *osiris_ghost(table), *texts(osiris.texts())))
    if any(key == osiris.ROLE and "newRoleIcon" in row for _, key, row in new.get("RoleData", ())):
        bodies.extend((osiris_small_picture(table), osiris_moving_picture(table), osiris_ring(table)))
    if new.get("GachaPoolData"):
        bodies.extend(osiris_draw_pictures(table))
        bodies.extend(osiris_draws(table, osiris.PICTURES["gachaImage"] if osiris.has_pictures() else "gacha_yx_" + osiris.LIKE))
    return bodies


def weapons_again():
    """The client finds the weapon of an item in a list that it has made at the start (ItemUtil.InitAllWeaponData): once more, after new weapons."""
    table = opnames()
    if not table or preparing():
        return []
    return [function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", ("ItemUtil",)), ("IMPORT_NAME", "Public.Utils"),
                     ("IMPORT_FROM", "ItemUtil"), *call("InitAllWeaponData"), ("POP_TOP", 0), ("POP_TOP", 0), ("LOAD_CONST", None),
                     ("RETURN_VALUE", 0))]


def load(module):
    """The client imports a module that it would only load later: a table, for tools/livetable.py."""
    table = opnames()
    return [function(table, "<module>", (), ("RESUME", 0), ("LOAD_CONST", 0), ("LOAD_CONST", None), ("IMPORT_NAME", module), ("POP_TOP", 0),
                     ("LOAD_CONST", None), ("RETURN_VALUE", 0))] if table else []


def send(session, bodies, eid=None):
    """eid: the account, for what the client has to know before there is a player."""
    if not bodies and not preparing():
        session.log("runtime/opmap.json is missing (tools/opmap.py makes it): the client keeps its own text")
    for body in bodies:  # one by one: one that fails does not stop the others
        session.entity_call("Hotfix", [[base64.b64encode(bytes(16) + body).decode()]], eid=eid or session.avatar_id)
