"""A native, server-free GTK presentation window for the existing renderer."""
import math
import random
import signal

import cairo
import cv2
import gi
import numpy as np

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_foreign('cairo')
from gi.repository import Gdk, Gtk

from .ascii_art import SETTINGS, adjust, atlas, raster
from .assembly import Assembly, FlowAssembly, LENGTH, accelerator
from .video import VIDEO, Clip, Playback
from .opening import DISSOLVE, reveal, title_origins
from .timing import blink
from .gaze import gaze_table
from .motion import Motion, DIRECTIONS
from .petals import Petals, texture, TILE, fade
from .sakura import Sakura, curved_texture
from .botanical import draw_corners, frame_ink, sprays


class InkRenderer:
    """Shared atlas, cell blitter, introduction and monochrome compositing."""
    video = False
    aspect = 16/9

    def setup(self,cfg,first):
        cv2.setNumThreads(min(4,cv2.getNumberOfCPUs()))
        self.cfg = cfg
        self.petals = (Sakura if self.video else Petals)(cfg['petals'])
        self.show_petals = cfg['petals']['enabled']
        self.cols = cfg['columns']
        self.first = first
        self.blit = accelerator()
        self.pitch = None

    def prepare(self, width):
        q = self.cfg['quality']
        pitch = min(q, max(4,round(width/self.cols)))
        if self.pitch == pitch:
            return
        original = atlas(q,self.cfg['size'])[0]
        height = round(pitch*1.75)
        self.tiles = np.array([cv2.resize(tile,(pitch,height),interpolation=cv2.INTER_AREA)
                               for tile in original])
        if self.video:
            self.assembly = FlowAssembly(self.first,self.tiles,title_origins(self.aspect))
            peak = self.tiles.mean(axis=(1,2)).max()
            k = np.clip((np.arange(256)/peak-.51)/.49,0,1)
            self.knee = np.rint(126*k*k*(3-2*k)).astype('uint8')
        else:
            self.assembly = Assembly(self.first,self.tiles)
            self.lit_tiles = np.concatenate([cv2.convertScaleAbs(self.tiles.reshape(-1,pitch),
                            alpha=1+i*.01).reshape(self.tiles.shape) for i in range(-2,3)])
        self.pitch = pitch
        self.last = None

    def rasterize(self,ink,tiles):
        if self.blit:
            rows,cols = ink.shape
            _,th,tw = tiles.shape
            image = np.empty((rows*th,cols*tw),'uint8')
            self.blit.grid_ink(rows,cols,tw,th,tiles,ink.astype('uint16',copy=False),image)
        else:
            image = raster(ink,tiles)
        return image

    def finish(self,image):
        if self.cfg['glow']:
            sigma = max(1,image.shape[1]/850)
            if sigma >= 2:
                # Only the diffuse halo is low-frequency. Keep every glyph at full pitch.
                small = cv2.resize(image,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
                halo = cv2.GaussianBlur(small,(0,0),math.sqrt(sigma*sigma-1)/2)
                blur = cv2.resize(halo,image.shape[::-1])
            else:
                blur = cv2.GaussianBlur(image,(0,0),sigma)
            image = cv2.addWeighted(image,1,blur,self.cfg['glow'],0)
        self.image = image
        return image

class Player(InkRenderer):
    """Same calibrated pose cache as Canvas and assembly renderer as Movie."""
    def __init__(self, poses, cfg):
        self.cols = cfg['columns']
        self.poses = np.frombuffer(poses(self.cols),np.uint8).reshape(49,-1,self.cols)
        self.motion = Motion(cfg)
        self.gaze = gaze_table(self.cols)
        self.shades = adjust(np.arange(256),cfg)
        self.setup(cfg,self.shades[self.poses[0]])
        self.phase = np.random.default_rng(127).random(self.poses[0].shape,dtype='f')
        self.restart(cfg['intro'])

    def interval(self):
        return self.cfg['interval']+self.cfg['variation']*random.uniform(-1,1)

    def restart(self, assemble=True):
        self.motion.restart()
        self.lead = LENGTH if assemble else 0
        self.time = 0.
        self.start = -math.inf
        self.next = self.lead+self.interval()
        self.paused = False
        self.last = None

    def trigger(self):
        if self.time < self.start+self.cfg['duration']:
            return
        self.time = max(self.time,self.lead)
        self.start = self.time
        self.next = self.start+self.cfg['duration']+self.interval()
        self.paused = False

    def update(self, elapsed):
        if not self.paused:
            dt = elapsed*self.cfg['speed']
            self.time += dt
            self.motion.update(self.time-self.lead,min(dt,max(0,self.time-self.lead)))
            if self.cfg['auto'] and self.time >= self.next:
                self.trigger()

    def frame(self, width):
        self.prepare(width)
        f = 48*blink(self.time-self.start,self.cfg['duration'])
        intro = self.time < self.lead
        shimmer = self.cfg['liveShimmer'] or self.cfg['shimmer']
        look = self.motion.look
        if not intro and not shimmer and f == self.last and look == self.last_look:
            return self.image
        self.last_look = look
        self.last = None if intro else f
        if intro:
            image = self.assembly.render(self.time,self.blit)
        else:
            i = int(f)
            levels = self.poses[i]
            if f > i:
                levels = cv2.addWeighted(levels,1-(f-i),self.poses[i+1],f-i,0)
            ink = self.shades[self.gaze.apply(levels,f,look)]
            if shimmer:
                strength = 1.7*min(1,self.time-self.lead)
                bins = np.rint(2+strength*np.sin(math.tau*self.phase+self.time*1.58))
                ink = ink+bins.astype('uint16')*256
            tiles = self.lit_tiles if shimmer else self.tiles
            image = self.rasterize(ink,tiles)
        return self.finish(image)

    @property
    def view(self):
        return self.motion.view

    def zoom(self):
        return self.cfg['zoom']*self.motion.view[3]


class VideoPlayer(InkRenderer, Playback):
    video = True
    view = (0.,0.,0.,1.)
    presets = ('pure','sakura','signature')
    ending_duration = 3.8

    def __init__(self,cfg,path=VIDEO):
        settings = cfg['video']
        cfg = dict(cfg,columns=settings['columns'],zoom=1.)
        self.fitted_source = None
        self.bindi_key = None
        self.preset = settings['preset']
        if self.preset not in self.presets:
            raise ValueError('Choose pure, sakura or signature in video.preset.')
        self.ornaments = settings['ornaments'] and self.preset=='signature'
        self.bindi = settings['bindi']
        self.shimmer = settings['shimmer']
        sprays()
        clip = Clip(path,cfg)
        self.aspect = clip.aspect
        self.setup(cfg,clip.frames[0])
        Playback.__init__(self,clip,settings)

    def restart(self):
        super().restart()
        self.ending = self.dispersal = None
        self.corner_layers = []
        self.late_ticks = 0
        self.reduce_until = 0.

    def update(self,elapsed):
        # After repeated missed refreshes, let the decorative layer reuse its
        # last drawing briefly. The video clock always receives the full delta.
        if 0<elapsed<.15 and not self.paused:
            late = elapsed*self.cfg['fps']>1.45
            self.late_ticks = min(8,max(0,self.late_ticks+(2 if late else -1)))
            if self.late_ticks>=5:
                self.reduce_until = self.time+1.5
        if self.ending is None:
            super().update(elapsed)
        elif not self.paused:
            self.ending += elapsed
            self.time += elapsed

    def control(self,key):
        if key in ('1','2','3'):
            self.preset = self.presets[int(key)-1]
            self.ornaments = self.preset=='signature'
            self.last = None
        elif key=='o' and self.preset!='pure':
            self.ornaments = not self.ornaments
        elif key=='v':
            self.bindi = not self.bindi
        elif key=='s':
            self.shimmer = not self.shimmer
        elif key=='e' and self.time>=self.lead and self.ending is None:
            # Freeze the exact visible pose. No cut to frame zero on the way out.
            self.ending = 0.
            self.last = None
            self.paused = False
        elif self.ending is not None:
            if key=='space':
                self.ending = self.dispersal = None
                self.video_paused = self.paused = False
                self.last = None
        else:
            super().control(key)

    def zoom(self):
        return 1.

    def paint_ornaments(self,ctx,width,height):
        elapsed = self.time-self.lead
        if not self.ornaments or elapsed<=0 or self.preset=='pure':
            return
        # Reverse the growth curves only during an explicitly requested ending.
        if self.ending is not None:
            elapsed = min(elapsed-self.ending,5.)*(1-fade(self.ending/3.5))
        draw_corners(ctx,width,height,elapsed,self.shimmer,self.corner_layers,
                     limited=self.time<self.reduce_until)

    def sprites(self,width,height):
        if self.preset=='pure' or not self.show_petals or self.time<=self.lead:
            return []
        gain = 1 if self.ending is None else 1-fade(self.ending/2.45)
        if gain<=0:
            return []
        batch = list(self.petals.visible(self.time,width,height,self.lead+1.15,aspect=self.aspect))
        if self.ornaments:
            scale = min(width/1000,height/550)
            # Clear the two arms of each spray, including foreground defocus.
            for i,(*sprite,alpha) in enumerate(batch):
                x,y,r = sprite[2]/scale,sprite[3]/scale,sprite[4]*.54/scale
                clearance = min(min(max(u-191,v-51),max(u-64,v-106))
                                for u,v in ((x,y),((width-sprite[2])/scale,(height-sprite[3])/scale)))
                batch[i] = (*sprite,alpha*fade((clearance-r)/28))
        mark = self.clip.bindis[self.clip.index(self.position)]
        if mark is not None:
            fit = min(width,height*self.aspect)
            scale = fit/self.clip.width
            mx = (width-fit)/2+(mark.x+mark.mask.shape[1]/2)*scale
            my = (height-fit/self.aspect)/2+(mark.y+mark.mask.shape[0]/2)*scale
            for i,(*sprite,alpha) in enumerate(batch):
                gap = math.hypot(sprite[2]-mx,sprite[3]-my)-.54*sprite[4]
                batch[i] = (*sprite,alpha*fade((gap-.022*fit)/(.034*fit)))
        if gain<1:
            batch = [(*sprite[:-1],sprite[-1]*gain) for sprite in batch]
        return batch

    def finish(self,image):
        if self.preset!='pure' and self.cfg['glow']:
            # Measure ink per cell so isolated white punctuation in shadows
            # cannot trigger bloom. Blur only the contribution above the knee.
            h,w = image.shape
            rows,cols = self.first.shape
            ink = cv2.resize(image,(cols,rows),interpolation=cv2.INTER_AREA)
            highlights = cv2.LUT(ink,self.knee)
            halo = cv2.GaussianBlur(highlights,(7,5),1.02,sigmaY=.68)
            image = cv2.addWeighted(image,1,cv2.resize(halo,(w,h)),self.cfg['glow'],0)
        self.image = image
        return image

    def paint_bindi(self,ctx,left,top):
        if self.preset=='pure' or not self.bindi:
            return
        gain = fade((self.time-self.lead+.36)/.36)
        if self.ending is not None:
            gain *= 1-fade(self.ending/.28)
        if gain<=0:
            return
        index = self.clip.index(self.position)
        mark = self.clip.bindis[index]
        if mark is None:
            return
        key = (index,self.fitted_size,self.pitch)
        if self.bindi_key!=key:
            x,y,pixels = mark.patch(self.fitted_size,(self.clip.width,self.clip.height),
                                    self.first.shape,self.tiles)
            h,w = pixels.shape[:2]
            self.bindi_patch = x,y,cairo.ImageSurface.create_for_data(
                pixels,cairo.FORMAT_ARGB32,w,h)
            self.bindi_key = key
        x,y,patch = self.bindi_patch
        ctx.save()
        ctx.translate(left+x,top+y)
        ctx.rectangle(0,0,patch.get_width(),patch.get_height())
        ctx.clip()
        ctx.set_source_surface(patch,0,0)
        ctx.paint_with_alpha(gain)
        ctx.restore()

    def fitted_mask(self,fit,viewport=None):
        # Each 24 Hz frame is drawn two or three times as the petals drift.
        # Fit the monochrome ink once per source frame at device resolution.
        source = self.frame(fit)
        size = (max(1,round(fit)),max(1,round(fit/self.aspect)))
        shade = 0.
        if viewport and self.ornaments and self.preset!='pure':
            shade = fade((self.time-self.lead)/2)
        key = size,viewport,shade
        if self.fitted_source is source and self.mask_key==key:
            return self.mask
        w,h = size
        interpolation = cv2.INTER_AREA if w<source.shape[1] else cv2.INTER_LINEAR
        pixels = cv2.resize(source,size,interpolation=interpolation)
        if shade:
            frame_ink(pixels,viewport,shade)
        self.mask_key = key
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8,w)
        if stride!=w:
            pixels = np.pad(pixels,((0,0),(0,stride-w)))
        self.mask = cairo.ImageSurface.create_for_data(pixels,cairo.FORMAT_A8,w,h,stride)
        self.fitted_size,self.fitted_source = size,source
        return self.mask

    def frame(self,width):
        self.prepare(width)
        if self.ending is not None:
            if self.ending >= self.ending_duration:
                if self.last != -1:
                    self.image = np.zeros((self.first.shape[0]*self.tiles.shape[1],
                                           self.cols*self.pitch),'uint8')
                    self.last = -1
                return self.image
            if self.dispersal is None or self.dispersal.glyphs is not self.tiles:
                levels = self.clip.frames[self.clip.index(self.position)]
                self.dispersal = FlowAssembly(levels,self.tiles)
            image = self.dispersal.render(LENGTH*(1-self.ending/self.ending_duration),self.blit)
        elif self.time < self.lead:
            self.last = None
            t = self.time-self.assembly_start
            phase = t/(self.lead-self.assembly_start) if t>=0 else t*.25
            image = self.assembly.render(LENGTH*phase,self.blit)
        else:
            index = self.clip.index(self.position)
            if self.last == index:
                return self.image
            self.last = index
            image = self.rasterize(self.clip.frames[index],self.tiles)
        return self.finish(image)


