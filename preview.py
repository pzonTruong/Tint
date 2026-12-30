"""Scaled illustrations of Arch-Btw and the Sunrise greeter."""
import math
from gi.repository import Gdk, Pango, PangoCairo
from integrations import arch_btw as arch
import components as parts


WIDTH = 600
HEIGHT = WIDTH * 9 / 16


def viewport(width, height):
    zoom = min(width / WIDTH, height / HEIGHT)
    return (width - WIDTH * zoom) / 2, (height - HEIGHT * zoom) / 2, zoom


def paint_live(ctx,frame,width,height,draft):
    """Exclude Tint to prevent recursive screen capture. Draft keeps real client pixels."""
    pix,mask,windows = frame
    ctx.save()
    x,y,w,h = mask
    # Four disjoint rectangles exclude the editor even when it spans outputs.
    ctx.rectangle(0,0,width,height)
    ctx.clip()
    for a,b,c,d in [(0,0,width,y*height),(0,(y+h)*height,width,(1-y-h)*height),
                    (0,y*height,x*width,h*height),((x+w)*width,y*height,(1-x-w)*width,h*height)]:
        if c>0 and d>0:
            ctx.rectangle(a,b,c,d)
    ctx.clip()
    if draft:
        for a,b,c,d in windows:
            ctx.rectangle(a*width,b*height,c*width,d*height)
        ctx.clip()
    ctx.scale(width/pix.get_width(),height/pix.get_height())
    Gdk.cairo_set_source_pixbuf(ctx,pix,0,0)
    ctx.paint()
    ctx.restore()


def draw(area, ctx, width, height, win):
    if width <= 0 or height <= 0:
        return
    frame = win.stream.frame if win.live.get_active() and not win.on_login() else None
    screen_height = WIDTH*frame[0].get_height()/frame[0].get_width() if frame else HEIGHT
    zoom = min(width/WIDTH,height/screen_height)
    x,y = (width-WIDTH*zoom)/2,(height-screen_height*zoom)/2
    ctx.save()
    try:
        ctx.translate(x, y)
        ctx.scale(zoom, zoom)
        ctx.rectangle(0, 0, WIDTH, screen_height)
        ctx.clip()
        scene(ctx, win,frame,screen_height)
    finally:
        ctx.restore()


def taskbar(area,ctx,width,height,win):
    if width<=0 or height<=0:
        return
    ctx.save()
    try:
        zoom = width/WIDTH
        ctx.scale(zoom,zoom)
        scene(ctx,win,None,height/zoom,bar_only=True)
    finally:
        ctx.restore()


