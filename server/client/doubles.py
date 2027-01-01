"""START SOLO beside START MATCHMAKING, and below each bot in the room before an activity a button that puts another character of the player there
(server/doubles.py). This runs inside the client; the server sends it as doubles.json, which tools/clientmods.py makes from this file. Nothing of the
game is changed on the disk."""


def _install():
    import json
    import traceback

    import cc
    import ccui
    import Core.UI.CommonWidget.ComActivityBtnUI as Buttons
    import Game.Game as G
    import NewGUI.GUITools.ActivityUI.ActivityUIHelper as ActivityUIHelper
    import NewGUI.GUITools.MatchTools as MatchTools
    import NewGUI.GUIView.MatchUI.MatchChooseRoleUI as Choice
    import NewGUI.GUIView.MatchUI.MatchMainUI as Main
    import NewGUI.GUIView.MatchUI.MatchRoleUI as Roles
    from Core.UI.CommonWidget.ComUIFactory import ComUIButtonType, ComUIWidgetEnum
    from Core.UI.CUIWidget import CUIWidget
    from Core.UI.CustomLayout.LayoutTools import WrapperNode
    from NewGUI.GUIView.CharacterUI import CharacterUtil
    from Public.Localize import LanguageEnum, LocalizeManager
    PLACES = {int(one) for one in "lightkeeper:places".split(",") if one.isdigit()}
    CHOOSING, CLOCK = 3, "TID_ActivityPanel_PY_ComActivityBtnUI_1"
    WIDE, HIGH, DOWN, LETTERS = 240, 54, 8, 22  # of the button below a bot; from what is above it; its text
    WIDTHS = {"PanelStart": 380, "PanelEnter": 480}  # the game gives both 430, which is narrow for START MATCHMAKING
    state = {"bot": None, "role": None, "page": None, "list": False}

    def say(what):
        """To the server, with a call that it knows (battlepass.cs_Recharge__CheckRechargeValid)."""
        G.Player.server.CallServer("Recharge.CheckRechargeValid", "lightkeeper doubles", json.dumps(what), 0)

    def patch(where, **made):
        """Puts ours in the place of the game's, each made from the one that was there. That one stays when this is sent once more."""
        olds = where.__dict__.get("lightkeeperDoubles")
        if olds is None:
            olds = where.lightkeeperDoubles = {}
        for name, make in made.items():
            if name not in olds:
                olds[name] = getattr(where, name)
            setattr(where, name, make(olds[name]))

    def careful(do, *more):
        """An error of ours must not keep the game from going on."""
        try:
            return do(*more)
        except BaseException:  # noqa: BLE001
            say({"error": traceback.format_exc()[-1500:]})

    def label(button, text):
        for name in ("normalTxt", "disableTxt"):
            widget = getattr(button, name, None)
            if widget:
                widget.setStringEx(text)

    # the page of an activity

    def alone(self):
        return (self._gameplayID in PLACES and self._maxTeamNum > 1 and G.Player.Team.GetTeammateNum() <= 1 and bool(self._btnInfo)
                and self._btnInfo[0] == ActivityUIHelper.ActivityOpenState.Normal and self.btnEnter.isVisible())

    def both(self):
        language = LocalizeManager.Instance().GetCurLanguage()
        if alone(self):
            self.btnStart.SetVisible(True)
            self.btnStart.SetBgImageByButtonType(ComUIButtonType.Secondary)
            label(self.btnStart, "JUGAR SOLO" if language == LanguageEnum.LANG_ES_LA else "START SOLO")
            if language == LanguageEnum.LANG_EN:
                label(self.btnEnter, "START MATCHMAKING")
            self.lightkeeperSolo = True
        elif getattr(self, "lightkeeperSolo", False):
            self.lightkeeperSolo = False
            self.btnStart.SetStringByKey(CLOCK)

    def _UpdateBtnStart(old):
        def new(self):
            result = old(self)
            careful(both, self)
            return result
        return new

    def widths(self):
        if getattr(self, "lightkeeperSolo", False) and self.btnStart.isVisible() and self.btnEnter.isVisible():
            for panel, wide in WIDTHS.items():
                self._inst[panel].setContentWidth(wide)
            self.ListBtn.refreshView()
            ccui.Helper.doLayout(self._inst["PanelPosition"])

    def _UpdateListBtn(old):
        def new(self):
            result = old(self)
            careful(widths, self)
            return result
        return new

    def names(self):
        """{character: what the player's language calls him}. A label of the page looks the texts up."""
        label, found = self.btnStart.normalTxt, {}
        text = label.getString()
        for one in CharacterUtil.GetRoleDataList():
            label.setStringByKey(CharacterUtil.GetRoleName(one["roleID"]))
            found[one["roleID"]] = label.getString()
        label.setStringEx(text)
        return found

    def go(self):
        number, called = self._gameplayID, careful(names, self)
        # what Gameplay.StartCheckMatch asks first, such as about a character below the recommended power. That itself wants a full fireteam, or looks for one
        tips, _ = ActivityUIHelper.GetActivityOpenTipsList(number, 0, self._btnInfo, extraData=self._extraData)
        ActivityUIHelper.ShowTipsList(tips, lambda: say({"start": number, "names": called}), number)
        return True

    def _OnClickBtnStart(old):
        def new(self, *more):
            return None if careful(alone, self) and careful(go, self) else old(self, *more)
        return new

    # the room

    def bots():
        return [eid for eid, one in dict(G.Player.Match.roleDict or {}).items() if one.get("uid") == ""]

    def solo():
        return G.Player.Gameplay.activityState == CHOOSING and not G.Player.Gameplay.IsSparrowRaceGameplay(G.Player.Gameplay.gameplayID) and bool(bots())

    def OnCreateRoom(old):
        def new(self, room):
            """The live room begins with the choice of the player's own character. Here he sees first who goes with him."""
            state["page"] = self
            before = self._playerPrepareState
            if careful(solo):
                self._playerPrepareState = 1
            try:
                return old(self, room)
            finally:
                self._playerPrepareState = before
        return new

    def _SetReadyBtnTxt(old):
        def new(self):
            """READY, or not after all: with that the buttons of the bots go and come."""
            result = old(self)
            for slot in self._matchRoleUI._matchSlotList:
                if getattr(slot, "lightkeeperButton", None):
                    careful(button, slot)
            return result
        return new

    def RefreshPlayerEntity(old):
        def new(self, cb=None, cameraPosType=None):
            """The game shows what is below the characters when the camera comes back from the list. Here it has never been there."""
            def there():
                if self.IsCCObjValid() and not state["list"]:
                    self.MoveCameraToChoose(False)
                    for slot in self._matchSlotList:  # they were filled before the page was known
                        button(slot)
            if cb is None and cameraPosType == MatchTools.CameraPosEnum.Six_Player and careful(solo):
                cb = lambda *more: careful(there)
            return old(self, cb, cameraPosType)
        return new

    def choose(slot):
        page = state["page"]
        if state["bot"] is None and page and slot._avatarData and careful(solo):
            state["bot"], state["role"] = slot._avatarData["id"], slot._avatarData["roleID"]
            G.Player.Match.PauseChooseRoleTime(True)
            page._ShowChooseRoleUI(False)

    def button(slot):
        made, page = getattr(slot, "lightkeeperButton", None), state["page"]
        if page and not page.IsCCObjValid():  # that of the room before; this one says itself when it is there (RefreshPlayerEntity)
            page = None
        show = bool(slot._avatarData) and not slot._avatarData.get("uniSDKId") and slot._avatarData["id"] in bots() and solo() and not (page and 1 in (page._localPrepareState, page._playerPrepareState))
        if show and not made and page:
            model = page["*NodeBtnRole"]
            node = model.clone()
            slot._nodeRole.addChild(node)
            edges = node.getComponent("__ui_layout")
            if edges:  # it has the rules of the button that it was copied from
                edges.setPositionPercentXEnabled(False)
                edges.setPositionPercentYEnabled(False)
            node.setContentSize(cc.Size(WIDE, HIGH))
            node.setAnchorPoint(cc.Vec2(0, 1))
            node.setLocalZOrder(50)
            ccui.Helper.doLayout(node)
            wrapped = WrapperNode(page, node, CUIWidget)
            wrapped._uiFile = model._uiFile  # its look goes by the name of the file that it is from (ComUIButtonBase)
            slot.lightkeeperNode = node
            made = slot.lightkeeperButton = page.CreateCommonWidget(ComUIWidgetEnum.NewButton, wrapped, cb=lambda *more: careful(choose, slot))
            made.SetFontSize(LETTERS)
            made.SetStringByKey("TID_Matchmaking_PY_MatchMainUI.py_7")
        if made:
            made.SetVisible(show)
        if made and show:  # what is above it goes to the left for a long name
            tutor = slot._nodeRole["PanelSize.PanelTutor"]
            corner = slot._nodeRole.convertToNodeSpace(tutor.convertToWorldSpace(cc.Vec2(0, tutor.getContentSize().height)))
            slot.lightkeeperNode.setPosition(cc.Vec2(corner.x, corner.y - DOWN))

    def named(slot):
        """The game keeps the name that it has begun with: in the live room nobody else came into a place."""
        if slot._avatarData and slot._avatarData["id"] in bots():
            slot._nameCard = slot._avatarData.get("nameCard") or slot._nameCard

    def RefreshRoleIcon(old):
        def new(self, *more):
            careful(named, self)
            result = old(self, *more)
            careful(button, self)
            return result
        return new

    def still_ready(page, one):
        index = page._GetPlayerAvatarIndex(one["id"]) if one["id"] in bots() else None
        if index is not None:
            page.scrollPlayer.GetItem(index).UpdateNodeState(1)

    def _RefreshPlayerInfo(old):
        def new(self, one):
            """Whoever changes is no longer ready in the list of the members, until the server says so again. A bot always is."""
            result = old(self, one)
            careful(still_ready, self, one)
            return result
        return new

    # the list of his characters, for a bot

    def stands_there():
        """The list shows the player at first, whatever character it is opened with."""
        G.ProxyMgr.GetProxy(G.ProxyMgr.ProxyEnum.MatchMainUIProxy, True).OnChangeChooseRole(state["role"])

    def OnUIShow(old):
        def new(self, args):
            state["list"] = True
            if state["bot"] is None:
                return old(self, args)
            result = old(self, dict(args or {}, roleID=state["role"]))
            careful(stands_there)
            return result
        return new

    def OnUIHide(old):
        def new(self, *more):
            state["list"] = False
            if state["bot"] is not None:
                state["bot"] = None
                careful(G.Player.Match.PauseChooseRoleTime, False)
            return old(self, *more)
        return new

    def _OnClickBtnUse(old):
        def new(self, *more):
            if state["bot"] is None:
                return old(self, *more)
            careful(say, {"bot": state["bot"], "role": self._roleID})
            self._OnClickBtnGhostClose(True)  # his own character comes back into his place
        return new

    def _SetChangeBtnInfo(old):
        def new(self, *more):
            result = old(self, *more)
            if state["bot"] is not None:  # the rules about the power are for himself
                self.btnUse.SetBgImageByButtonType(ComUIButtonType.Main)
                self.btnUse.SetStringByKey("TID_Character_Panel_PY_CharacterBasicUI.py_1")
            return result
        return new

    patch(Buttons.ComActivityBtnUI, _UpdateBtnStart=_UpdateBtnStart, _UpdateListBtn=_UpdateListBtn, _OnClickBtnStart=_OnClickBtnStart)
    patch(Main.MatchMainUI, OnCreateRoom=OnCreateRoom, _RefreshPlayerInfo=_RefreshPlayerInfo, _SetReadyBtnTxt=_SetReadyBtnTxt)
    patch(Roles.MatchRoleUI, RefreshPlayerEntity=RefreshPlayerEntity)
    patch(Roles.MatchInfoSlot, RefreshRoleIcon=RefreshRoleIcon)
    patch(Choice.MatchChooseRoleUI, OnUIShow=OnUIShow, OnUIHide=OnUIHide, _OnClickBtnUse=_OnClickBtnUse, _SetChangeBtnInfo=_SetChangeBtnInfo)


def _begin():
    """The client says nothing about an error in what the server sends (PlayerAvatar.DoHotfix), and there may be no player yet who could."""
    try:
        _install()
    except BaseException:  # noqa: BLE001
        import traceback
        f = open("/sdcard/lightkeeper_doubles.log", "w")
        f.write(traceback.format_exc())
        f.close()


_begin()
