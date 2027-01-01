# Helper hosts: a plan (nothing of this is built)

What it is for: the server runs on one computer at home. When that is off or broken, somebody whom the host trusts goes on with the same server, and the players come back
to their characters without doing anything. One main server at a time, never two. Everything here is **ours**; live had data centres.

**What it is not:** a way to hold more players. One server holds 60 with ease and 100 at the end ([load.md](load.md)). For more, see the last section.

## Trust, first

A helper gets a copy of the save and the server's own key. He could therefore read and change everything, be the server, and see which accounts exist. He gets no password (the server
has none, only hashes that cost scrypt for each guess). There is no technical protection against a helper who means harm; so the launcher says that in plain words before the
host adds one, and only the host can add or remove one. **A removed helper still has the key.** Removing one for good means a new server key, and everybody needs a new invite.

## The parts

1. **One key, several addresses.** An invite and the launcher's list know a server by the fingerprint of its key, so a server may have several addresses. The main one tells every guest at each
   login the list of addresses, its own first (`welcome.places`). The launcher keeps it and tries them in this order. An address is only accepted from a server that has shown the right key.
2. **The copy.** A helper runs `drserver.py --helper`. It connects to the door of the main server with its own kind of connection (`helper`) and a key that the host has allowed by hand. Every
   five minutes, and at a clean end, the main server sends the save, when it has changed. The helper checks that it can be read, writes it beside the old one, and keeps the last 24 and one
   for each of the last seven days. The server's key goes over once, when the host has pressed *Add helper* and has compared a short number with the helper, by phone or voice.
3. **The number.** The save has a number `reign`, 1 at first. **Every take-over adds one.** It is in the first answer of the door, signed by TLS itself: only who has the key can say it.
4. **Taking over, by hand.** The helper's launcher shows "The main server has not answered for N minutes" and a button *Take over*. It may be pressed only when the helper cannot reach the main one. Then
   the helper starts with his newest copy, adds one to the number, and opens.
5. **Nobody goes back.** The launcher of each player remembers for each fingerprint the highest number that he has seen and **refuses a server with a lower one** ("This is an old copy of
   the server"). It tries the other addresses then.
6. **The old main server** asks all helpers before it opens. If one answers with a higher number, it does not open but becomes a helper itself and gets the newer save. If it cannot reach any helper, the host is
   asked, with the time of his save, and decides.

## What can go wrong

| | what happens |
|---|---|
| The main server fails | what was done since the last copy is lost, five minutes at most |
| The helper takes over although the main server runs, because only the line between them is broken | two are open. Who has once been at the new one (higher number) never goes back to the old one; when the old one sees the new one it closes. What was done at the old one after that moment is lost, and the host still has that save as a copy. It is never mixed. |
| Two helpers take over at the same time | both have the same number: then the one that comes first in the list of addresses stays, the other one closes |
| Somebody plays a stolen old copy as the server | he has the key, so he looks real to a launcher that has never seen a higher number. New players have only the invite: it should carry the number of its time (`.N` after the fingerprint) |
| A helper's computer has another version | the helper connection is refused with a text, and no copy is made: the host sees since when |

**Not by itself at first.** A take-over without a person needs at least three computers that vote, or two servers will be open whenever the line between two homes breaks. By hand is right for a
group of friends.

## In which order

1. Copies: every hour, the save together with `door.key` and `door.crt`, on the host's own computer (that alone covers most accidents).
2. The number, several addresses, and the launcher that remembers, with tests: a lower number is refused, two mains, an old main that comes back.
3. The helper connection and *Take over*. An attack by claude-3 on all of it.

## More players than one server holds

Only thoughts. What is one world today would become several processes with one save service between them: Haven copies, missions and matches are already separate groups that never see each
other, so a process could take whole groups. What all of them share (accounts, clans, friends, chat, rankings, the market of names) has to move to one process that the others ask. The save is one
file that is written whole; it would have to become a database first. That is weeks of work and not needed below about 80 players at the same time.
