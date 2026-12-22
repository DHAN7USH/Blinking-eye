"""Exercise just the ARITRI.eye window on a graphical Linux session."""
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

import cairo
import subprocess
from main import poses, SETTINGS
from src.desktop import Gtk, Gdk, Player, Desktop
from gi.repository import GLib

folder = Path('tests/sakura')
folder.mkdir(exist_ok=True)
checks = []
times = []
shots = {}


def snapshot(name):
    w,h = win.area.get_allocated_width(),win.area.get_allocated_height()
    surface=cairo.ImageSurface(cairo.FORMAT_RGB24,w,h)
    win.area.draw(cairo.Context(surface))
    shots[name] = surface


def press(key):
    event=Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.keyval=Gdk.keyval_from_name(key)
    event.window=win.get_window()
    event.state=0
    check('key '+key,win.emit('key-press-event',event))


def check(label, success):
    print(label, 'OK' if success else 'FAILED',flush=True)
    checks.append(bool(success))


def after(ms,func):
    def call():
        try:
            func()
        except Exception:
            checks.append(False)
            raise
        return False
    GLib.timeout_add(ms,call)


def state(label,decorated,above,full):
    flags=win.get_window().get_state()
    actual_above=bool(flags & Gdk.WindowState.ABOVE)
    if hasattr(win.get_window(),'get_xid'):
        prop=subprocess.check_output(['xprop','-id',str(win.get_window().get_xid()),'_NET_WM_STATE'],text=True)
        print(prop.strip())
        actual_above='_NET_WM_STATE_ABOVE' in prop
    print(label,win.get_size(),win.get_position(),flags,flush=True)
    check(label,win.get_decorated()==decorated and actual_above==above
          and win.is_full==full)


def drawn(*_):
    times.append((monotonic(),player.time))


def fps():
    for start,end in [(0,5.5),(2.5,4),(4,5.5),(6,8.2)]:
        samples=[t for t,p in times if start<=p<end]
        if len(samples)>1:
            print('draw rate',start,end,round((len(samples)-1)/(samples[-1]-samples[0]),1))


if __name__=='__main__':
    player=Player(poses,SETTINGS)
    win=Desktop(SimpleNamespace(width=1000,height=550,borderless=False,always_on_top=False,fullscreen=False),player)
    win.area.connect('draw',drawn)
    win.area.disconnect_by_func(win.paint)
    win.area.connect('draw',win.paint)
    after(250,lambda:state('initial',True,False,False))
    after(350,lambda:check('initial dimensions',tuple(win.get_size())==(1000,550)))
    after(450,lambda:press('r'))
    after(500,lambda:check('restart',player.time<.14))
    after(1750,lambda:snapshot('native-emerge'))
    after(3650,lambda:snapshot('native-build'))
    after(5050,lambda:snapshot('native-resolve'))
    after(6300,lambda:snapshot('native-open'))
    after(6450,lambda:press('space'))
    after(7450,lambda:check('closed',player.last==48))
    after(7460,lambda:snapshot('native-blink'))
    after(8900,lambda:check('reopened',player.last==0))
    after(8950,lambda:press('p'))
    after(8990,lambda:press('c'))
    after(9000,lambda:check('petals hidden',not player.show_petals))
    after(9010,lambda:snapshot('native-off'))
    after(9050,lambda:check('paused',player.paused))
    after(9060,lambda:press('c'))
    after(9070,lambda:check('petals visible',player.show_petals))
    after(9080,lambda:snapshot('native-on'))
    after(9150,lambda:press('p'))
    after(9250,lambda:check('resume',not player.paused))
    after(9300,lambda:press('t'))
    after(9800,lambda:state('T',True,True,False))
    after(9900,lambda:press('b'))
    after(10400,lambda:state('B',False,True,False))
    after(10450,lambda:win.resize(820,615))
    after(10900,lambda:check('resize',tuple(win.get_size())==(820,615)))
    after(10950,lambda:snapshot('native-resize'))
    after(11100,lambda:press('f'))
    after(11900,lambda:state('F',False,True,True))
    after(12000,lambda:press('Escape'))
    after(12800,lambda:state('Escape',False,True,False))
    after(12900,lambda:press('b'))
    after(13200,lambda:press('t'))
    after(13800,lambda:state('restored',True,False,False))
    after(13900,lambda:press('q'))
    after(16000,lambda:win.destroy())
    Gtk.main()
    fps()
    for name,surface in shots.items():
        surface.write_to_png(str(folder/(name+'.png')))
    assert all(checks) and len(checks)>=20
