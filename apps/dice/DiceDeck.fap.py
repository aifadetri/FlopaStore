# /// flipctl
# name = "Dice Deck"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAMklEQVR4nGNgGGjwnwDGqYkYg3EKYjP9PxpNXY3IfFwGUFcjPgNooxEfwBuXJCcA+gAAROwv0TTQEJQAAAAASUVORK5CYII="
# ///
"""Tabletop dice on the D-pad."""

import secrets
import flipctl

sides = [4, 6, 8, 10, 12, 20, 100]
index = 5
count = 1
dice = []


def rows():
    return [
        flipctl.heading("Dice Deck"),
        flipctl.rule(),
        flipctl.pair("Dice", f"{count} x D{sides[index]}"),
        flipctl.pair("Total", str(sum(dice)) if dice else "Press OK"),
        flipctl.text("  ".join(map(str, dice))),
        flipctl.text("L/R sides    Up/Down count"),
    ]


app = flipctl.Detail(rows=rows, buttons=["Close", "", "", "", "Roll"])


@app.on_key
def key(k):
    global index, count, dice
    K = flipctl.Key
    if k in (K.OK, K.RUN):
        dice = [secrets.randbelow(sides[index]) + 1 for _ in range(count)]
        return True
    if k in (K.LEFT, K.RIGHT):
        index = (index + (1 if k == K.RIGHT else -1)) % len(sides)
    elif k in (K.UP, K.DOWN):
        count = min(6, max(1, count + (1 if k == K.UP else -1)))
    else:
        return False
    dice = []
    return True


app.run()
