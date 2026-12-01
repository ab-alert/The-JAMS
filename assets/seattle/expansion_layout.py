"""Shared meter-scale district layout around the Seattle landmark."""
GROUND=22.0
BLOCK_X=(-600,-400,-215,215,400,600)
BLOCK_Y=(-620,-420,-220,0,220,460,680)
BLOCK_SIZE=(150,150)
AVENUE_X=(-710,-500,-305,-120,0,120,305,500,710)
AVENUE_Y=(-725,-520,-320,-110,110,340,570,790)
HERO_BOUNDS=(-135,140,135,410)
LANDMARK_CLEAR_RADIUS=90.0


def district_blocks():
    return [(float(x),float(y)) for y in BLOCK_Y for x in BLOCK_X]
