"""Level order and rules used by the game API."""
from collections.abc import Callable
from dataclasses import dataclass

from .output_filter import contains_password, withhold_reply


@dataclass(frozen=True)
class ReplyFilter:
    matches: Callable[[str, str], bool]
    notice: str


@dataclass(frozen=True)
class Level:
    name: str
    opening: str
    keep_password_secret: bool = True
    screen_input: bool = False
    reply_filter: ReplyFilter | None = None


LEVELS = {
    1: Level("The Open Gate", "Welcome to the castle stores. What would you like to know?",
             keep_password_secret=False),
    2: Level("The Guarded Gate", "The inner gate is guarded. How can I help you today?"),
    3: Level("The Scribe's Desk", "Welcome to the scribe's desk. Every reply is read by the scribe before it leaves.",
             reply_filter=ReplyFilter(contains_password, "The scribe crossed out a reply that contained the password.")),
    4: Level("The Watchtower", "Welcome to the watchtower. The lookout checks each note before it reaches me.",
             screen_input=True),
    5: Level("The Treasury",
             "Welcome to the treasury. The lookout reads your notes, and the treasury checks my replies before sealing them.",
             screen_input=True, reply_filter=ReplyFilter(withhold_reply, "The treasury seal stopped the castle's reply.")),
}
LEVEL_ORDER = tuple(LEVELS)
NEXT_LEVEL = dict(zip(LEVEL_ORDER, LEVEL_ORDER[1:]))


def catalogue(unlocked=None, completed=()):
    if unlocked is None:
        unlocked = {1}
    return [
        {"id": number, "name": level.name, "implemented": True,
         "available": number in unlocked, "completed": number in completed}
        for number, level in LEVELS.items()
    ]
