from io import StringIO
import json
import unittest
from capture import capture
from release_check import assess


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.group = dict(parts={'s':['body','Pflicht'], 'p':['body','Restpunkt'],
                                 't':['body','Teilstrich']}, equivalence='e')
        self.eq = {'e':dict(anyOf=[1, 2])}

    def check(self, selected, ends):
        return assess(self.group, self.eq, selected, ends)

    def test_equivalent(self):
        for ends in [[1],[2],[1,2]]:
            self.assertTrue(self.check('st', ends))

    def test_foreign(self):
        self.assertFalse(self.check('stx', [1]))
        self.assertFalse(self.check('st', [3]))

    def test_missing(self):
        self.assertFalse(self.check('s', [2]))
        self.assertFalse(self.check('st', []))

    def test_optional(self):
        self.assertTrue(self.check('stp', [2]))

    def test_capture_stub(self):
        f = StringIO()
        job = dict(plan=1, pageIndex=0, position=[.5,.4], tolerance=.6, checks=['a','b'])
        capture([job], {1:'fake'}, lambda *args: None, f)
        self.assertEqual(json.loads(f.getvalue())['checks'], ['a','b'])
