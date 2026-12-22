"""Run only the native live player. Collect individual stills and draw timings."""
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

import cairo

from main import poses, SETTINGS
from src.desktop import Gtk, Gdk, Player, Desktop
from gi.repository import GLib

folder = Path('tests/living')
folder.mkdir(exist_ok=True)
times, shots = {}, {}
checks = []


def press(key):
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.keyval = Gdk.keyval_from_name(key)
    event.window = win.get_window()
    event.state = 0
    checks.append(win.emit('key-press-event',event))
    event.type = Gdk.EventType.KEY_RELEASE
    win.emit('key-release-event',event)


def snapshot(name):
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24,*win.get_size())
    win.area.draw(cairo.Context(surface))
    shots[name] = surface
    print(name,round(player.time,3),player.motion.look,player.last,win.get_size(),flush=True)


def exercise():
    yield 3
    snapshot('assemble')
    yield 5.65
    snapshot('original')
    yield 8.34
    snapshot('turn')
    yield 9.1
    snapshot('right')
    yield player.next+.45
    snapshot('half')
    yield player.start+1
    snapshot('closed')
    checks.append(player.last == 48)
    yield player.start+2.4
    snapshot('reopen')
    yield 16.15
    snapshot('returned')
    player.cfg['auto'] = False
    press('m')
    press('g')
    press('c')
    press('Left')
    yield 16.95
    snapshot('left')
    checks.append(player.motion.look[0] < -20)
    yield 18.46
    snapshot('rest')
    checks.append(player.motion.look==(0,0) and player.motion.view==(0,0,0,1))
    press('Down')
    yield 19.15
    snapshot('down')
    press('Up')
    yield 20
    snapshot('up')
    press('Right')
    press('f')
    yield 20.95
    checks.append(win.is_full and player.motion.look[0]>20)
    snapshot('full')
    press('m')
    press('g')
    press('c')
    yield 24.2
    snapshot('full-motion')
    press('Escape')
    yield 25.15
    checks.append(not win.is_full and player.motion.camera and player.motion.auto)
    press('p')
    checks.append(player.paused)
    press('r')
    checks.append(player.time==0 and not player.paused)
    press('q')


if __name__ == '__main__':
    player = Player(poses,SETTINGS.copy())
    win = Desktop(SimpleNamespace(width=1000,height=550,borderless=True,
                                  always_on_top=True,fullscreen=False),player)
    win.area.disconnect_by_func(win.paint)
    win.area.connect('draw',lambda *_:times.setdefault(player.time,monotonic()) and False)
    win.area.connect('draw',win.paint)
    steps = exercise()
    due = next(steps)

    def advance():
        global due
        if player.time>=due:
            try:
                due = next(steps)
            except StopIteration:
                return False
        return True

    GLib.timeout_add(8,advance)
    Gtk.main()
    for name,surface in shots.items():
        surface.write_to_png(str(folder/(name+'.png')))
    for a,b in [(0,5.5),(5.5,16),(16,19.9),(21.25,24.15)]:
        samples = [v for t,v in times.items() if a<=t<b]
        print(a,b,'fps',round((len(samples)-1)/(samples[-1]-samples[0]),2))
    print('Checks',checks)
    assert all(checks) and len(shots)==14
