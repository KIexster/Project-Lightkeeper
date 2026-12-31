# Destiny Rising: network analysis (static)

Date: 2026-12-21. Client 1.3.61482375 (`com.netease.g108na`), x86_64 libraries from the APK.

## Engine and client
- Engine: **NetEase Messiah** (more than 20,000 `Messiah` references in `libGame.so`).
- Game logic in **Python** (several versions are referenced; 3.12 is the most frequent). Look for the script packages inside `data/.../files/Package` and `Engine`.
- `libunisec.so`: NetEase's protection/anti-tamper layer. Do not touch it while the servers are live.

## Game protocol (the critical piece for the server emulator)
- Transport: **KCP over UDP** (`async_kcp_connection_impl`, `kcp_listen_connection`; `libCommonLib.so` has its own variant `ICCKCP_*`).
- RPC: **protobuf** with services in the `mobile.server` namespace:
  - `IGateService` (client → server) and `IGateClient` (server → client), with two implementations: `mb_gate_client` and `sr_gate_client`.
  - Visible messages: `Ping`, `TraceRoute`, `GateMsg`, `CtrlMsg`, `UserData`, `GameLoad`, `SpaceData`, `AreaCreateEntityMsg`, `AoiInfo`/`AoiProp`/`AoiGuid`, `PropDict`/`PropItem`/`PropValue`, `Position`, `Direction`, `GroupInfo`, `EncryptString`…
  - This is the classic NetEase entity/AOI model: the server pushes entities and properties, and the client sends RPCs to entities.
- Encryption: OpenSSL 1.1.1k (libGame) / 1.1.1q (libCommonLib). There is an `EncryptString` type and "encrypted module" in Python. The KCP channel probably negotiates a session key; this needs confirming with a capture.
- No certificate-pinning strings found (the "pinning" matches were animation names). Not conclusive: it may be implemented without descriptive strings.

## A large segment in pieces
From a segment of about 730 bytes on, the client mostly sends three datagrams instead of one: two halves, and a spare one, which is the two XORed. So one of them may get lost.
Between about 1,000 and 1,100 bytes it sent the segment whole. No segment was longer than 1,968 bytes; more text than that goes as several.

| Bytes | What |
|---|---|
| 4 | `conv`, as in every segment |
| 2 | `0x8000` + the length of the whole segment with its head of 24 bytes, **high byte first** |
| 2 | number of the group, low byte first. Sent again, a segment gets a new one |
| 2 | number of the piece, low byte first: 0 and 1 the halves, 2 the spare one. Only the low six bits; the two above them are not always the same (0x80, 0x40 or 0), what they mean is not known |
| the rest | the piece. All are equally long, so the end of the last half can be filled up: the length says where to cut |

A 711-byte message is `82 df 01 00 80 00`, `82 df 01 00 81 00` and `82 df 01 00 82 00`: 0x2df is 735, 711 and the 24 of the head.

Until 2026-12-31 the server took the first byte of the length for a command (0x85, 0x87) and looked for the number one byte too early, so it understood none of them. It did not answer,
the client sent the segment again and again and then gave up: "Network unstable", error 11250. Seen with messages of our own from 780 characters on; whether players lost connections by it is
not known. Tried with one game after the change: 40 sizes from 100 to 20,000 characters in each direction (`GateSession.fec_piece`, `tools/test_link.py`). The server itself sends
ordinary segments with up to 960 bytes of text and no such pieces.

## Domains found in local data (SDK and services, not the game gate)
- Login/SDK: `protocol.unisdk.easebar.com`, `sdk-os.mpsdk.easebar.com`, `g108naxx2gb.gmsdk.gameyw.easebar.com`, `unisdk.update.netease.com`
- Announcements/notices: `g108na-announcement.h5.easebar.com`, `notice.easebar.com`
- Telemetry/network: `explore.pharos.easebar.com`, `data-detect.nie.easebar.com`, `audiostatlog.cc.easebar.com`
- Others: `kefu` (support), `cashier.matrix` (payments), `inneraudioms.cc` (voice chat), `sdkgate.pushv3.easebar.com:25004` (push), Discord.
- The gate address (IP:UDP port) does **not** appear statically: it is probably fetched at runtime (server list over HTTPS).

## Next step
Observe live connections with the game open (root, `/proc/net/udp*` filtered by UID 10050), with no client changes, to get the gate IP/port and the HTTPS hosts used to log in.
