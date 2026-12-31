"""Reading a game that goes on running: what is read can be gone or half written at that moment."""
import time

TRIES, PAUSE = 4, .02  # so often, with so many seconds between


def steady(read, right, tries=TRIES, pause=PAUSE):
    """What read() gives, as soon as right() says that it is whole. After the last try, whatever it gave then."""
    for left in range(tries - 1, -1, -1):
        found = read()
        if right(found) or not left: return found
        time.sleep(pause)
