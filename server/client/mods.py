"""The half of the mod menu that runs inside the client. server/mods.py sends it (as mods.json, which tools/clientmods.py makes from this
file), and after that only short messages: LKM('{"fly": 1}'). It uses the client's own ways: its flight for the cameras of the developers
(PlayerBehavior.controlMode), its character controller, camera and clock. Nothing of the game is changed on the disk, and all of it is gone
when the game ends. Its Python knows no `~x`, no `+x` and no `a, *b = c` (clientcode.py)."""


def _install():
    import builtins
    import json
    import math
    import re
    import sys
    import time

    import Core.Timer.FrameTimerManager as FrameTimer
    import Game.Game as G
    import MEngine
    import MRender
    import MType

    old, before = builtins.__dict__.get("LKM_STATE"), {}
    if old:  # an older one of ours is still running: it stops, and this one goes on with what was switched on
        before = dict(old.get("want", {}))
        old["over"] = True
        try:
            old["stop"]()
        except BaseException:  # noqa: BLE001
            pass
    KEY, TOP = "lk_menu", 99
    want = {"fly": 0, "noclip": 0, "flyspeed": 18.0, "speed": 1.0, "fovon": 0, "fov": 95.0, "size": 1.0, "skate": 0, "skatespeed": 24.0,
            "noturn": 0, "whole": 0, "apart": [], "lift": 0, "fast": 0, "free": 0, "spare": 0, "least": 0}
    mem = {"player": None, "flying": False, "fov": False, "speed": False, "size": 1.0, "slow": 0.0, "errors": 0, "swing": 0.0, "glide": None,
           "ground": 0.0, "open": False, "over": False,
           "visit": None, "full": False, "held": {}, "leaving": {}, "left": {}, "spots": {}, "swap": 0.0, "tidied": 0.0, "skipped": set(), "world": 0.0, "checked": 0.0, "told": None, "frame": 0.0, "last": 0.0,
           "shop": None, "free": None, "swapped": []}
    want.update(before)
    V = MType.Vector3

    def note(what):
        """The first few errors go to a file that the server side reads."""
        mem["errors"] += 1
        if mem["errors"] <= 12:
            import traceback
            f = open("/sdcard/lightkeeper_mods.log", "a" if mem["errors"] > 1 else "w")
            f.write(what + "\n" + traceback.format_exc() + "\n")
            f.close()

    def camera():
        return MEngine.GetGameplay().Player.Camera

    def look():
        """Where the player looks."""
        return -camera().Transform.z_axis

    # ---- fly and noclip ----
    def nothing(dt=0.0):
        """Instead of the client's own step of a flight (PlayerBehavior._FlyTick), which knows no walls and one speed."""

    def ghost(c):
        """Whether he goes through walls. The client's flag is only there after its first use."""
        return bool(getattr(c, "isGhost", False))

    def take_off(p):
        mem["flying"] = True
        p.Behavior._FlyTick = nothing
        p.NewMotion.DisableMotion(KEY, True)

    def land(p):
        mem["flying"] = False
        b, c = p.Behavior, p.CharCtrl
        b._FlyStop()
        b.__dict__.pop("_FlyTick", None)
        b.controlMode = 0
        if ghost(c):
            c.SetGhost(False)
        c.SetLinearVel(V(0, 0, 0))
        c.SetEnableGravity(KEY, True)
        c.ApplyMotion(KEY, True)
        p.NewMotion.DisableMotion(KEY, False)

    def fly(p, dt):
        on = (want["fly"] or want["noclip"]) and G.PlayerVehicle is None
        if not on:
            if mem["flying"] or KEY in p.CharCtrl.disableGravityKeys:  # or an older one of ours has left him in the air
                land(p)
            return
        if G.Controller.IsTeleporting():
            return
        if not mem["flying"]:
            take_off(p)
        b, c, keys = p.Behavior, p.CharCtrl, p.PlayerInput
        if b.controlMode != 1:
            b.controlMode = 1  # Const.CONTROL_MODE_FLY: the keys then say where to, instead of jumping and running
        if KEY not in c.disableGravityKeys:
            c.SetEnableGravity(KEY, False)
        if KEY not in c.disableMotionKeys:
            c.ApplyMotion(KEY, False)
        if ghost(c) != bool(want["noclip"]):
            c.SetGhost(bool(want["noclip"]))
        way, to, where = b.flyDir, V(0, 0, 0), look()
        if way is not None:
            if way.z:
                to = to + where * way.z
            if way.x:
                to = to + V(way.x, 0, 0).rotate(V(0, -1, 0), where.yaw)
            to.y = to.y + way.y
        if keys.lCtrlBtnDown:
            to.y = to.y - 1.0
        to.y = to.y + want["lift"]  # a phone's buttons
        if to.length > 1.0:
            to.length = 1.0
        to = to * (want["flyspeed"] * (3.0 if keys.shiftBtnDown or want["fast"] else 1.0))
        if want["noclip"]:
            c.SetLinearVel(V(0, 0, 0))
            if to.length > 0.0:
                p.translation = p.instance.Translation + to * dt
        else:
            if to.length > 74.0:
                to.length = 74.0  # CharCtrl.MaxLinearVel
            c.SetLinearVel(to)

    # ---- the world and the view ----
    def clock():
        scene = MEngine.GetGameplay().Scenario
        if abs(want["speed"] - 1.0) > 0.001:
            if abs(scene.Speed - want["speed"]) > 0.001:
                scene.Speed = want["speed"]
            mem["speed"] = True
        elif mem["speed"]:
            scene.Speed = 1.0
            mem["speed"] = False

    def view(p):
        k = G.CamMachine
        if want["fovon"] and not (p.Weapon.IsAiming() or p.Weapon.IsAimed() or p.Weapon.IsOpenScope()):  # the sights keep their zoom
            k.SetForceFOV(G.UserSetting.TransToVFov(want["fov"]), TOP)
            mem["fov"] = True
        elif mem["fov"]:
            k.CancelForceFOV(TOP)
            mem["fov"] = False

    def grow(p):
        """The size is only what one sees: the body that bumps into walls stays as it is, or he would get stuck in doors."""
        size = want["size"]
        if size == 1.0 and mem["size"] == 1.0:
            return
        t = p.instance.Transform
        if abs(t.scale.x - size) > 0.005:
            t.scale = V(size, size, size)
            p.instance.Transform = t
        mode = G.CamMachine.camPlacerComponent.cameraMode
        placer, offset = getattr(mode, "placer", None), getattr(mode, "targetOffsetCfg", None)
        if placer is not None and offset is not None and hasattr(placer, "TargetOffsetCfg"):
            if abs(placer.TargetOffsetCfg.y - offset.y * size) > 0.005:
                placer.TargetOffsetCfg = offset * size
                if hasattr(placer, "DistanceCfg"):
                    placer.DistanceCfg = mode.distanceCfg * size
                placer.Apply()
        mem["size"] = size

    # ---- out of bounds ----
    def borders(p):
        """The areas that want him to turn back. The server gives him none any more (mods.areas); these are what is there already."""
        logic = p.ClientOfflineLogic
        if want["noturn"]:
            made = logic.createdlandmineByVolumeMap
            if made:
                entity = type(logic).RefreshOnceOfflineVolumeData.__globals__["EntityManager"].GetEntity
                for keys in list(made.values()):
                    for number in list(keys.values()):
                        area = entity(number)
                        if area:
                            area.Destroy()
                made.clear()
            mem["open"] = True
        elif mem["open"]:
            mem["open"] = False
            logic.RefreshOnceOfflineVolumeData()

    # ---- the whole map ----
    # The client only shows what can be seen from where the player may be: it leaves out what its tables call hidden (PVS), what something
    # else covers, and every part of the map (level) whose box he is not in. Out of bounds all three are wrong, and the ground is gone.
    SIGHT, OURS = ("EnablePVS", "UsePVSData", "EnableOcclus", "EnablePreCullOccluders"), 251
    # Parts that have a time of their own, or hold no scenery. They come and go as the game wants
    APART = re.compile(r"^(\$root|\d+(_|$)|quest|pvs_|extra_|PC$)|iec|cloud|before|after|(?<!in)(?<!out)door|event|boss|giant|cutscene|movie"
                       r"|perform|dream|test", re.I)
    ROOM, SMOOTH = 3 << 20, 0.03  # kB of memory that stay free; if a frame takes longer than this (seconds), it takes its time
    TRIES = 3  # how often it asks for a part

    def world(p):
        """The world he is in, or None while there is none or a film shows another."""
        w = MEngine.GetGameplay().Scenario.ActiveWorld
        mine = p.instance.World
        return w if w is not None and mine is not None and w.Title == mine.Title else None

    def apart():
        """The parts that the game itself shows and hides, by quests, events, weather and the steps of a mission."""
        space, weather = G.Space, G.Player.Weather
        names = set(want["apart"])
        for these in (space.dynamicLevels, space.lockLevels, space.eventLevels, weather.levelStateModify, weather.sceneLevelsStateModify,
                      weather.SceneLevelVisibleData):
            names.update(these.keys() if hasattr(these, "keys") else these or ())
        data = sys.modules.get("Data.SpaceData")
        if data is not None:
            data = getattr(getattr(data, "SpaceData", None), "Data", None) or data.Data
            for number in (space.spaceno, space.destID):
                row = data.get(number) if number else None
                if row:
                    names.update((row.get("conditionLoadLevels") or {}).keys())
                    names.update(row.get("eventLevels") or ())
        return names

    def room():
        """Memory that is still free, in kB."""
        f = open("/proc/meminfo")
        lines = f.read().split("\n")
        f.close()
        for line in lines:
            if line.startswith("MemAvailable"):
                return int(line.split()[1])
        return ROOM

    def report(have, wanted, full, free=None):
        """For the menu (server/mods.py)."""
        said = {"have": have, "all": wanted, "full": full}
        if free is not None:
            said["free"] = round(free / (1 << 20), 1)
        if said != mem["told"]:
            mem["told"] = said
            f = open("/sdcard/lightkeeper_world.json", "w")
            f.write(json.dumps(said))
            f.close()

    def scenery(p, now):
        if not want["whole"]:
            if mem["visit"] is not None:
                narrow(p)
            return
        if G.Controller.IsTeleporting() or G.Space is None or p.Movie.enterFullScreenMovie:  # a film needs its own parts of the map
            mem["world"] = now + 2.0
            return
        w = world(p)
        if w is None or now < mem["world"]:
            return
        if mem["visit"] != G.Space.spaceid:  # he has come to another place: nothing is held there yet
            mem.update(visit=G.Space.spaceid, held={}, leaving={}, left={}, spots={}, checked=0.0, told=None)
        if now > mem["checked"]:  # what is missing, every now and then: the game may have taken a part away or given it back to its box
            mem["checked"] = now + 2.0
            for name in SIGHT:
                if str(MRender.GetRenderOption(name)).lower() != "false":  # it answers in words
                    MRender.SetRenderOptionByTag(name, False, 100, OURS)
            mem["skipped"] = apart()
            mem["full"] = room() < ROOM
        out, held, full = mem["skipped"], mem["held"], mem["full"]
        for name in [name for name in held if name in out]:
            del held[name]  # the game has taken this one over
        wanted = [name for name in w.Levels.keys() if name not in out and not APART.search(name)]
        there, coming = set(w.GetLoadedLevelList()), set(w.GetLoadingLevelList())
        missing = [name for name in wanted if name not in there]
        if want["least"]:
            fit(p, now, w, wanted, there, coming, missing)
            return
        report(len(wanted) - len(missing), len(wanted), full)
        mem["world"] = now + (0.0 if missing and not full and mem["frame"] < SMOOTH else 1.0)
        if full:
            return
        for name in wanted:  # what is there stays
            if name in there and name not in held:
                w.EnableLevelVolume(name, False)
                held[name] = [0, now]
        if len(coming) > 3:
            return
        for name in missing:
            if name not in coming and due(name, now) and ask(w, name, now):
                return  # one at a time, ten a second

    def due(name, now):
        """Whether it is time to ask for a part (again)."""
        tries, asked = mem["held"].get(name, (0, 0.0))
        return now >= asked + 4.0 and tries <= TRIES

    def ask(w, name, now):
        """Asks for a part. Whether it did: after some times in vain the part goes back to its box."""
        tries = mem["held"].get(name, (0, 0.0))[0]
        mem["held"][name] = [tries + 1, now]
        w.EnableLevelVolume(name, tries == TRIES)
        if tries == TRIES:
            return False
        level = w.Levels[name]
        level.ForceVisible(True)
        level.EnterWorld()
        return True

    NEAR = 40.0  # metres. Closer parts always stay, and a part has to be so much closer than another to take its place

    def fit(p, now, w, wanted, there, coming, missing):
        """On a phone (want: spare, least): as much of the map as fits into its memory. If that is not all of it, the nearest parts."""
        free, at = room(), p.instance.Translation
        held, leaving, left, spots = mem["held"], mem["leaving"], mem["left"], mem["spots"]
        report(len(wanted) - len(missing), len(wanted), bool(missing) and free < want["spare"], free)
        mem["world"] = now + (0.0 if mem["frame"] < SMOOTH else 0.4)
        for name, since in list(leaving.items()):
            if name in mem["skipped"]:
                del leaving[name]
            elif name not in there or now > since + 5.0:  # it has gone, and belongs to its box again
                del leaving[name]
                left[name] = now
                w.EnableLevelVolume(name, True)
                w.Levels[name].ForceVisible(True)
        for name in wanted:  # what is there stays
            if name in there and name not in held and name not in leaving:
                w.EnableLevelVolume(name, False)
                held[name] = [0, now]
                if now < left.get(name, -60.0) + 10.0:  # he is in its box: the game had it back at once
                    spots[name] = None
        for name in [name for name in held if name in there and name not in spots][:4]:
            spots[name] = None
            spots[name] = extent(w.Levels[name])

        def far(name):
            box = spots.get(name)
            return math.hypot(max(box[0] - at.x, 0.0, at.x - box[1]), max(box[2] - at.z, 0.0, at.z - box[3])) if box else 0.0
        last = max((name for name in held if name in there), key=far, default=None)
        spare = last is not None and far(last) > NEAR
        if free < want["least"]:  # too little for the game itself
            hurry = free < want["least"] // 2
            mem["world"] = now + (0.3 if hurry else 1.5)
            if not hurry and now > mem["tidied"] + 60.0:  # as the client does when the system warns it (GameMain._SetMemoryWarnCallback)
                mem["tidied"] = now
                from Public.Utils import CommonUtil
                CommonUtil.TryGC(tryUnloadAnimations=True, clearLineCache=True)
            elif spare:
                let_go(w, last, now)
            return
        ready = [name for name in missing if name not in coming and name not in leaving and due(name, now)]
        if not ready or len(coming) > 2:
            mem["world"] = max(mem["world"], now + (0.0 if ready else 1.0))
            return
        name = min(ready, key=lambda name: far(name) if name in spots else -1.0)  # those that he has not seen yet first
        if free < want["spare"]:  # one for another
            if now < mem["swap"] or not spare or name in spots and far(name) + NEAR > far(last):
                mem["world"] = now + 1.0
                return
            mem["swap"] = now + 3.0
            let_go(w, last, now)
        ask(w, name, now)

    def extent(level):
        """Where a part of the map is: x from, x to, z from, z to; None if it holds nothing that tells."""
        xs, zs = [], []
        for number, thing in enumerate(level.RootArea.Entities):
            if number % 5 == 0:
                spot = thing.Translation
                xs.append(spot.x)
                zs.append(spot.z)
            if number > 400:
                break
        return (min(xs), max(xs), min(zs), max(zs)) if xs else None

    def let_go(w, name, now):
        """Takes a part away, as the client does (MHelper.LeaveWorld): in the next frame."""
        import Public.MHelper as MHelper
        del mem["held"][name]
        mem["leaving"][name] = now
        w.EnableLevelVolume(name, False)
        MHelper.LeaveWorld(w.Levels[name])

    def narrow(p):
        """As the game has it: every part belongs to its box again."""
        for name in SIGHT:
            MRender.ResetRenderOptionByTag(name, OURS)
        w = world(p)
        if w is not None and G.Space is not None and mem["visit"] == G.Space.spaceid:
            for name in list(mem["held"]) + list(mem["leaving"]):
                if name not in mem["skipped"]:
                    w.EnableLevelVolume(name, True)
        mem.update(visit=None, held={}, leaving={}, told=None)

    # ---- the sword ----
    LASTS = 2.4  # seconds until a push has faded away
    SWINGS, STROKES = (0, 5), ("LowerSkillCast", "Shoot")  # UConst.FireTypeEnum: the light and the heavy blow; and what he is doing then

    def glide(p, now):
        """Sword skating: a jump during or right after a swing carries him forward, and every further one makes him faster."""
        n, states = p.NewMotion, p.State
        if want["skate"] and p.Weapon.IsSword():
            if any(kind in p.SkillLite._isFireBtnDown for kind in SWINGS) or any(map(states.IsInState, STROKES)):
                mem["swing"] = now
            b = p.Behavior
            if "CmdJump" not in b.__dict__:
                jump = b.CmdJump

                def leap(*a, **k):
                    done = jump(*a, **k)
                    try:
                        push(G.Player, time.time())
                    except BaseException:  # noqa: BLE001
                        note("skate")
                    return done
                b.CmdJump = leap
        gone = mem["glide"]
        if gone:
            if p.Behavior.isLanded:
                if not mem["ground"]:
                    mem["ground"] = now
            else:
                mem["ground"] = 0.0
            if now > gone[1] or mem["ground"] and now > mem["ground"] + 0.25 or not want["skate"]:
                n.RemoveKeyMotion(gone[0])
                mem["glide"], mem["ground"] = None, 0.0

    def push(p, now):
        if not want["skate"] or not p.Weapon.IsSword() or now > mem["swing"] + 0.9:
            return
        speed, before = want["skatespeed"], mem["glide"]
        if before and now < before[1] - LASTS + 0.25:
            return  # letting go of the key is a CmdJump, too
        if before:
            p.NewMotion.RemoveKeyMotion(before[0])
            speed = min(speed * 1.6, speed + 0.5 * max(0.0, before[2] * (before[1] - now) / LASTS))
        to = look()
        to.y = 0.0
        to.length = 1.0
        _, key = p.NewMotion.NewAdditiveMotion(to, speed, -speed / LASTS, speed, 0.0, 0)
        mem["glide"], mem["ground"] = (key, now + LASTS, speed) if key else None, 0.0

    # ---- the store ----
    FREE = "TID_Shop_CSD_OG_Shop_BundleSlot_1972143983"  # the client's own word for it, in the player's language
    MANY = 99  # what one can take at a time of something without a price or a limit
    UNLOCKED = "JourneyGiftPackage", "NewbieGiftPackage", "LimitedTimeDiscount", "WeeklyMonthlySpecialOffer"  # pages whose goods wait for progress

    def table(name):
        import importlib
        m = importlib.import_module("Data." + name)
        return getattr(getattr(m, name, None), "Data", None) or m.Data

    def swap(owner, name, new):
        """Something of the client becomes ours, until put_back."""
        mem["swapped"].append((owner, name, owner.__dict__.get(name)))
        setattr(owner, name, new)

    def put_back():
        for owner, name, old in reversed(mem["swapped"]):
            try:
                if old is None:
                    delattr(owner, name)
                else:
                    setattr(owner, name, old)
            except BaseException:  # noqa: BLE001  it is gone with an older session
                pass
        mem["swapped"] = []

    def plain(row, *names):
        return {name: row[name] for name in names if row.get(name) is not None}

    def wares(goods):
        """All that the store has goes to a file that the server side reads (server/store.py): its own tables do not have it."""
        import Core.UI.UIRechargeUtils as Money
        import NewGUI.GUIView.ShopUI.ShopMonthCardUI as Card

        def presents(name):
            return {k: [row["itemID"], row["itemNum"]] for k, row in table(name).items()}

        def days(name):
            return [dict(row["items"].items()) for _, row in sorted(table(name).items())]
        fund, things, shelves = table("GrowthFundData"), table("BlackMarketerGoodsData"), table("BlackMarketerSlotData")
        found = {"goods": {k: {"page": row["pageID"], "items": row["items"], "limit": row.get("purchaseLimit"), "refresh": row.get("refreshType"),
                               "charge": row.get("rechargeID"), "prices": [row.get("price1"), row.get("price2")]} for k, row in goods.items()},
                 "silver": {row["id"]: [row["num"], row.get("extra", 0), row.get("specialNum", 0)] for row in Money.GetRechargeDataListOfNormal()},
                 "days": {7: days("NewbieBundleData"), 14: days("NewbieBundle2Data"), 15: days("NewbieBundle3Data")},
                 "daily": dict(Card.ConstData.BLESSING_CHECKIN_ITEMS.items()),
                 "extra": [{"weight": row["weight"], "extraItems": dict(row["extraItems"].items())} for _, row in table("BlessingExtraItemData").items()],
                 "fund": [row[name] for _, row in sorted(fund.items()) for name in ("reward", "advReward") if row.get(name)],
                 "hero": [plain(row, "FreeFragmentNum", "PaidFragmentNum", "PaidHeroBody") for _, row in sorted(table("HeroBlessingRewardData").items())],
                 "JourneyGiftPackage": presents("JourneyGiftRewardData"), "NewbieGiftPackage": presents("NewbieGiftRewardData"),
                 "market": [dict(plain(row, "goodsID", "itemID", "num", "equipLv", "price", "weight"), slots=list(row["slots"])) for _, row in things.items()],
                 "shelves": sorted(k for k, row in shelves.items() if row.get("isOpen")),
                 "marketPresents": {k: row["rewardID"] for k, row in table("BlackMarketerPurRewardData").items()}}
        f = open("/sdcard/lightkeeper_store.json", "w")
        f.write(json.dumps(found))
        f.close()

    def give_away(p, goods):
        """The goods of the store without prices. What was sold for money keeps its number for that: the client's pages need it."""
        for row in goods.values():
            if row.get("rechargeID") is None and row.get("price1"):
                row["price1"], row["discountPrice"] = {next(iter(row["price1"])): 0}, 1
                for name in ("price2", "showPrice1", "showPrice2", "jumpTo", "jumpTip"):  # the last two: only from the draws
                    row.pop(name, None)
            if row["pageID"] in UNLOCKED:
                row.pop("unlockCond", None)

    def no_payment(p):
        """Never a payment service: the word FREE instead of a price, and the server gives what it is."""
        import cc

        def prices(numbers, answer=None, *more, **others):
            if answer:
                text = cc.LangWidgetManager.getInstance().convertStringByKey(FREE)
                answer({number: {"channelSrcData": None, "channelPriceData": None, "caPriceData": {"priceStr": text}} for number in numbers})

        def pay(number, belongs=0):
            p.server.CallServer("Recharge.CheckRechargeValid", number, "lightkeeper", belongs or 0)
        swap(p.Recharge, "QuerySkuDetails", prices)
        swap(p.Recharge, "SendPaymentRequest", pay)

    def all_rounds(p):
        """The Bright Dust Store shows a third of its goods each week: now all of them."""
        import Data.ShopProductData as Products
        rounds = Products.dustShopProducts
        everything = sorted({number for goods in rounds.values() for number in goods})
        swap(Products, "dustShopProducts", {number: list(everything) for number in rounds})

    def few_dots(p, before):
        """Red dots only for what was free before."""
        import NewGUI.GUITools.ShopCenterRedDotTools as Dots
        old = Dots._CalculateFreeGoodRedDotValue
        swap(Dots, "_CalculateFreeGoodRedDotValue", lambda row: old(row) if row.get("id") in before else 0)

    def journey(p):
        """The client forgets the discount of a bundle that is free: it says 000."""
        import NewGUI.GUIView.ShopUI.ShopPackGrowUpUI as Page
        old = Page.ShopPackSlotUI._SetPrice

        def price(self, *a, **k):
            done = old(self, *a, **k)
            if self.isFree:
                self.tagOff.SetVisible(False)
            return done
        swap(Page.ShopPackSlotUI, "_SetPrice", price)

    def exchange(p):
        """The window of the Exchange divides what one has by the price."""
        import NewGUI.GUIView.ShopUI.ShopNpcPopUI as Window
        old = Window.ShopNpcPopUI.SumMaxLimitNum

        def most(self, prices):
            prices = [price for price in prices if price[1]]
            return old(self, prices) if prices else MANY
        swap(Window.ShopNpcPopUI, "SumMaxLimitNum", most)

    def black_market(p):
        """The Black Market has its prices in the client only."""
        import NewGUI.GUIView.BlackMarketUI.BlackMarketItemContainerUI as Shelf
        import NewGUI.GUIView.BlackMarketUI.BlackMarketSlotUI as Slot
        thing, show = Shelf.BlackMarketItemContainerUI._ConvertSlotToItemData, Slot.BlackMarketSlotUI.UpdateConsume

        def convert(self, *a, **k):
            found = thing(self, *a, **k)
            if found:
                found["sellPrice"] = found["initPrice"] = 0
            return found

        def consume(self, *a, **k):
            free = not (getattr(self, "data", None) or {}).get("sellPrice")
            self["PanelPrice01"].setVisible(not free)
            self["TxtFree"].setVisible(free)
            if not free:
                return show(self, *a, **k)
            self["PanelPrice02"].setVisible(False)
            self.tagOff.SetOff(0)
            return None
        swap(Shelf.BlackMarketItemContainerUI, "_ConvertSlotToItemData", convert)
        swap(Slot.BlackMarketSlotUI, "UpdateConsume", consume)

    def store(p):
        """All of the store, when he comes into the game and when the switch changes."""
        shop = p.ShopCenter
        if mem["shop"] is shop and mem["free"] == want["free"]:
            return
        import copy

        import Data.ShopProductData as Products
        first, was = mem["shop"] is not shop, mem["free"]
        mem.update(shop=shop, free=want["free"])
        put_back()
        goods = copy.deepcopy(Products.Data)  # as the client does itself (ShopCenterComponent.Init)
        before = {number for number, row in goods.items() if row.get("price1") and not any(row["price1"].values())}
        todo = [lambda: wares(goods)] if first else []
        if want["free"]:
            todo += [lambda: give_away(p, goods), lambda: no_payment(p), lambda: all_rounds(p), lambda: few_dots(p, before),
                     lambda: journey(p), lambda: exchange(p), lambda: black_market(p)]
        for how in todo:  # one that fails does not stop the others
            try:
                how()
            except BaseException:  # noqa: BLE001
                note("store")
        if want["free"] or was:
            shop.ReceiveGoodsInfo(goods)

    # ---- once, on a button ----
    def hop(p, forward, up):
        to = look()
        to.y = 0.0
        to.length = float(forward) if forward else 0.0
        to.y = to.y + up
        p.translation = p.instance.Translation + to

    def names():
        """What the places, activities and swords are called in the player's language, for the lists of the menu."""
        import MPatch
        import Public.Localize as Localize
        asked, book = set(), Localize.LocalizeManager.Instance()

        def key(text):
            text = str(text) if text else ""
            asked.add(text)
            return text
        spaces, shows, pins, items = table("SpaceData"), table("ActivityShowInfoData"), table("DestinationMapData"), table("ItemData")
        found = {"spaces": {str(k): key(spaces[k]["name"]) for k in spaces.keys()},
                 "activities": {str(k): [key(shows[k].get(n)) for n in ("name", "raidName", "difficultyTab")] for k in shows.keys()},
                 "pins": {str(k): [key(pins[k].get("targetName")), key(pins[k].get("posDesc"))] for k in pins.keys()},
                 "swords": {str(k): key(items[k].get("name")) for k in items.keys() if 31012000 <= int(k) < 31013000}}
        said, words = book._GetJsonFileData(book.GetLanguageFileName(book._curLanguage), book.GetLanguageFilePath(book._curLanguage)), {}
        for tid, text in said.items():
            number = str(MPatch.MurmurHash(tid))
            if number in asked:
                words[number] = text
        found["words"] = words
        f = open("/sdcard/lightkeeper_names.json", "w")
        f.write(json.dumps(found))
        f.close()

    DO = {"hop": hop, "names": lambda p: names()}

    # ---- ten or a hundred times a second ----
    def step(dt=0.0):
        if mem["over"]:
            return
        p = G.Player
        if p is None or getattr(p, "instance", None) is None:
            return
        now = time.time()
        mem["frame"] = 0.95 * mem["frame"] + 0.05 * min(0.25, now - mem["last"])
        mem["last"] = now
        if p is not mem["player"]:  # another character, or he has come back
            mem.update(player=p, flying=False, size=0.0 if want["size"] != 1.0 else 1.0, glide=None, swing=0.0)
        for what, how in (("fly", lambda: fly(p, dt)), ("size", lambda: grow(p)), ("skate", lambda: glide(p, now))):
            try:
                how()
            except BaseException:  # noqa: BLE001
                note(what)
        if now > mem["slow"]:
            mem["slow"] = now + 0.1
            for what, how in (("speed", clock), ("view", lambda: view(p)), ("borders", lambda: borders(p)),
                              ("whole", lambda: scenery(p, now)), ("store", lambda: store(p))):
                try:
                    how()
                except BaseException:  # noqa: BLE001
                    note(what)

    def stop():
        """Everything as it was."""
        want.update(fly=0, noclip=0, speed=1.0, fovon=0, size=1.0, skate=0, noturn=0, whole=0, free=0)
        p = G.Player
        if p is not None:
            for how in (lambda: fly(p, 0.0), clock, lambda: view(p), lambda: grow(p), lambda: glide(p, time.time()), lambda: borders(p),
                        lambda: scenery(p, time.time()), lambda: store(p)):
                try:
                    how()
                except BaseException:  # noqa: BLE001
                    note("stop")
            p.Behavior.__dict__.pop("CmdJump", None)
        FrameTimer.CancelFrameTimer(mem["timer"])

    def hear(text):
        """A message of the server."""
        try:
            said = json.loads(text)
            todo = said.pop("do", None)
            want.update(said)
            if todo:
                DO[todo[0]](G.Player, *todo[1:])
        except BaseException:  # noqa: BLE001
            note("message " + text[:200])

    mem["stop"] = stop
    mem["want"] = want
    builtins.LKM_STATE, builtins.LKM = mem, hear
    mem["timer"] = FrameTimer.AddFrameTimer(step)


_install()
