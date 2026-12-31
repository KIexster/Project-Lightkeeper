"""Copies of the save while others play here (drserver.py --open): one each hour if something has changed. The last 24 stay, and the last one of each of the
seven days before. They are in the launcher's list of backups (launcher/src/saves.rs), next to those that the player has made, which nothing here touches.

With each goes what friends.py keeps about them (friends, groups, whispers), with .social at the end, and the key of this server (door.key), as a file of the same name with .key: the accounts and the passwords in the save are worth nothing without it,
because a guest's computer knows the server by that key. So a copy is as secret as the key itself."""
import asyncio
import os
import re
import shutil
import time

import gate

EVERY, HOURS, DAYS = 3600, 24, 7
MARK = " (hourly)"
OURS = re.compile(r"(\d{4}-\d\d-\d\d) \d\d\.\d\d\.\d\d" + re.escape(MARK))


def folder(save, runtime):
    """Where the launcher looks for the copies of this save, or None if it is not one of the launcher's."""
    save, runtime = os.path.abspath(save), os.path.abspath(runtime)
    name = os.path.splitext(os.path.basename(save))[0]
    if os.path.normcase(save) in (os.path.normcase(os.path.join(runtime, "gate_db.json")), os.path.normcase(os.path.join(runtime, "saves", name + ".json"))):
        return os.path.join(runtime, "saves", "backups", name)
    return None


def ours(place):
    """The names of our copies there without their endings, the newest first"""
    return sorted((name[:-5] for name in os.listdir(place) if name.endswith(".json") and OURS.fullmatch(name[:-5])), reverse=True) if os.path.isdir(place) else []


def content(path):
    """None if there is no such file"""
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def copy(save, key, place, now=None):
    """One copy. None if nothing has changed since the last one"""
    there = ours(place)
    data, social = content(save), content(os.path.join(os.path.dirname(save), "social", os.path.basename(save)))  # as friends.path
    last = os.path.join(place, there[0]) if there else ""
    if there and (content(last + ".json"), content(last + ".social")) == (data, social):
        return None
    os.makedirs(place, exist_ok=True)
    to = os.path.join(place, time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(now)) + MARK)
    if os.path.exists(key):  # first: a copy in the list always has its key
        shutil.copyfile(key, to + ".key")
    if social is not None:
        with open(to + ".social", "wb") as f:
            f.write(social)
    with open(to + ".tmp", "wb") as f:
        f.write(data)
    os.replace(to + ".tmp", to + ".json")
    tidy(place)
    return to + ".json"


def tidy(place):
    """Takes away those of our own copies that are too old"""
    there, days = ours(place), {}
    for name in there:
        days.setdefault(OURS.fullmatch(name)[1], name)  # the last one of its day
    stay = {*there[:HOURS], *list(days.values())[:DAYS + 1]}
    for name in there:
        if name not in stay:
            for end in ".json", ".social", ".key":  # in this order: never a copy without its key
                if os.path.exists(os.path.join(place, name + end)):
                    os.remove(os.path.join(place, name + end))


async def watch(runtime, key, log):
    place = folder(gate.DB.path, runtime)
    if not place:
        return log(f"copies of the save: none, {gate.DB.path} is not in the launcher's list")
    if there := ours(place):  # a server that starts again and again must not push the older copies out
        await asyncio.sleep(max(0, EVERY - (time.time() - os.path.getmtime(os.path.join(place, there[0] + ".json")))))
    while True:
        try:
            if os.path.exists(gate.DB.path) and (made := await asyncio.to_thread(copy, gate.DB.path, key, place)):
                log(f"a copy of the save: {os.path.basename(made)}")
        except OSError as error:  # a full disk must not end the server
            log(f"no copy of the save: {error}")
        await asyncio.sleep(EVERY)
