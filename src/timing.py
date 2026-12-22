"""Clock in seconds. The three phases keep their 9:2:12 ratio at any duration."""
import math


def blink(t, length):
    phase = t * 23 / length
    if phase <= 0 or phase >= 23:
        return 0.
    if phase < 9:
        return .5 - .5 * math.cos(math.pi * phase / 9)
    if phase < 11:
        return 1.
    return .5 + .5 * math.cos(math.pi * (phase-11) / 12)


def schedule(seconds, cfg, fps=60):
    """Fit complete cycles to the cut, leaving an open gap across the seam."""
    if not cfg['auto']:
        return []
    speed = cfg['speed']
    duration = cfg['duration']/speed
    minimum = max(1, cfg['interval']-cfg['variation'])/speed
    maximum = (cfg['interval']+cfg['variation'])/speed
    count = min(math.floor(seconds/(minimum+duration)+1e-8),
                max(1, round(seconds/(duration+cfg['interval']/speed))))
    if not count:
        return []
    # Share spare time between gaps. A short clip never truncates a blink.
    gap = min(maximum, seconds/count-duration)
    spread = max(0,min(gap-minimum,maximum-gap))
    weights = [math.cos(2*math.pi*i/count) for i in range(count)]
    mean = sum(weights)/count
    gaps = [gap+.56*spread*(w-mean) for w in weights]
    t = -min(.18, max(0, gaps[0]-minimum))
    events = []
    for wait in gaps:
        t += wait
        events.append((round(t*fps)/fps, duration))
        t += duration
    return events