class Desktop(Gtk.Window):
    def __init__(self, args, player):
        super().__init__(title='ARITRI.eye')
        self.player = player
        make_texture = curved_texture if player.video else texture
        self.textures = {i: cairo.ImageSurface.create_for_data(
            make_texture(i),cairo.FORMAT_ARGB32,TILE,TILE) for i in range(18)}
        self.set_default_size(args.width,args.height)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(True)
        self.set_decorated(not args.borderless)
        self.above = args.always_on_top
        self.set_keep_above(self.above)
        self.is_full = False
        self.last_tick = None
        self.held = set()
        self.due = 0
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect('button-press-event',self.pointer)
        self.area.connect('draw',self.paint)
        self.area.add_tick_callback(self.tick)
        self.add(self.area)
        self.connect('destroy',lambda *_:Gtk.main_quit())
        self.connect('window-state-event',self.state_changed)
        self.connect('key-press-event',self.key)
        self.connect('key-release-event',lambda _,e:self.held.discard(e.keyval))
        self.connect('focus-out-event',lambda *_:self.held.clear())
        self.show_all()
        if args.fullscreen:
            self.fullscreen()

    def tick(self, area, clock):
        now = clock.get_frame_time()/1e6
        if self.player.paused or now < self.due-.001:
            return True
        period = 1/self.player.cfg['fps']
        self.due = (now if now>=self.due+period else self.due)+period
        if self.last_tick is not None:
            elapsed = max(0,now-self.last_tick)
            self.player.update(elapsed if self.player.video else min(.1,elapsed))
        self.last_tick = now
        area.queue_draw()
        return True

    def petals(self, ctx, sprites, behind, width, height):
        dx,dy,angle,scale = self.player.view
        unit = min(width,height*self.player.aspect)/1920
        for layer,index,x,y,side,turn,face,shear,alpha in sprites:
            if (layer<0) != behind or side<=0:
                continue
            ctx.save()
            depth = (.38,.86,1.18)[layer+1]
            ctx.translate(width/2+dx*depth*unit,height/2+dy*depth*unit)
            ctx.rotate(angle*depth)
            mag = 1+(scale-1)*depth
            ctx.scale(mag,mag)
            ctx.translate(x-width/2,y-height/2)
            ctx.rotate(turn)
            ctx.scale(side/TILE,side/TILE)
            ctx.transform(cairo.Matrix(face,0,shear,1,0,0))
            ctx.set_source_surface(self.textures[index],-TILE/2,-TILE/2)
            ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
            # Clip to a screen-aligned box. The transparent texture corners
            # need no antialiased, rotating polygon mask of their own.
            px,py = ctx.user_to_device(0,0)
            radius = math.ceil(.78*side*mag)+1
            ctx.identity_matrix()
            ctx.rectangle(round(px)-radius,round(py)-radius,2*radius,2*radius)
            ctx.clip()
            ctx.paint_with_alpha(alpha)
            ctx.restore()

    def paint(self, area, ctx):
        width,height = area.get_allocated_width(),area.get_allocated_height()
        ctx.set_source_rgb(0,0,0)
        ctx.paint()
        if self.player.video:
            self.player.paint_ornaments(ctx,width,height)
            sprites = self.player.sprites(width,height)
        else:
            sprites = list(self.player.petals.visible(self.player.time,width,height,
                           self.player.lead,self.player.zoom())) if self.player.show_petals else []
        self.petals(ctx,sprites,True,width,height)
        if self.player.video:
            p = self.player
            fit = min(width,height*p.aspect)
            if p.time>=DISSOLVE:
                mask = p.fitted_mask(fit,(width,height))
                left,top = (width-mask.get_width())//2,(height-mask.get_height())//2
                ctx.set_source_rgb(1,1,1)
                ctx.mask_surface(mask,left,top)
                p.paint_bindi(ctx,left,top)
        else:
            self.paint_photo(ctx,width,height)
        self.petals(ctx,sprites,False,width,height)
        if self.player.video and self.player.time<self.player.assembly_start:
            ctx.save()
            ctx.translate((width-fit)/2,(height-fit/self.player.aspect)/2)
            reveal(ctx,self.player.time,fit,fit/self.player.aspect)
            ctx.restore()
        return True

    def paint_photo(self,ctx,width,height):
        ctx.save()
        fit = min(width,height*self.player.aspect)
        pixels = self.player.frame(fit)
        h,w = pixels.shape
        # Low-pass only when shrinking the atlas. Keep this independent of
        # the moving zoom to avoid thin glyph strokes pulsing as it changes.
        ratio = w/(fit*self.player.cfg['zoom'])
        if ratio > 1.08:
            pixels = cv2.GaussianBlur(pixels,(0,0),min(2,.38*ratio))
        target = fit*self.player.zoom()
        dx,dy,angle,_ = self.player.view
        cx,cy = width/2+dx*fit/1920,height/2+dy*fit/1920
        # Rotate the 8-bit ink mask once, in parallel, before alpha compositing.
        # Pixel centres in OpenCV are integer coordinates, unlike Cairo's.
        if angle or dx or dy:
            c,s = math.cos(angle),math.sin(angle)
            sx,sy = target/w,target/self.player.aspect/h
            matrix = np.array([[c*sx,-s*sy],[s*sx,c*sy]])
            offset = (cx-.5,cy-.5)-matrix@[(w-1)/2,(h-1)/2]
            pixels = cv2.warpAffine(pixels,np.column_stack((matrix,offset)),(width,height),
                                    flags=cv2.INTER_LINEAR)
            h,w = pixels.shape
        else:
            ctx.translate(cx-target/2,cy-target/self.player.aspect/2)
            ctx.scale(target/w,target/self.player.aspect/h)
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8,w)
        if stride!=w:
            pixels = np.pad(pixels,((0,0),(0,stride-w)))
        surface = cairo.ImageSurface.create_for_data(pixels,cairo.FORMAT_A8,w,h,stride)
        ctx.set_source_rgb(1,1,1)
        ctx.mask_surface(surface,0,0)
        ctx.restore()

    def state_changed(self, widget, event):
        self.is_full = bool(event.new_window_state & Gdk.WindowState.FULLSCREEN)

    def pointer(self, area, event):
        if self.is_full or event.button != 1:
            return False
        w,h = self.get_size()
        side = 'WEST' if event.x < 9 else 'EAST' if event.x >= w-9 else ''
        vertical = 'NORTH' if event.y < 9 else 'SOUTH' if event.y >= h-9 else ''
        edge = '_'.join(filter(None,(vertical,side)))
        args = (event.button, int(event.x_root), int(event.y_root), event.time)
        if edge:
            self.begin_resize_drag(getattr(Gdk.WindowEdge,edge),*args)
        else:
            self.begin_move_drag(*args)
        return True

    def key(self, widget, event):
        if event.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        key = (Gdk.keyval_name(event.keyval) or '').lower()
        if key == 'q':
            self.destroy()
        elif self.player.video and key in ('space','l','left','right','1','2','3','o','v','s','e'):
            if event.keyval not in self.held:
                self.held.add(event.keyval)
                self.player.control(key)
                self.area.queue_draw()
        elif not self.player.video and (key in ('m','g') or key in DIRECTIONS):
            if event.keyval not in self.held:
                self.player.motion.key(key,self.player.time-self.player.lead)
                self.held.add(event.keyval)
        elif key == 'c' and not (self.player.video and self.player.preset=='pure'):
            self.player.show_petals = not self.player.show_petals
            self.area.queue_draw()
        elif key == 't':
            self.above = not self.above
            self.set_keep_above(self.above)
        elif key == 'b':
            self.set_decorated(not self.get_decorated())
        elif key == 'f':
            self.unfullscreen() if self.is_full else self.fullscreen()
        elif key == 'escape':
            self.unfullscreen()
        elif key in ('r','p','space'):
            self.last_tick = None
            self.due = 0
            if key == 'r':
                self.player.restart()
            elif key == 'p':
                self.player.paused = not self.player.paused
            else:
                self.player.trigger()
            self.area.queue_draw()
        else:
            return False
        return True


