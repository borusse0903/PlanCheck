import unittest
import fitz
import numpy as np
from geometry_review import compare, classify

body = ('s','body',[(1,0),(5,0)])
head = ('h','rim',[(0,1),(1,1),(1,0),(0,0)])
foreign = ('other','body',[(1,1),(5,1)])


def render(stream):
    doc = fitz.open()
    p = doc.new_page(width=20,height=20)
    p.insert_text((1,10),'x')
    doc.update_stream(p.get_contents()[0], stream)
    im = p.get_pixmap(matrix=fitz.Matrix(8,8), colorspace=fitz.csGRAY)
    return np.frombuffer(im.samples,np.uint8).reshape(160,160)<180


class TestGeometry(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(compare([body,head],[body,head]),dict(missing={},extra={}))

    def test_missing_stroke(self):
        self.assertEqual(compare([body,head],[head])['missing'],{'s':1})

    def test_missing_head(self):
        self.assertEqual(compare([body,head],[body])['missing'],{'h':1})

    def test_polygon(self):
        sides = [(i,'rim',[p,q]) for i,(p,q) in enumerate(zip(
            [(0,0),(0,1),(1,1),(1,0)],[(0,1),(1,1),(1,0),(0,0)]))]
        self.assertEqual(compare(sides,sides[:-1])['missing'].keys(),{3})

    def test_split_curve(self):
        left = ('l','rim',[(0,1),(.5,1),(.75,.75),(.75,.5)])
        right = ('r','rim',[(.75,.5),(.75,.25),(.5,0),(0,0)])
        self.assertFalse(compare([head],[left,right])['missing'])
        self.assertTrue(compare([head],[left])['missing'])

    def test_extra(self):
        self.assertEqual(compare([body],[body,foreign])['extra'],{'other':1})

    def test_bridge(self):
        bridge=('join','body',[(5,0),(5,1)])
        self.assertEqual(set(compare([body],[body,foreign,bridge])['extra']),{'other','join'})

    def test_shared(self):
        self.assertFalse(compare([body],[body,foreign],[foreign])['extra'])
        self.assertFalse(compare([body],[body],[foreign])['missing'])

    def test_dot(self):
        self.assertTrue(render(b'1 J 2 w 10 10 m 10 10 l S').any())
        self.assertFalse(render(b'0 J 2 w 10 10 m 10 10 l S').any())

    def test_cover(self):
        s=b'1 w 3 10 m 17 10 l S '
        mask=render(s)
        self.assertEqual(classify(mask,render(s+b'1 g 1 5 18 10 re f')),'hidden')
        self.assertEqual(classify(mask,render(s+b'1 g 1 5 9 10 re f')),'partial')

    def test_dimension(self):
        s=b'1 w 10 2 m 10 18 l S '
        digits=b'6 7 2 6 re 12 7 2 6 re f'
        self.assertFalse(render(digits)[80,80])
        self.assertTrue(render(s+digits)[80,80])
        self.assertTrue(render(digits)[80,56])

    def test_rotation(self):
        matrix=fitz.Matrix(0,2,-2,0,20,0)
        p=fitz.Point(1,3)
        self.assertEqual(p*matrix,fitz.Point(14,2))
        self.assertEqual(p*matrix*~matrix,p)
