# Voice

Voice in the fireteam and in one's side of a match goes through the game's **own** voice engine: NetEase's CCMini 2.2.4, seven libraries of the APK
(`libAudioCommon`, `libAudioWebRTC`, `libAudioMNN`, `libAudioProcessing`, `libAudioCCReName`, `libAudioCore`, `libAudioEngine`). The loader starts them from the user's own copy, and our server
has the node that they talk to. Nothing of them is in this repository.

Everything is done **in the game**; there is no switch outside of it. `--no-voice` turns it off, for both sides: `drserver.py --no-voice` and `drloader --no-voice`.
If a server has it and a game cannot load the engine, the game gets a stand-in that does nothing (`voice_stand_in`). Without one it crashed.

## What the player has in the game

| | |
|---|---|
| Speaker button (key `open_voice`) | whom he hears: off, fireteam, side |
| Microphone button (key `open_mic`) | who hears him. Off at each start. Needs the speaker on: "please open listen first" is the client's own rule |
| Settings, Audio & Graphics, Audio | "Voice Chat Volume" (the others, `AUDIO_VOICE_VOLUME`), "Mic Volume" (he, `AUDIO_MIC_VOLUME`), "Lower Volume on Mic Activation" (the game, `OPEN_MIC_REDUCE_VOICE`) |
| Press on a portrait | mute one player |

