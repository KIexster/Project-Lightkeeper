# Saving with many accounts: a plan

**Nothing of this is built.** Why it will be needed: [load.md](load.md), "The save". One file has all accounts, it is written whole, and meanwhile nobody gets an answer.

## Not a file for each account

That is what comes to mind first, but a gift, a clan or a letter changes two accounts, and two files cannot be replaced at the same moment. A server that is killed in between leaves the
gift with both or with neither. Others say so, too: [Google's guide for game databases](https://docs.cloud.google.com/spanner/docs/best-practices-gaming-database) names items that are
doubled as what comes of changes that are not all or nothing, and on [gamedev.net](https://gamedev.net/forums/topic/689210-improving-persistent-data-consistency/) it is the same with two files for
one trade. It would need a journal of its own, and the copies and the launcher would have to handle a folder instead of a file.

## Step 1: the same file, but only who plays is put into text again

Most of the time goes into turning everything into text, also the accounts of people who are not there.

- The server keeps the text of each account from the last time. A save makes a new one only for who is connected or was since the last save, and for accounts that something has marked.
- All texts are put together at one moment, in the one thread of the gate. A gift is in both accounts or in neither, as today.
- Another thread writes them to the `.tmp` and replaces the file. Only one such write at a time; if something has changed meanwhile, the next one follows.
- Who changes the account of somebody who is not there has to mark it (`touch`). In case one place forgets it, all accounts are compared once an hour and at the end, and a difference goes
  into the log as an error.

What the points of the question become:

| | |
|---|---|
| Something between two players | one moment, one file: whole or not at all |
| An old save, and going back | the format stays the same, so nothing has to be converted, in either direction |
| Copies and the backups of the launcher | still one file, no change |
| Solo | stays as it is: at once, whole |

The time without answers then goes by the 20 who play, not by the 300 who have an account. By the figures in load.md: 35 ms instead of 549 ms (with 1,000 artifacts each). That is
worked out, not measured. What remains is that the disk gets the whole file each time: 63 MB for 300 full accounts, so the pause between two saves has to go by the size as well.

## Step 2, only if step 1 is not enough: SQLite

One file with a row for each account; only the rows that have changed are written, all of one save in one transaction. After a power cut its write-ahead mode loses at most the last
transactions, but [the file stays whole](https://www.sqlite.org/pragma.html#pragma_synchronous), which our file does not promise today. Copies of a running server go through
[its own backup function](https://www.sqlite.org/backup.html), not by copying the file.

It costs more: the launcher reads and copies saves as JSON, so does everything in `tools/`, and an older version cannot open the new save. So the old JSON would have to stay beside it and
there would have to be a way to write JSON again. Python brings SQLite along; whether every Python that the launcher accepts does is to be checked first.

## When

The ticker of the gate runs every 100 ms. A save of 50 ms is not felt; that is about 6 MB (8.7 ms for each MB):

| Who has an account | 50 ms are reached with about |
|---|---|
| new players (16 KB) | 350 accounts |
| 1,000 artifacts (0.21 MB) | 28 accounts |
| 4,000 artifacts (0.8 MB) | 7 accounts |

How big a normal account becomes after some weeks nobody knows yet; the largest one that we have seen is 1.9 MB. So not by the number of accounts: the server measures each save anyway (`GateDb.cost`) and should write a line
into the log when one takes more than 50 ms. **Step 1 is worth it when that line comes regularly, step 2 when the file is above about 100 MB** (ours, a guess: then each save is longer on the disk
than the pause should be).

## Sooner than all that: friends and chat

`runtime/social/NAME.json` (friends, groups, whispers; `friends.Store`) is a second file, and it has two faults today:

1. **Each whisper copies all channels in memory and writes the whole file at once**, and with `json.dump`, which takes nine times as long as what `gate.saved` does. It holds up to 200 messages for each pair of
   players, and `GateDb.calm` does not count there. How long it takes with many channels has not been measured.
2. **It is in no copy**: neither in the hourly ones nor in the backups of the launcher. Whoever puts an old save back has the characters of then and the friends of now.

For 1: `gate.saved`, and for channels no copy but only the one message taken back if it fails; then the same pause as the characters. For 2: a copy with the ending `.social` beside `.key`.
Both are small and do not need step 1.
