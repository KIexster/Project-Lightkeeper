# Vendor exchanges

The currency exchange and Pandora recordings show purchases of one, three and five units.
The success reply repeats the shop, goods and quantity followed by true and zero.
Weekly, monthly, seasonal and lifetime counters count units purchased. The shop test
checks those counters across a reload, the payment and reward quantities, and refusal
of a further purchase at the monthly limit. It uses local vendor tables and simulated
payments. It does not assume that repeated frames are separate purchases.

## Weekly gift

The loot recording shows one free ShopCenter purchase of product 3000. The server
checks the price, weekly limit and contents in ShopProductData before granting
ten Lumia Leaves. It sends the weekly record and wallet update before the purchase
result and receipt. A full wallet leaves the gift unclaimed. The claim resets
on Monday at 04:00 server time. Run Prepare again if the product table is missing.
Other ShopCenter offers remain unsupported, except those of the next section and those for Silver.

## Silver

Ours: live sold Silver for money, and nobody can have any here. What ShopProductData sells for Silver (464 products with the free ones) costs as many
Lumia Leaves (`server/silver.py`). `server/client/silver.py` changes the prices in the client's table right after the login of the account:
`ShopCenterComponent.Init` copies that table when the player comes into being, so it is too late after that.

`ShopCenter.OnBuy(product, times, first, {discountItem: coupon})`: first says whether he pays `price1` or `price2` (Bright Dust or Silver). The server
counts what has a limit (`purchaseLimit`, `refreshType`) in `ShopCenter_lifeRecord` and its likes, as the shops with a vendor do. Something for the
wardrobe that he has already is refused. Missing: coupons, and the page that turns Silver into other currencies.

What ShopProductData sells for money (`rechargeID`) costs as many Lumia Leaves as the Silver that the money is worth (RechargeData, `silverWorth`:
$4.99 are 300). The client gets these prices with those of the Battle Pass (`hotfix.prices`) and asks with
`Recharge.CheckRechargeValid(rechargeID, productID, product)`; the answer is `ShopCenter.BuyResult`. Ours: all that live gave day by day, week by
week or level by level comes at once (the gifts of seven days, the week cards, Tree of Light's Blessing, Growth Fund, Season Treasury, the paid
row of Hero Blessing, the Patron Bundle); of the Black Market Coins that live rolled it is the least, 1500 a day. So the pages have nothing left to
claim. Bought in the game so far: Tree of Light's Blessing, the three gifts of seven days, a week card, Growth Fund and the paid row of Hero Blessing. Missing: buying
Silver itself (the client asks, and gets no answer).

## Journey Bundle

`server/journey.py`. Read from the client's scripts and tables; there is no recording of it, and it was not tried in the game yet.

- The bundles are the rows of ShopProductData with `pageID` JourneyGiftPackage. Each costs Lumia Leaves, opens with a phase of the season
  (`unlockCond`) and can be bought once a season. `ShopCenter.OnBuy(product, 1)`; the answer is that of the weekly gift, and
  `ShopCenter_seasonRecord` has {product: 1}.
- The gifts are for having bought 0 (the free one), 3, 6, 9, 12 and 14 of them (JourneyGiftRewardData): `ShopCenter.ReceiveJourneyGiftReward(number)`.
  `ShopCenter_journeyBuyNum` is how many he has bought, `ShopCenter_receivedJourneyReward` a list of the gifts that he has had. Its listener
  hears only a change inside the list.
- Ours: that the count and the gifts begin anew with a season, as the limit of the bundles does.