def run(args, poses):
    if not Gtk.init_check()[0]:
        raise SystemExit('No graphical display. Run from the terminal inside your desktop session.')
    signal.signal(signal.SIGINT,signal.SIG_DFL)
    # A separately supplied clean master keeps the original composition intact.
    clean = VIDEO.with_name('eye-clean.mp4')
    source = clean if clean.is_file() else VIDEO
    if not args.photo and source.is_file():
        video = SETTINGS['video'].copy()
        if args.presentation is not None:
            video['preset'] = args.presentation
        if args.speed is not None:
            video['speed'] = args.speed
        if args.columns is not None:
            video['columns'] = args.columns
        if not 100 <= video['columns'] <= 600:
            raise SystemExit('Choose 100 to 600 columns.')
        try:
            player = VideoPlayer(dict(SETTINGS,video=video),source)
        except (ValueError,cv2.error) as exc:
            raise SystemExit(str(exc)) from exc
        clip = player.clip
        print(f'ARITRI.eye · {source.name} · {clip.width}×{clip.height} · {len(clip.frames)} frames '
              f'· {clip.fps:g} FPS · {player.speed:g}× · {player.cols} columns',flush=True)
    else:
        if not args.photo:
            print('assets/eye.mp4 missing. Starting the photo portrait.',flush=True)
        player = Player(poses,SETTINGS)
    window = Desktop(args,player)
    Gtk.main()
