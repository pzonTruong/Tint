import unittest
from unittest.mock import patch
import cairo
import tint
import live
import preview


class LiveTests(unittest.TestCase):
    def test_geometry(self):
        mon = dict(id=3,name='DP-1',width=2400,height=1200,scale=1.5,x=-1600,y=0,activeWorkspace={'id':8})
        client = dict(pid=22,mapped=True,monitor=3,workspace={'id':8},at=[-1200,200],size=[800,400])
        name,scale,mask,windows = live.geometry([mon],[client,dict(client,pid=25),dict(client,pid=26,hidden=True)],22)
        self.assertEqual(mask,(.25,.25,.5,.5))
        self.assertEqual(windows,[mask])
        self.assertAlmostEqual(scale,.8)
        with self.assertRaises(ValueError):
            live.geometry([mon],[dict(client,workspace={'id':1})],22)

    def test_no_recursion(self):
        pix = tint.GdkPixbuf.Pixbuf.new(tint.GdkPixbuf.Colorspace.RGB,False,8,100,100)
        pix.fill(0xffffffff)
        for draft in [True,False]:
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,100,100)
            preview.paint_live(cairo.Context(surface),(pix,(.25,.25,.5,.5),[(0,0,.5,1)]),100,100,draft)
            def pixel(x,y):
                i = surface.get_stride()*y+x*4
                return bytes(surface.get_data()[i:i+4])
            self.assertEqual(pixel(50,50),bytes(4))
            self.assertEqual(pixel(10,10),bytes([255]*4))
            self.assertEqual(pixel(90,90),bytes(4) if draft else bytes([255]*4))

    def test_battery_details(self):
        info = dict(IsPresent=True,Percentage=68,State=2,TimeToEmpty=7500,EnergyRate=8.7,Capacity=77)
        with patch.object(live,'properties',return_value=info),patch.object(live.Path,'glob',return_value=[live.Path('BAT0'),live.Path('BAT1')]),patch.object(live.shutil,'which',return_value=None):
            lines,pct = live.power(None)
            self.assertEqual(pct,68)
            self.assertIn('2h 5m',lines[1])
            self.assertIn('BAT1',lines[-1])
            self.assertIn('health 77%',lines[-1])
