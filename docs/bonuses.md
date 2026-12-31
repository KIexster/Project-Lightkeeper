# Download center, ranks of the Black Market and M.I.N.D.

Rewards behind a button of their own (`server/bonuses.py`, `server/mind.py`). What the buttons send is read from the client's scripts; there is no recording of
an answer. Not tried in the game yet.

| button | the client calls | the property that it watches | reward |
| --- | --- | --- | --- |
| Download center | `Space.TakeDownloadReward()` | `downloadMapRewardTaken`: true, and the button says that he has had it | `Download_Reward` |
| Black Market, ranks | `BlackMarketer.ReceiveAffectionLevelRewardList(levels)` | `BlackMarketer_affectionData`: `level`, `exp`, `levelReward` (the ranks that he has had: {rank: true}) | `BlackMarketer_likability_1` to `_30` |
| M.I.N.D. | `Narrative.ReceiveNarrativeLevelReward(levels)` | the set of bits `levelRewardRecord`, `Narrative.BitsetAutoSyncFunc("levelRewardRecord", level, True)` | `Story_Step_1` to `_30` |

`levelReward` is a map, and its listener hears only a change inside it, so a claim sets one rank at a time. Until now we sent a list, and the page went
on to show every rank as not claimed. The names of the rewards are those of `AffectionLevelData` and `NarrativeLevelData`.

`RewardControlData` lets a player have each of them once in his life, and the server keeps that count with those of the other rewards
(`Rewards.allowed`). A rank whose reward an imported character has had in the live game (tools/character.py) does not pay again.

Ours, because it is nowhere to read here:

- That `Download_Reward` belongs to the Download center. `RewardDetail` calls it "reward for downloading resources".
- A character that never was in the live game has rank 1.

Missing: buying, selling and bounties in the Black Market, so nothing raises the rank; the rewards for the number of purchases
(`BlackMarketer.ReqReceivePurchaseRewards`); the boxes above rank 30 (`BlackMarketer_likability_MAX`).

## M.I.N.D.

The client calls it Narrative. `NarrativeKeywordData` (made by Prepare) has its entries: a condition for each (`unlockCond`, UnlockConditionData) and the
XP that it gives, 500 for a collectible of a destination and 10 for an entry of the Lore. 1000 XP are a level, up to 30.

- An entry is unlocked as soon as its condition is met: `Narrative.BitsetAutoSyncFunc("unlockKeywords", entry, True)`. It stays unlocked.
- `Narrative_level`, `Narrative_exp` (in the level) and `Narrative_totalExp` follow from the entries.
- Ours: some entries of the live game waited for a click (`needInteractKeywords`); here they open by themselves. The orange dots of new entries are missing.
- What all the entries give is not enough for level 30, so the live game had more sources (the text of the page names the quests of the characters).
  They are not known.
- Without the table he has level 1, whose reward can be claimed.
