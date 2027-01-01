"""A bad line for tests: takes connections and datagrams at one address of this computer and passes them on to another one, late and with losses.

    python -I tools/lagline.py 127.0.0.3:47100 127.0.0.2:47100 --delay 50 --jitter 10 --loss 2

--delay: milliseconds in each direction. --loss: percent. A lost datagram is gone; a lost piece of a connection comes 300 ms later, as TCP repeats it, and
everything behind it waits. Only addresses 127.x are taken."""
import argparse
import asyncio
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import gate  # noqa: E402

REPEATED = 0.3
counted = {"passed": 0, "lost": 0, "bytes": 0, "largest": 0}


def late(a):
    return max(0.0, random.gauss(a.delay, a.jitter)) / 1000


async def pour(reader, writer, a):
    """Late, but in order"""
    loop, queue, due = asyncio.get_running_loop(), asyncio.Queue(), 0

    async def out():
        while (one := await queue.get()) is not None:
            await asyncio.sleep(max(0, one[0] - loop.time()))
            writer.write(one[1])
            counted["bytes"] += len(one[1])
        writer.close()
    task = loop.create_task(out())
    try:
        while data := await reader.read(65536):
            due = max(due, loop.time() + late(a) + (REPEATED if random.random() * 100 < a.loss else 0))
            queue.put_nowait((due, data))
    except OSError:
        pass
    queue.put_nowait(None)
    await task


class Line(asyncio.DatagramProtocol):
    def __init__(self, a, to=None, back=None):
        self.a, self.to, self.back, self.others = a, to, back, {}

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        asyncio.get_running_loop().create_task(self.on(data, addr))

    async def on(self, data, addr):
        counted["largest"] = max(counted["largest"], len(data))
        if random.random() * 100 < self.a.loss:
            counted["lost"] += 1
            return
        counted["passed"] += 1
        counted["bytes"] += len(data)
        await asyncio.sleep(late(self.a))
        if self.back:
            self.back[0].sendto(data, self.back[1])
            return
        if addr not in self.others:
            self.others[addr] = asyncio.get_running_loop().create_datagram_endpoint(lambda: Line(self.a, back=(self.transport, addr)), sock=gate.udp_socket("127.0.0.1", 0))
            self.others[addr] = asyncio.ensure_future(self.others[addr])
        way, _ = await asyncio.shield(self.others[addr])
        way.sendto(data, self.to)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("here")
    ap.add_argument("there")
    ap.add_argument("--delay", type=float, default=50)
    ap.add_argument("--jitter", type=float, default=10)
    ap.add_argument("--loss", type=float, default=2)
    a = ap.parse_args()
    here, there = ((one.rpartition(":")[0], int(one.rpartition(":")[2])) for one in (a.here, a.there))
    if not here[0].startswith("127.") or not there[0].startswith("127."):
        raise SystemExit("only addresses of this computer")

    async def connected(reader, writer):
        try:
            other, back = await asyncio.open_connection(*there)
        except OSError:
            writer.close()
            return
        await asyncio.gather(pour(reader, back, a), pour(other, writer, a))
    server = await asyncio.start_server(connected, *here)
    await asyncio.get_running_loop().create_datagram_endpoint(lambda: Line(a, to=there), sock=gate.udp_socket(*here))
    print("ready", flush=True)
    async with server:
        while True:
            await asyncio.sleep(10)
            print(counted, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
