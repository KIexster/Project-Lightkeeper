# The store

Bundles, cosmetics, the pages that were sold for money, silver, and the Black Market. `server/store.py`, tested by `tools/test_store.py`; the half inside
the client is `store` in `server/client/mods.py`. The Exchange is `server/shops.py`, the season pass `docs/season.md`, the draws `server/draws.py`.

**Everything is free** as long as the switch on the page *Cheats* of the mod menu is on (`mods.STATE["free"]`, on from the start). With the switch off the
goods have the prices of the game's own tables, in things that one finds in the game. **Nothing is ever sold for money**, and no payment service is asked.

## Who does what

The client has the goods (`ShopProductData`) in memory and changes them only when the server says so (`ShopCenter.ReceiveGoodsInfo`). Our half in the client

- writes down what there is, for the server: `/sdcard/lightkeeper_store.json` (on Windows `runtime/sdcard`). It is the game's own data and is never committed;
- sets the prices to zero, so that the client's own FREE appears. Goods with a `rechargeID` keep it, because the pages need it;
- answers for `Recharge.QuerySkuDetails` (the price) and `Recharge.SendPaymentRequest`, which would open the payment: it only sends the call below;
- shows the goods of all three rounds of the Bright Dust Store, and those that otherwise come only from the draws (`jumpTo`);
- corrects windows that divide by the price or forget to hide a label when it is zero.

| Call | Answer |
|---|---|
| `ShopCenter.OnBuy(goods, times, first price, discount)` | `ShopCenter_…Record[goods]`, `ShopCenter.BuyResult(goods, times, done, UConst.ShopCenterErrorEnum)`, the things |
| `Recharge.CheckRechargeValid(rechargeID, product, goods)` | the same; without goods it is a pack of silver (`Recharge_specials`: which ones he has had) |
| `ShopCenter.ReceiveJourneyGiftReward([number])` | presents for so many purchases: `ShopCenter_journeyBuyNum`, `ShopCenter_receivedJourneyReward` |
| `HeroBlessing.ChooseHero(role)` | `HeroBlessing_heroID`, `_bought`, `_level` |
| `BlackMarketer.ReqPurchaseGoods(slot, goods)` | `BlackMarketer_goodsSlotData` {slot: {`slot`, `goodsID`, `purchased`, …}}, `BlackMarketer_purchasedCnt` |

`ShopCenter_dustShopRound` is 1 to 3. Without it the Bright Dust Store stays at *Loading*. The seven days of a gift are a set of bits
(`ShopCenter.BitsetAutoSyncFunc("newbieRewardRecord", day, True)`).

## What is ours

- Pages with rewards for many days or levels (Peacemaker's Gifts, Blessing, Hero's Vault, Hero Blessing) give all of them at once.
- The limits of the game stay (once a day, a week, for ever). What has none can be taken up to 99 times with one press; that is the client's own number.
- What lies on the shelves of the Black Market is picked by the weights of the client's table, anew each week, and while everything is free also after each
  purchase. Selling there and its bounties do nothing yet.
- While everything is free there are always at least 100 charms of each kind for the draws.
- The card of a character that everybody has already becomes what the draws give for it.
