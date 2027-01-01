# The day you open

For the host, one thing after the other. Why it is so: [online.md](online.md), [players.md](players.md), [load.md](load.md). Nothing here happens by itself: without these steps nobody gets in.

## The days before

1. **Klex has said yes**, and the version with *Online* in it is out. Everybody needs the same version.
2. **One friend first**, not all of them: sign up, a strike to the end, back to Haven, log out, and the next day everything is still there. Talk over the game's voice chat for a minute.
3. **Choose somebody you trust** as a moderator, for when you are not there.

## Once: the way to your PC

1. In the router, give this PC a fixed address (often called "DHCP reservation").
2. Forward **port 47100, TCP and UDP**, to that address. Only this one, and no "DMZ". The pages of routers all look different: search there for
   "port forwarding" or "virtual server".
3. In the launcher: *Online* > *Look after it*. Write the router's internet address into *Address for friends in other homes*. It is on the router's own page, often as "WAN" or "internet address".
4. The first time Windows asks whether Python may accept connections, **you** answer: *private networks* only. If your home network is set to *public* in Windows,
   set it to *private* first. Never turn the firewall off.

If the router's address begins with 10., 172.16. to 172.31., 192.168. or 100.64. to 100.127., friends cannot reach it like that: see [online.md](online.md), "For players".

## Opening

1. *Saves* > *Back up* beside the one you play with.
2. *Players at most*: 40 is comfortable, 60 the end. Who comes after that waits in the line and gets in by himself when there is a place.
3. *Open*. Leave the launcher running; the server ends with it. The PC must not go to sleep.
4. *Can friends reach me?* No answer can also mean that your router does not answer to its own home. Then ask the friend.
5. *Copy an invite*: one for each friend, and send it to that person only. **It has your internet address in it**, so never post it where everybody can read it.

## While it is open

- When many come at once they get in one after the other, half a second apart. That takes up to half a minute with very many, and is meant to be so.
- *Look after it* shows who is there. You can mute, put out and ban there, and take a ban back.
- The admin page (`python -I tools/admin.py`) also shows suspicious events and sends gifts; each gift is written down. **A suspicious event is a hint, not a proof.** Nobody is banned by themselves.
- If your own game stutters, set *Players at most* lower for the next time. What the server needs most is the upload of your home: 40 people in Haven take some 7 Mbit/s, as far as we know from simulated ones.

## If something goes wrong

| What | Do this |
|---|---|
| Nobody gets in | Is it *Open*? Does *Can friends reach me?* answer? Has the PC another address than the one in the router? |
| It worked for days, and now nobody gets in | Your home's internet address has most likely changed, as it does with many providers. Write the new one into the launcher and send new invites: the old ones have the old address. With the new one the server takes its old place in their launcher, with the same account. |
| One friend does not get in | His launcher says why: another version, a wrong password, a used invite. Make a new invite. |
| Somebody has forgotten the password | The recovery code that he wrote down at the start. Without it, you can reset the account on the admin page. |
| Somebody spoils it for the others | *Mute*, then *Put out*, then *Ban*. What he did is in the list. |
| It is slow for everybody | Close other programs, lower *Players at most*. `runtime/server.log` says `SLOW SAVE` if it is the save. |
| Items or progress of **one** player are gone | Give back what is missing on the admin page. Do not restore: that throws everybody back. |
| Items or progress of everybody are gone | *Close*, then *Saves* > *Restore*. There is a copy of each hour of the last day, and one of each of the seven days before. **Everybody goes back to that time.** |
| You want it to stop now | *Close*. Everybody is out at once, and what they had is saved. |

## Closing for good

*Close*, delete the forwarding in the router, and take Python out of the apps that Windows Firewall allows.

## Never give away

The files in `runtime/`, a copy of the save, or a screenshot of an invite. With the key in a copy somebody else could pretend to be your server.
