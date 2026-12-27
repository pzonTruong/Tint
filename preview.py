"""Scaled illustrations of Arch-Btw and the Sunrise greeter."""
import math
from gi.repository import Gdk
import arch


WIDTH = 600
HEIGHT = WIDTH * 9 / 16


def viewport(width, height):
    zoom = min(width / WIDTH, height / HEIGHT)
    return (width - WIDTH * zoom) / 2, (height - HEIGHT * zoom) / 2, zoom


def draw(area, ctx, width, height, win):
    if width <= 0 or height <= 0:
        return
    x, y, zoom = viewport(width, height)
    ctx.save()
    try:
        ctx.translate(x, y)
        ctx.scale(zoom, zoom)
        ctx.rectangle(0, 0, WIDTH, HEIGHT)
        ctx.clip()
        scene(ctx, win)
    finally:
        ctx.restore()


def scene(ctx, win):
    if not hasattr(win,'pix'):
        return
    pix = win.pix
    scale = max(WIDTH/pix.get_width(), HEIGHT/pix.get_height())
    ctx.save()
    ctx.translate((WIDTH-scale*pix.get_width())/2,(HEIGHT-scale*pix.get_height())/2)
    ctx.scale(scale,scale)
    Gdk.cairo_set_source_pixbuf(ctx,pix,0,0)
    ctx.paint()
    ctx.restore()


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
    dark, accent = opt['palette'][1:]
    if win.view.get_selected():
        panel(0,0,WIDTH,HEIGHT,0,'#101938',.14)
        ctx.translate(0, HEIGHT/2 - 140)
        panel(46,70,148,140,0,'#13102b',.79)
        for i,col in enumerate([accent,'#ffe6c1','#8ce9ee','#cebafa',accent]):
            panel(46+i*29.6,70,29.6,2,0,col)
        label(58,102,'18:42','#ffe6c1',23,'monospace')
        label(143,99,'SUN','#8ce9ee',10)
        for i,title in enumerate(['>  user','>  •••••••     →']):
            panel(58,113+i*28,124,22,2,'#080620',.6)
            label(64,128+i*28,title,accent if i else '#ffffff',11,'monospace')
        label(58,192,'HYPRLAND','#8ce9ee',10)
        # Draw the greeter icons without relying on optional symbol fonts.
        ctx.new_path()
        ink('#8ce9ee')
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
    c = arch.colors(*(opt['palette'] if opt['bar'] else (3,True,accent)))
    h = opt['height']*.56 if opt['bar'] else 25
    y = HEIGHT-5-h if opt['bar'] and opt['position']=='bottom' else 5
    panel(5,y,590,h,opt['radius']*.6 if opt['bar'] else 3,c['base'])
    for dx in (0,6):
        for dy in (-5,1):
            panel(16+dx,y+h/2+dy,4,4,1,c['lavender'])
    label(37,y+h/2+4,'1    2    3      Files',c['lavender'])
    label(265,y+h/2+4,'Now playing',c['text'])
    label(446,y+h/2+4,'Wi-Fi    86%    18:42',c['blue'])
    ctx.translate(0, HEIGHT/2 - 148)
    menus = arch.colors(*opt['palette']) if opt['menus'] else arch.colors(3,True,accent)
    if opt['windows']:
        panel(98,83,246,124,opt['rounding']*.6,arch.colors(*opt['palette'])['lavender'])
        panel(100,85,242,120,opt['rounding']*.6,'#202331' if dark else '#f6f5fc')
        label(113,107,'Files', '#ffffff' if dark else '#222334',12,win.font.get_font_desc().get_family())
    panel(190,96,220,104,7,menus['base'],.94)
    label(207,119,'Search apps…',menus['text'],12)
    panel(200,131,200,26,4,menus['lavender'])
    label(210,148,'Terminal',menus['base'])
    label(210,179,'Web browser',menus['text'])
