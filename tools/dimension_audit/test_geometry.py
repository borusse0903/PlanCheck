import pytest
from geometry import screen, coverage


@pytest.mark.parametrize('scale',[.5, 1, 2])
@pytest.mark.parametrize('delta',[(10,0),(0,10),(8,-6)])
def test_fragment_union_excludes_crossings(scale, delta):
    dx,dy=delta
    def at(f):
        return 12+f*dx*scale, 7+f*dy*scale
    ink=[(at(.4),at(-.1)),(at(.2),at(.8)),(at(.3),at(.7)),
         (at(.9),at(1.2)),((12+dy,7-dx),(12-dy,7+dx))]
    assert coverage((at(0),at(1)),ink,.01)==pytest.approx(.9)


@pytest.mark.parametrize('length',[20,40])
def test_two_marks_and_independent_text(length):
    base=[0,0,length,0,1,0,'',.1]
    marks=[[x-1,1,x+1,-1,i,0,'',.2] for i,x in enumerate((0,length),2)]
    text=[[8,1,12,2,4,'1,50','']]
    assert list(screen([base]+marks,text))[0]['nearby_text']==[4]
    assert not list(screen([base,marks[0]],text))
    marks[0][6]='other'
    assert not list(screen([base]+marks,text))


def test_coincident_text_does_not_create_geometry():
    assert not list(screen([[0,0,20,0,1,0,'',.1]],[[8,1,12,2,4,'125','']]))