def scene(ctx, win,frame,screen_height,bar_only=False):
    if not hasattr(win,'pix'):
        return
    pix = (win.greeter.image if win.view.get_selected()==1 else None) or win.pix
    scale = max(WIDTH/pix.get_width(), screen_height/pix.get_height())
    ctx.save()
    ctx.translate((WIDTH-scale*pix.get_width())/2,(screen_height-scale*pix.get_height())/2)
    ctx.scale(scale,scale)
    Gdk.cairo_set_source_pixbuf(ctx,pix,0,0)
    ctx.paint()
    ctx.restore()


    if frame:
        draft = win.draft.get_active()
        paint_live(ctx,frame,WIDTH,screen_height,draft)
        if not draft:
            return

    def ink(color, alpha=1):
        ctx.set_source_rgba(*(v/255 for v in bytes.fromhex(color[1:])),alpha)

    def panel(x,y,w,h,r,color,alpha=1):
        ctx.new_path()
        ink(color,alpha)
        r = min(r,h/2,w/2)
        for i,(a,b) in enumerate([(x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r)]):
            ctx.arc(a,b,r,(i-1)*math.pi/2,i*math.pi/2)
        ctx.close_path()
        ctx.fill()

    def label(x,y,text,color,size=11,font='Sans'):
        ink(color)
        ctx.select_font_face(font)
        ctx.set_font_size(size)
        ctx.move_to(x,y)
        ctx.show_text(text)

    opt = win.options()
    if bar_only:
        opt['bar'] = True
    dark, accent = opt['palette'][1:]
    if win.view.get_selected() == 1:
        v = win.greeter.values()
        accent = accent if v['follow'] else v['accent']
        panel(0,0,WIDTH,HEIGHT,0,'#101938',v['dim']/100)
        scale = .43*v['scale']/100
        center = [.2,.5,.8][v['position']]*WIDTH
        x = min(WIDTH-7-340*scale,max(7,center-170*scale))
        ctx.translate(x,HEIGHT/2 - 151*scale)
        ctx.scale(scale,scale)
        panel(0,0,340,302,v['radius'],v['panel'],v['opacity']/100)
        if v['scanlines']:
            for y in range(0,300,4):
                panel(0,y,340,1,0,'#050020',.075)
        if v['stripes']:
            for i,col in enumerate([v['ice'],'#ada4f6',accent,'#ffbb93','#ffe1a8']):
                panel(i*68,0,68,4,0,col)
        family = ['VT323','monospace','sans-serif'][v['font']]
        if v['clock']:
            ctx.save()
            ctx.translate(28,53)
            ctx.scale(v['clock_size']/100,v['clock_size']/100)
            for j,mask in enumerate([[4,12,4,4,4,4,14],[14,17,17,14,17,17,14],
                                     [0,0,16,0,16,0,0],[2,6,10,18,31,2,2],[14,17,1,2,4,8,31]]):
                for i,bits in enumerate(mask):
                    for col in range(5):
                        if bits & (16>>col):
                            panel([0,36,72,84,120][j]+6*col,i*6-21,6,6,0,accent if j==2 else v['digits'])
            ctx.restore()
        if v['date']:
            label(260,46,'SUN',v['ice'],20,family)
            label(234,70,'27 DEC',v['ice'],20,family)
        for i,title in enumerate(['user','•••••••']):
            y = 100+i*56
            panel(28,y,284,44,0,'#080620',.34)
            label(38,y+30,'>',accent if i else v['ice'],22,family)
            label(60,y+30,title,v['text'],v['field_size'],family)
            panel(28,y+43,284,1,0,accent if i else '#9aa8be')
        label(285,185,'→','#ccd4e6',22,'monospace')
        label(28,265,'HYPRLAND',v['ice'],20,family)
        if not v['power']:
            return
        ctx.translate(-48,-118)
        ctx.scale(2,2)
        # Draw the greeter icons without relying on optional symbol fonts.
        ctx.new_path()
        ink(v['ice'])
        ctx.move_to(119,187)
        ctx.rel_line_to(7,0)
        ctx.rel_line_to(-3.5,4)
        ctx.fill()
        ink(accent)
        ctx.set_line_width(1.6)
        ctx.arc(154,188,5,-math.pi/2,math.pi)
        ctx.stroke()
        ctx.move_to(146,188)
        ctx.rel_line_to(6,0)
        ctx.rel_line_to(-3,-4)
        ctx.fill()
        ctx.arc(175,188,5,-1,math.pi+1)
        ctx.move_to(175,181)
        ctx.line_to(175,188)
        ctx.stroke()
        return
    if 'bar' not in win.features and not bar_only and win.view.get_selected() == 0:
        if not frame:
            # A sample Files window shows the chosen font, scheme and accent.
            face = win.font.get_font_desc().get_family()
            text = '#f3f3f6' if dark else '#292931'
            base = '#25252a' if dark else '#fafafa'
            rail = '#34343c' if dark else '#ececf0'
            panel(124,77,352,196,16,'#15101f',.16)
            panel(126,70,348,194,14,base)
            panel(126,70,114,194,14,rail)
            panel(223,70,17,194,0,rail)
            label(143,97,'Files',text,14,face)
            panel(134,110,98,27,7,accent,.23)
            panel(134,117,3,13,1,accent)
            for i,title in enumerate(('Home','Recent','Starred','Trash')):
                label(146,128+30*i,title,text,12,face)
            label(256,97,'Home',text,14,face)
            panel(442,81,20,20,10,rail)
            label(448,95,'×',text,13)
            for i,title in enumerate(('Documents','Pictures','Music')):
                x = 256+69*i
                panel(x+6,140,21,11,3,accent)
                panel(x+6,145,44,31,4,accent)
                panel(x+6,146,44,9,3,'#ffffff',.22)
                label(x+(0,8,13)[i],196,title,text,10,face)
            panel(257,230,199,5,2,rail)
            panel(257,230,124,5,2,accent)
            label(257,249,'3 folders',text,10,face)
        return
    c = arch.colors(*(opt['palette'] if opt['bar'] else (3,True,accent)))
    ed = opt['editor']
    if opt['bar']:
        c = parts.palette(opt,'bar',c)
    h = opt['height']*.56 if opt['bar'] else 25
    y = screen_height-5-h if opt['bar'] and opt['position']=='bottom' else 5
    if bar_only:
        h = min(h,screen_height-6)
        y = (screen_height-h)/2
    panel(5,y,590,h,opt['radius']*.6 if opt['bar'] else 3,c['base'],ed.get('opacity',100)/100 if opt['bar'] else 1)
    if opt['bar'] and ed['layout']:
        size = min(h*.65,ed['size']*.64)
        ctx.select_font_face(ed['font'])
        ctx.set_font_size(size)
        gap = 5+ed['spacing']*.45
        # Reserve the actual middle of the display before fitting the outer groups.
        half = 0
        for side in ('center','left','right'):
            items = [(key,parts.sample(key,ed,win.stream.data)) for key in ed['layout'][side]]
            widths = []
            sizes = []
            pads = []
            for key,text in items:
                px = ed['sizes'].get(key,ed['icon_size'] if key=='wlr/taskbar' else ed['size'])
                sizes.append(min(h*.9,px*.64))
                pads.append([v*.5 for v in parts.padding(ed,key)])
                ctx.set_font_size(sizes[-1])
                widths.append(ctx.text_extents(text).x_advance+sum(pads[-1][:2]))
            total = sum(widths)+gap*max(0,len(items)-1)
            if side == 'center':
                half = min(92,total/2)
                start,stop,align = WIDTH/2-half,WIDTH/2+half,.5
            elif side == 'left':
                start,stop,align = 13,WIDTH/2-half-5,0
            else:
                start,stop,align = WIDTH/2+half+5,WIDTH-13,1
            if not items or not total:
                continue
            zoom = min(1,(stop-start)/total)
            ctx.save()
            ctx.translate(start+(stop-start-total*zoom)*align,y+h/2)
            ctx.scale(zoom,zoom)
            x = 0
            for (key,text),w,size,pad in zip(items,widths,sizes,pads):
                default = c['lavender'] if key in ('custom/launcher','clock#time','cpu') else c['text']
                left,right,top,bottom = pad
                divider = ed.get('separators',{}).get(key)
                for edge,pos in [('left',x),('right',x+w)]:
                    if divider in (edge,'both'):
                        panel(pos,-h*.35,1,h*.7,0,c['border'])
                label(x+left,size*.34+(top-bottom)/2,text,ed['tints'].get(key,default),size,ed['font'])
                x += w+gap
            ctx.restore()
    else:
        label(18,y+h/2+4,'1    2    3      Files',c['lavender'])
        label(265,y+h/2+4,'Now playing',c['text'])
        label(446,y+h/2+4,'Wi-Fi    86%    18:42',c['blue'])
    if bar_only:
        return
    ctx.translate(0, screen_height/2 - 148)
    if win.view.get_selected() >= 2:
        key = win.panel_keys[win.view.get_selected()-2]
        i = parts.PANELS.index(key)
        colors = parts.palette(opt,key,arch.colors(*opt['palette']))
        lines = win.stream.data.get(key,['Reading device status…']) if i<2 else ['Notification preview','Clear all']
        top = 148-(68+len(lines)*23)/2
        panel(156,top,288,68+len(lines)*23,12,colors['base'])
        label(174,top+25,['Wi-Fi','Battery','Notifications'][i],colors['text'],15)
        panel(174,top+36,250,3,1,colors['lavender'])
        layout = PangoCairo.create_layout(ctx)
        font = Pango.FontDescription.from_string('Sans')
        font.set_absolute_size(11*Pango.SCALE)
        layout.set_font_description(font)
        layout.set_width(250*Pango.SCALE)
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        ink(colors['text'])
        for n,line in enumerate(lines):
            layout.set_text(' '.join(line.split()),-1)
            ctx.move_to(174,top+48+n*23)
            PangoCairo.show_layout(ctx,layout)
        return
    if frame:
        return
    menus = arch.colors(*opt['palette']) if opt['menus'] else arch.colors(3,True,accent)
    if opt['windows']:
        panel(98,83,246,124,opt['rounding']*.6,arch.colors(*opt['palette'])['lavender'])
        panel(100,85,242,120,opt['rounding']*.6,'#202331' if dark else '#f6f5fc')
        label(113,107,'Files', '#ffffff' if dark else '#222334',12,win.font.get_font_desc().get_family())
    if 'menus' not in win.features:
        return
    panel(190,96,220,104,7,menus['base'],.94)
    label(207,119,'Search apps…',menus['text'],12)
    panel(200,131,200,26,4,menus['lavender'])
    label(210,148,'Terminal',menus['base'])
    label(210,179,'Web browser',menus['text'])
