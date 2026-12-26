"""The exploration of the destinations (docs/exploration.md). Not there yet: for now this only knows which level scripts it needs."""
import combat

PLACES = "DestTreasureBoxData", "DestViewPointData", "DestGamePlayData", "DestInteractExplorationData"  # chests, sights, puzzles, who gives quests


def scripts():
    """The level scripts of everything that counts, for DRGATE_LEVELS (enemies.py)."""
    return sorted({row["etsName"] for name in PLACES for row in combat.table(f"Ets2Data/{name}").values() if row.get("explorationID")})
