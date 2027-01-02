"""The shop shows Lumia Leaves where it wants Silver (server/silver.py). This runs inside the client; the server sends it as silver.json, which
tools/clientmods.py makes from this file. Nothing of the game is changed on the disk."""


def _install():
    from Data import ShopProductData
    from Public.Utils import CommonUtil
    from Universal.UPublic import CAReleaseUtils
    SILVER, LEAF = 2100001, 2200001
    CommonUtil.BeforeHotfixData()  # its tables cannot be changed otherwise
    for key in list(ShopProductData.Data):
        row = ShopProductData.Data[key]
        new = {name: {LEAF: row[name][SILVER]} for name in ("price1", "price2", "showPrice1", "showPrice2") if SILVER in (row.get(name) or ())}
        if new and row.get("pageID") != "Currency":
            ShopProductData.Data[key] = {**row, **new}
    CAReleaseUtils.AfterHotfix(ShopProductData)
    CommonUtil.AfterHotfixData()


def _begin():
    """The client says nothing about an error in what the server sends (PlayerAvatar.DoHotfix)."""
    try:
        _install()
    except BaseException:  # noqa: BLE001
        import traceback
        f = open("/sdcard/lightkeeper_silver.log", "w")
        f.write(traceback.format_exc())
        f.close()


_begin()
