# /// flipctl
# name = "Focus"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAN0lEQVR4nGNgoCL4jwOTbABVbMRpGD4bcMqhS2AznSjbKNaI7keCGolWQ7ZGQpoJGkxxyqENAABLAivV/BuqhQAAAABJRU5ErkJggg=="
# ///
"""A desk timer with pause and resume."""

from time import monotonic
import math
import flipctl

minutes = 25
remaining = minutes * 60
end = None


def left():
    return max(0, end - monotonic()) if end is not None else remaining


def rows():
    t = math.ceil(left())
    state = (
        "Done"
        if t == 0
        else "Working"
        if end
        else "Paused"
        if t < minutes * 60
        else "Ready"
    )
    return [
        flipctl.heading("Focus   /   " + state),
        flipctl.rule(),
        flipctl.pair("Remaining", f"{t // 60:02}:{t % 60:02}"),
        flipctl.gauge("Time", "", 100 - t * 100 // (minutes * 60)),
        flipctl.text("OK   Start / Pause"),
        flipctl.text("Left / Right   Set minutes"),
        flipctl.text("Up   Reset"),
    ]


app = flipctl.Detail(rows=rows, buttons=["Close", "", "", "", "Toggle"])


@app.on_key
def key(k):
    global minutes, remaining, end
    K = flipctl.Key
    if k in (K.OK, K.RUN):
        if end is not None and left() > 0:
            remaining, end = left(), None
        else:
            remaining = left() or minutes * 60
            end = monotonic() + remaining
    elif k in (K.LEFT, K.RIGHT, K.UP):
        if k == K.LEFT:
            minutes = max(1, minutes - 1)
        if k == K.RIGHT:
            minutes = min(120, minutes + 1)
        remaining, end = minutes * 60, None
    else:
        return False
    return True


app.run(every=0.5)
