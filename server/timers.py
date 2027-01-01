"""What happens to a player after some seconds. A timer of the loop keeps all that it needs in memory until it is due, and that is the whole session
of the player, with all monsters of his mission. So they stop when he leaves (GateUdp.ticker): a step of ten minutes would keep him for ten minutes,
and a step of a quest that looks again every second (steps.Step.wait) for ever."""
import asyncio


def later(session, seconds, what):
    """what() after some seconds, if he is still there."""
    mine = session.__dict__.setdefault("timers", set())
    if mine is None:  # he has left
        return

    def due():
        mine.discard(handle)
        what()
    handle = asyncio.get_running_loop().call_later(seconds, due)
    mine.add(handle)


def stop(session):
    """He has left: nothing of his happens any more, and nothing new begins."""
    mine, session.timers = session.__dict__.get("timers"), None
    for handle in mine or ():
        handle.cancel()
