# /// flipctl
# name = "Blackout"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAOUlEQVR4nGNgGEjwHwmji6GzidKIzRDq2Eg2QLeREB9DMzobl5+pYyNZgNhQxbAR3U+E4pVyG0kCAOIhP8GySYPtAAAAAElFTkSuQmCC"
# ///
"""Switch off every lamp on a four-by-four board."""

import random
import flipctl


def toggle(i):
    global board
    for j in range(16):
        if abs(i // 4 - j // 4) + abs(i % 4 - j % 4) <= 1:
            board ^= 1 << j


def reset():
    global board, cursor, steps
    cursor = steps = board = 0
    while not board:
        for i in random.sample(range(16), 5):
            toggle(i)


reset()


def rows():
    def lamp(i):
        s = "+" if board & (1 << i) else "-"
        return "[" + s + "]" if cursor == i else " " + s + " "

    return (
        [flipctl.pair("Blackout", f"Moves  {steps}"), flipctl.rule()]
        + [
            flipctl.text("       " + "     ".join(lamp(4 * r + c) for c in range(4)))
            for r in range(4)
        ]
        + [
            flipctl.text(
                "OK   Toggle the cross" if board else "Solved!   OK   New puzzle"
            )
        ]
    )


app = flipctl.Detail(rows=rows, buttons=["Close", "", "", "", "New"])


@app.on_key
def key(k):
    global cursor, steps
    K = flipctl.Key
    if k == K.RUN or (k == K.OK and not board):
        reset()
    elif k == K.OK:
        toggle(cursor)
        steps += 1
    elif k in (K.UP, K.DOWN):
        cursor = (cursor + (4 if k == K.DOWN else -4)) % 16
    elif k in (K.LEFT, K.RIGHT):
        cursor = cursor // 4 * 4 + (cursor % 4 + (1 if k == K.RIGHT else -1)) % 4
    else:
        return False
    return True


app.run()