The buttons are there as soon as he is in a room with somebody. The client has **no list of microphones**, on no platform: a phone uses the one that the system has chosen, a headset
when it is plugged in. Searched the web and YouTube for the voice settings of Destiny: Rising: found nothing but the switch for all chat
([Game8](https://game8.co/games/Destiny-Rising/archives/547158): Settings, Privacy). What stands here was read from the client's scripts (`MainBtnMicUI`, `ChatTools`, `UserSetting`).

**Which microphone:** the one that Windows has as default for communication, also when the player chooses another one in Windows while he speaks, or plugs one in or out (`audio_in.c`). With none at
all he is silent and hears the others. The speakers follow Windows in the same way.

**May the game use it?** As on Android. The first time that he turns the microphone on, the game asks him (`ChatTools.CheckMicPermission`); after his yes it calls `requestPermission("RECORD")`, and the answer goes to
`Platform.OnRequestPermissionsResult(permission, flag)`: 0 is yes, -999 no (-1 on iOS). It asks only once and keeps that in `LocalData/UserCustom`; the loader keeps `LocalData/MicrophoneAllowed`
beside it. If Windows does not allow programs to use the microphone (Settings, Privacy & security), the answer is no, and the game says so each time, until it is allowed there.

**The microphone is open** only while that button is on: the engine asks for sound (`WebRtcAudioRecord.startRecording`) when one presses it, and stops at "Off", when one leaves the room and when the connection is lost.
The log says "the microphone is open" and "closed" each time. The sound goes to the engine and from there to the node; nothing writes it anywhere. A hidden window (`--hidden`) never opens it.

For tests there is a sound in its place: `--voice-file FILE.wav` (48000 Hz, 16 bits, one channel, again and again) or `--voice-tone 140`, like a voice of that pitch. The game asks for the permission
all the same. `loader/tests/audio_in_test.c` has made-up microphones: another one is chosen, unplugged, none, not allowed.

## Other systems (iOS, Android)

The server and the client's scripts are the same everywhere; nothing in `server/voice.py` or `server/chat.py` knows Windows. Only the loader stands between the engine and the system:

| | here | on Android |
|---|---|---|
| the engine | `voice.c` loads the libraries of the APK | the game does it by itself, also for ARM |
| microphone and speaker | `voice_device.c`, `audio_in.c`, `audio_out.c` in the place of the Java classes | the engine's own Java classes |
| the permission | `voice_device.c` | the system's own question (`RECORD_AUDIO`) |

So a phone needs only the address of the node: `nodes` in the answer to 237 is `127.0.0.1` now, and the node listens only there (`voice.py`). A game on another device needs that opened, like the rest of the
server; not decided yet. Not tried on any phone. iOS has another build of the engine in its own copy of the game; we have not looked at one.

## Why the game's own engine

The other way would have been a stand-in for `RtcMgr`'s provider with a codec of our own. The original brings the codec, noise and echo filters, the loudness of each player and the
muting, just as on live, and it needs none of the anti-cheat libraries. Searched the web for the protocol of CCMini: found nothing; what follows is read from the
engine's exported classes and seen in what it sends to us.

## How it comes to a talk

1. The client asks for settings, 315 with `keys` `audio.provider_type` and `audio.audio_state`. Answer: `{"configs": {key: {"v": {"s": text}}}}`, or `"n"` for a number. `CC` starts
   the engine. The state is 1 for an open microphone and 2 for a closed one (seen in 243, which the client sends with its own state); with 1 the microphone would be open at once.
2. It joins the room of its fireteam (237, `docs/social.md`). The answer has `channelInfo.channelConfig.audio_channel_info`, which goes to the engine as it is ("login-session"):

   | | |
   |---|---|
   | `stream` | the channel, a JSON **number** (as text the engine takes 0) |
   | `eid` | the player, a number |
   | `ts`, `sign` | go back to the node with the login; ours is a random ticket for this player in this room |
   | `nodes`, `scores` | `["127.0.0.1:port"]` and a number for each |

   | `info` | a text that is JSON itself: `uid` (his own id), `game`, `query_url` with `http` and `https`: where the engine asks who somebody is |

   Without one of the first four rows: result -7. `servertype`, `ccid`, `cid` can be empty.
3. The engine connects to the node and logs in. `connect-change` -100 is connected, -102 refused.

## Who is speaking

The engine knows the others only by their number. When it hears a new one it asks (`Audio::GameUidsManager`): `GET <query_url>?eids=2,3&appid=0`, and wants `{"data": {"2": {"uid": the id of the
player}}}`. The node answers on the same port, only to somebody with a ticket, and only about those who are in a room with him now (the engine keeps the last address, also when it has left that room). From then on:

- `speaking-list-notify` has the id with the loudness (`uids`, `energy`), and `CCMini.get_rtc_channel_user_info` marks the player with it;
- `ignore-voice` works, that is how the client mutes one player. Without the names it does nothing. Tried with two engines: heard 57 % of the time before, 2 % after.

The sign is a small wave under his portrait, top left: from a loudness of 10, and a livelier one from 50 (`ShowSpeakingState`). The portrait finds him by `uniSDKId` in his entry of
`Team_teamData.teamMemberDict`, his id as text. How it looks on live: searched the web, found nothing; this is what the client draws.

Whose microphone is open comes from the game server: the client says it with 243, the room gets a changed channel (146, `channelChangeType` 7 came, 8 microphone, 10 left; `UConst.ChannelChangeTypeCls`)
with `audioMembers` `{id: {"joinTs", "state"}}`. If 243 is answered with an error, the client leaves the room by itself.

## The node (`server/voice.py`)

TCP: `u32` length with these four bytes, `u16` kind, fields; little endian, a text is `u16` length and bytes, and one byte ends each message.

| kind | from | fields |
|---|---|---|
| 0x8010 login | engine | text channel, u32 player, text JSON (`type`, `qnetversion`), text `ts`, text `sign` |
| 0x8011 answer | node | text channel, u32 player, text, u32 result (0 is yes), three texts |
| 0x6699 sound | both | u32 player, u32 number, u16, u8 flags, text the sound, text, with flags 0x24 one more |
| 0x801c end of sound | both | u16 how many, u32 player for each. The node passes on only the one who sent it |
| 0x800c heartbeat | engine | u32, two texts. The node sends it back |

The engine also knows UDP (0x8008 tells it where, 0x8009, 0x800a, 0x801d), muting on the server, a change of the server and several streams. We use none of them.

- It listens on 127.0.0.1 only.
- It passes the sound on as it is, within the room, and never looks into it or keeps it.
- Twice a second at most it looks up whether both are still in that fireteam or side and have not blocked each other. A client that stays connected hears nothing more.
- Nobody can send in the name of somebody else.

## The loader

`voice.c` loads the libraries when the game asks for them (`dlopen`), `voice_device.c` stands in for the Java classes of the sound device (`org.webrtc.voiceengine`; their methods are known from the
open WebRTC): playback goes to WASAPI. `--voice-probe FILE` talks to the engine without the game, one JSON command per line. Every two seconds the log says how loud
what was said and heard is, and for how much of the time.

## Seen with two games

Fireteam in Haven, with the test sound: nothing before the button, it plays in the other game after "Fireteam", stops after "Off", comes back, and when the fireteam ends both leave the room
(239) and the node. While he speaks, the other game shows the wave under his portrait; after "Off" it is gone. The voice-like sound arrives whole (made 73 % of the time, heard 72 to 76 %), somewhat louder than it was made. Of an even tone about half got through, so do not test with one.
With somebody talking (a sound file with English speech) it arrives as made: 48 to 75 % of the time on one side, 38 to 74 % on the other, two seconds by two seconds. When the connection was cut, the
recording stopped at once and began again 3 seconds later, when he was back.
Without the game (`--voice-probe`) the engine's filters are set differently and take the soft edges (58 %).

In Iron Bar, both on one side: both games are in two rooms at once. The middle choice (the client writes "Fireteam") opens both rooms, the right one with the green player only that of the fireteam,
and "Off" shuts both. In a match the client shows no portraits, so no wave either.

Again on 2026-12-31 with everything in the game: both microphones are shut at the start. The question comes at the first press; ✕ leaves the microphone shut, "Confirm" opens it, and the other
player hears him and sees the wave. After "Off" and "On", and in the next game, it does not ask again. With "Mic Volume" at 1 the other hears nothing (257 of 30,000), with "Voice Chat Volume" at 0 neither. A game
with `--no-voice` in the same fireteam has no voice buttons and goes on. A hidden window is refused. In `files/ccmini` the engine keeps small databases and texts (400 KB), no sound.

## Not there yet

- A real microphone tried in the game: so far only the sound file went this way, with everything but `audio_in.c`, and that only with made-up microphones.
- Three players at once in the game, and an opponent in a match. Without the game (four engines at the node): two who talk at the same time are both heard by the third, and the one in another room hears nothing.

## Between two PCs

A guest's game reaches the voice node through his own `guest.py` and the door (docs/players.md), as a stream of the same connection; it gets the address
of his side (`Guest.voice` in `server/door.py`), never one of the host. Tried with two hidden games as guests in one fireteam, everything on one
computer (127.0.0.2 the host, 127.0.0.3 a bad line made by `tools/lagline.py`), a made-up microphone:

| Line | Packets in 20 s | What the other game played |
|---|---|---|
| as it is | 313 of 313 | the whole speech |
| 100 ms there and back, 2 % lost | 324 of 324 | the whole speech |

Muted by the host: nothing more is passed on; unmuted: it goes on. Out of the fireteam: silence. Not tried: two real computers, real microphones.
