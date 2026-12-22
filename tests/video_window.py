"""Exercise the actual GTK player and measure source-frame delivery without saving frames."""
from time import monotonic
from types import SimpleNamespace

import cairo
import numpy as np
from gi.repository import GLib

from src.desktop import Desktop, Gdk, Gtk, SETTINGS, VideoPlayer


def key(name):
    event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    event.window = win.get_window()
    event.keyval = Gdk.keyval_from_name(name)
    event.state = 0
    assert win.emit('key-press-event', event), name
    event.type = Gdk.EventType.KEY_RELEASE
    win.emit('key-release-event',event)


def colored(exclude_bindi=False):
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24,*win.get_size())
    win.area.draw(cairo.Context(surface))
    rgb = np.frombuffer(surface.get_data(),np.uint8).reshape(-1,4)[:,:3]
    if exclude_bindi:
        h,w = surface.get_height(),surface.get_width()
        rgb = rgb.reshape(h,w,3).copy()
        rgb[int(.15*h):int(.42*h),int(.40*w):int(.6*w)] = 0
        rgb = rgb.reshape(-1,3)
    mask = rgb[:,2]!=rgb[:,0]
    return np.count_nonzero(mask)


def exercise():
    yield .4
    assert win.above and not win.get_decorated()
    assert win.get_title() == 'ARITRI.eye'
    assert win.get_window().get_state() & Gdk.WindowState.ABOVE
    yield 3.1
    assert player.position==0 and colored()==0
    yield 4.65
    assert player.position==0 and player.last is None
    yield player.lead+.05
    intro=[w for t,i,w in draws if t<player.lead]
    print('Intro draws/s',round((len(intro)-1)/(intro[-1]-intro[0]),2))
    assert player.last is not None
    yield player.lead+player.clip.duration+.25
    sample = [(t,i,w) for t,i,w in draws if player.lead<=t<player.lead+player.clip.duration]
    indexes = {i for _,i,_ in sample}
    print('Displays/s',round((len(sample)-1)/(sample[-1][2]-sample[0][2]),2),
          'unique source frames',len(indexes),'missing',sorted(set(range(240))-indexes))
    assert all(player.clip.index(t-player.lead)==i for t,i,_ in sample)
    assert len(indexes)==240 and player.last<10
    print('Loop OK. Playback duration between frame zero draws',
          next(w for t,i,w in draws if t>=player.lead+player.clip.duration and i==0)-sample[0][2])
    key('space')
    at = player.position
    assert player.video_paused
    yield player.time+.32
    assert at==player.position and colored()>0
    key('c')
    assert player.ornaments and colored(exclude_bindi=True)>0
    key('s')
    assert not player.shimmer
    key('s')
    key('o')
    assert not player.ornaments and player.shimmer
    assert colored()>0 and colored(exclude_bindi=True)==0
    key('v')
    assert not player.bindi and colored()==0
    key('v')
    key('o')
    key('c')
    key('Right')
    assert abs(player.position-at-1)<1e-6
    key('Left')
    assert abs(player.position-at)<1e-6
    key('l')
    assert not player.loop
    key('space')
    key('t')
    key('b')
    yield player.time+.4
    assert not win.above and win.get_decorated()
    win.resize(880,630)
    yield player.time+.5
    assert tuple(win.get_size())==(880,630)
    key('f')
    yield player.time+.8
    assert win.is_full
    print('Fullscreen',tuple(win.get_size()))
    start=player.time
    yield start+2
    full = [(i,w) for t,i,w in draws if t>=start]
    print('Fullscreen draws/s',round((len(full)-1)/(full[-1][1]-full[0][1]),2))
    assert all(b[0]-a[0] in (0,1) for a,b in zip(full,full[1:]))
    key('Escape')
    yield player.time+.6
    assert not win.is_full
    for _ in range(10):
        key('Right')
    yield player.time+.2
    assert player.last==239 and player.position==player.clip.duration
    key('l')
    yield player.time+.18
    assert player.last<8
    key('1')
    assert player.preset=='pure' and colored()==0
    key('2')
    assert player.preset=='sakura' and colored()>0
    key('3')
    assert player.preset=='signature'
    start=player.time
    yield start+3.7
    assert colored()>0 and player.ending is None
    settled=[w for t,i,w in draws if t>=start]
    print('Signature draws/s',round((len(settled)-1)/(settled[-1]-settled[0]),2))
    key('e')
    frozen=player.position
    yield player.time+4
    assert player.position==frozen and player.last==-1 and colored()==0
    yield player.time+4.2
    assert player.position==frozen
    print('Preset, ornament and ending checks passed')
    key('space')
    assert player.ending is None
    key('p')
    assert player.paused
    key('r')
    assert not player.paused and player.position==player.time==0
    assert player.frame(980).max()==0
    print('Video controls, pause, petals, restart, resize and window checks passed')
    key('q')


if __name__=='__main__':
    player=VideoPlayer(SETTINGS)
    draws=[]
    win=Desktop(SimpleNamespace(width=1000,height=550,borderless=True,
                                always_on_top=True,fullscreen=False),player)
    win.area.disconnect_by_func(win.paint)

    def record(area,ctx):
        win.paint(area,ctx)
        draws.append((player.time,player.last,monotonic()))
        return True

    win.area.connect('draw',record)
    steps=exercise()
    due=next(steps)
    passed=False

    def advance():
        global due,passed
        try:
            if player.time>=due:
                due=next(steps)
        except StopIteration:
            passed=True
            return False
        except Exception:
            win.destroy()
            raise
        return True

    GLib.timeout_add(10,advance)
    Gtk.main()
    assert passed
