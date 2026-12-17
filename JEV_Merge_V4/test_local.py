import os, tempfile, random
os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
import pygame as p
from pathlib import Path
from main import App, history, Journal
from concurrent.futures import Future
p.init()
with tempfile.TemporaryDirectory() as tmp:
    history.ROOT=Path(tmp)
    a=App(p.display.set_mode((1120,670)))
    assert a.sound.fx
    a.draw()
    random.seed(91)
    a.key(p.K_t)
    for i in range(1200):
        a.tick(50)
        a.draw()
        if a.live.steps==60: break
    print(a.live.steps)
    assert a.live.steps==60
    live=a.live.get_board()
    a.key(p.K_l)
    assert a.index==50 and a.paused
    a.key(p.K_HOME)
    a.key(p.K_4)
    a.key(p.K_SPACE)
    for i in range(350):
        a.tick(50)
        a.draw()
        assert a.game.board==a.log.frames[a.index]["board"]
    assert a.index==60 and a.game.board==live and a.paused
    a.key(p.K_LEFT)
    a.key(p.K_ESCAPE)
    assert a.paused and a.live.board==live
    a.key(p.K_r)
    a.live.board=[[1024,1024,0,0,0],[0]*5,[0,0,-1,0,0],[0]*5,[0]*5]
    a.log=Journal(a.live)
    a.key(p.K_LEFT)
    a.tick(20)
    a.key(p.K_p)
    now=a.ui.now
    a.tick(1000)
    assert a.ui.now==now
    a.key(p.K_p)
    assert a.chime=="win"
    for _ in range(20):
        a.tick(30)
        a.draw()
    assert history.read(a.log.path)[-1]["score"]==2048
    a.key(p.K_r)
    a.future=Future()
    a.ticket=a.version
    a.future.set_result({"action":"up"})
    a.key(p.K_j)
    a.tick(20)
    assert not a.live.steps and a.future is None
    a.close()
p.quit()
print("OK")
