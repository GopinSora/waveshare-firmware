# games.py — the GAMES menu. Add a line to GAMES to add another game
# (label, description, colour, module name with a run(lcd, inp, bat) function).
import ui

GAMES = (
    ("BREAKOUT", "bounce and break bricks", ui.VIOLET, "game"),
    ("SNAKE", "eat and grow", ui.GREEN, "snake"),
    ("RUNNER", "tap to jump, endless", ui.CYAN, "runner"),
    ("MAZE", "tilt the marble", ui.YELLOW, "tiltgame"),
)


def run(lcd, inp, bat=None):
    ui.submenu(lcd, inp, bat, "GAMES", ui.VIOLET, GAMES)
