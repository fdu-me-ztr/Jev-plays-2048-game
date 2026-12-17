from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import random
import pygame as pg
import history
from history import Journal, restore, snapshot
from game import Game
from ui import GameUI
from jev_agent import JevAgent

DIRS = {pg.K_LEFT:"left", pg.K_RIGHT:"right", pg.K_UP:"up", pg.K_DOWN:"down"}
SPEEDS = (.5, 1, 2, 4)
INK, TEAL, GREY = "#182b43", "#007e78", "#526780"

class Audio:
    def __init__(self):
        self.music = self.fx = False
        self.clips = {}
        if not pg.mixer.get_init():
            return
        try:
            root = Path(__file__).parent / "audio"
            self.clips = {f.stem:pg.mixer.Sound(str(f)) for f in root.glob("*.wav")}
            pg.mixer.music.load(str(root/"drift.wav"))
            pg.mixer.music.set_volume(.26)
            pg.mixer.music.play(-1)
            self.music = self.fx = True
        except (OSError, pg.error):
            self.clips.clear()

    def toggle(self, key):
        if not self.clips:
            return
        if key == pg.K_m:
            self.music = not self.music
            pg.mixer.music.set_volume(.26 if self.music else 0)
        else:
            self.fx = not self.fx
            if not self.fx:
                pg.mixer.stop()

    def play(self, name):
        if self.fx and name in self.clips:
            self.clips[name].play()

class App:
    def __init__(self, screen):
        self.screen = screen
        self.ui = GameUI(screen)
        self.sound = Audio()
        self.fonts = {}
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.agent = self.future = None
        self.version = 0
        self.running = True
        self.new()

    def cancel(self):
        self.version += 1
        self.next = None
        self.notice = ""

    def new(self):
        self.cancel()
        self.live = self.game = Game()
        self.log = Journal(self.game)
        self.replay = None
        self.mode = "Human"
        self.paused = False
        self.speed = 1
        self.clear_motion()

    def clear_motion(self):
        self.ui.reset_animation()
        self.chime = None
        self.due = self.ui.now

    def end(self):
        return self.game.is_win() or self.game.is_game_over()

    def save(self):
        try:
            self.log.flush()
        except OSError:
            self.paused = True
            self.notice = "Save failed - check disk"
            return False
        return True

    def show_replay(self, frames, path):
        self.cancel()
        self.replay, self.path = frames, path
        self.game = Game.__new__(Game)
        self.game.size = 5
        self.speed = 1
        self.seek(max(0,len(frames)-11))

    def seek(self, pos):
        self.paused = True
        self.index = max(0,min(pos,len(self.replay)-1))
        restore(self.game,self.replay[self.index])
        self.clear_motion()

    def leave(self):
        self.cancel()
        self.replay = None
        self.game = self.live
        self.speed = 1
        self.paused = True
        self.clear_motion()

    def browse(self, delta=0):
        try:
            files = sorted(history.ROOT.glob("*.jsonl"),reverse=True)
            if not files:
                self.notice = "No saved games yet"
                return
            i = files.index(self.path) if delta and self.path in files else 0
            path = files[(i+delta)%len(files)]
            self.show_replay(history.read(path),path)
        except (OSError,ValueError,KeyError,TypeError,IndexError):
            self.notice = "Cannot read replay"

    def animate(self, before, predicted, frame):
        self.ui.start_animation(before,predicted,frame["board"],frame["action"],frame["gain"])
        self.sound.play("slide")
        self.due = self.ui.now + 590
        self.chime = None
        if self.end():
            self.chime = "win" if self.game.is_win() else "end"
        elif frame["gain"]:
            top = max(frame["board"][r][c] for r,c in self.ui.merge_positions)
            self.chime = "merge"+str(min(4,(top.bit_length()-2)//2))

    def advance(self):
        if self.index+1 >= len(self.replay):
            self.paused = True
            return
        self.index += 1
        f = self.replay[self.index]
        old = self.game.get_board()
        predicted,_ = self.game.simulate_move(f["action"])
        restore(self.game,f)
        self.animate(old,predicted,f)

    def move(self, direction, decision=None):
        old = self.live.get_board()
        pred,gain = self.live.simulate_move(direction)
        if not self.live.move(direction):
            return
        f = snapshot(self.live,direction,gain,decision or {"model":self.mode})
        self.log.frames.append(f)
        self.save()
        self.animate(old,pred,f)
        if self.end():
            print("Final:",self.live.score,self.live.steps,self.live.get_max_tile(),self.log.path)

    def key(self,k):
        if k in (pg.K_m,pg.K_s):
            self.sound.toggle(k)
        elif k == pg.K_ESCAPE:
            if self.replay:
                self.leave()
            else:
                self.running = False
        elif k == pg.K_l:
            self.browse()
        elif self.replay:
            if k in (pg.K_p,pg.K_SPACE):
                if self.index == len(self.replay)-1 and self.paused:
                    self.seek(0)
                self.paused = not self.paused
            elif k in (pg.K_LEFT,pg.K_b):
                self.seek(self.index-1)
            elif k in (pg.K_RIGHT,pg.K_f):
                self.seek(self.index+1)
            elif k == pg.K_HOME:
                self.seek(0)
            elif k == pg.K_END:
                self.seek(len(self.replay)-1)
            elif k == pg.K_v:
                self.seek(len(self.replay)-11)
            elif k in (pg.K_LEFTBRACKET,pg.K_RIGHTBRACKET):
                self.browse(1 if k==pg.K_LEFTBRACKET else -1)
            elif pg.K_1 <= k <= pg.K_4:
                self.speed = SPEEDS[k-pg.K_1]
        elif k == pg.K_v:
            if self.live.steps:
                self.show_replay(self.log.frames,self.log.path)
            else:
                self.browse()
        elif k == pg.K_r:
            if not self.live.steps or self.save():
                self.new()
        elif k in (pg.K_p,pg.K_SPACE):
            self.cancel()
            self.paused = not self.paused
        elif not self.end():
            modes = {pg.K_h:"Human",pg.K_j:"JEV",pg.K_t:"Random",pg.K_n:"Step"}
            if k in modes:
                self.cancel()
                self.mode = modes[k]
                self.paused = False
            elif k in DIRS and self.mode=="Human" and not self.paused:
                self.next = DIRS[k]

    def tick(self,dt):
        # Virtual time freezes both slide and bounce when paused.
        if self.paused:
            return
        self.ui.now += dt*self.speed
        if self.chime and self.ui.now>=self.ui.score_start:
            self.sound.play(self.chime)
            self.chime = None
        if self.ui.animating:
            return
        if self.replay:
            if self.ui.now >= self.due:
                self.advance()
            return
        if self.end():
            return
        if self.mode=="Human":
            if self.next:
                self.move(self.next)
                self.next = None
        elif self.mode=="Random":
            if self.ui.now >= self.due:
                self.move(random.choice(self.live.get_valid_moves()))
        elif self.future is None:
            try:
                if not self.agent:
                    self.agent = JevAgent()
                self.ticket = self.version
                self.future = self.worker.submit(self.agent.decide,self.live.get_board(),
                                                 self.live.get_valid_moves())
            except ValueError:
                self.notice = "Missing TYPESAFE_API_KEY"
                self.paused = True
        elif self.future.done():
            task,self.future = self.future,None
            if self.version!=self.ticket:
                return
            try:
                result = task.result()
            except Exception as e:
                print(type(e).__name__)
                result = None
            if not result or result.get("action") not in self.live.get_valid_moves():
                self.notice = "API error - P to retry"
                self.paused = True
                return
            self.move(result["action"],result)
            if self.mode=="Step":
                self.mode = "Human"

    def close(self):
        self.worker.shutdown(wait=True,cancel_futures=True)
        if self.agent:
            self.agent.close()

    def label(self,x,y,value,size=22,color=INK,right=False):
        if size not in self.fonts:
            self.fonts[size] = pg.font.Font(None,size)
        img = self.fonts[size].render(str(value),True,color)
        self.screen.blit(img,(x-img.get_width() if right else x,y))

    def draw(self):
        g,s,t = self.game,self.screen,self.label
        rep = bool(self.replay)
        f = self.replay[self.index] if rep else self.log.frames[-1]
        d = f["decision"]
        s.fill("#edf3f8")
        t(30,23,"Number Merge",47)
        t(32,66,"JEV   /   04      +      TARGET  2048",19,TEAL)
        self.ui.draw_background(g)
        self.ui.draw_animated_tiles(g)
        for box in [(564,100,244,510),(828,100,262,510)]:
            pg.draw.rect(s,"white",box,border_radius=16)
        done = self.end() and not self.ui.animating
        state = "Replay" if rep else self.mode
        if done:
            state += "   /   " + ("YOU WIN!" if g.is_win() else "Game over")
        elif self.paused:
            state += "   /   Paused"
        elif not rep and self.future and self.ticket==self.version:
            state += "   /   Thinking..."
        elif rep:
            state += "   /   Playing"
        t(564,35,state,31,TEAL)
        t(1090,32,"Music   "+("ON" if self.sound.music else "OFF")+"      FX   "+("ON" if self.sound.fx else "OFF"),21,GREY,True)
        for y,title,num in [(122,"SCORE",f"{g.score:,}"),(200,"MAX TILE",g.get_max_tile()),(275,"STEP",g.steps)]:
            t(585,y,title,19,GREY)
            t(585,y+22,num,40)
        if f["gain"] and self.ui.now < self.ui.score_start+500 and self.ui.now>=self.ui.score_start:
            t(786,148-int((self.ui.now-self.ui.score_start)*.04),"+"+str(f["gain"]),24,TEAL,True)
        pg.draw.line(s,"#e0e8ef",(585,344),(787,344))
        t(585,362,"LAST MOVE",19,GREY)
        t(785,360,f["action"].upper() or "--",23,TEAL,True)
        t(585,389,d.get("model","Ready"),21)
        ms=d.get("latency",0)+d.get("planning_time",0)
        if ms:
            t(787,389,f"{ms:.0f} ms",20,GREY,True)
        for i,a in enumerate(("up","down","left","right")):
            y=425+i*32
            val=(d.get("probabilities") or {}).get(a)
            t(585,y,a.title(),21)
            pg.draw.rect(s,"#e8eff5",(637,y+3,91,9),border_radius=4)
            if val:
                pg.draw.rect(s,TEAL if a==f["action"] else "#7e9ebb",(637,y+3,round(91*val),9),border_radius=4)
            t(787,y,"--" if val is None else f"{val:.0%}",20,GREY,True)
        t(585,568,"Confidence",20,GREY)
        conf=d.get("confidence")
        t(787,568,"--" if conf is None else f"{conf:.0%}",21,INK,True)
        t(849,122,"REPLAY KEYS" if rep else "CONTROLS",21,TEAL)
        keys = ([("Space","Play / pause"),("Left / Right","Step back / next"),("Home","First frame"),("End","Last frame"),("V","Last 10 moves"),("1 / 2","0.5x / 1x"),("3 / 4","2x / 4x"),("[ / ]","Older / newer"),("Esc","Back to game")]
                if rep else [("Arrows","Move"),("H","Human"),("J","JEV auto"),("N","One JEV move"),("T","Random"),("P / Space","Pause / resume"),("R","New game"),("V","Replay last 10"),("L","Latest recording"),("Esc","Quit")])
        for i,(key,desc) in enumerate(keys+[("M","Music"),("S","Sound effects")]):
            y=160+36*i
            pg.draw.rect(s,"#edf4f8",(846,y-5,84,26),border_radius=6)
            t(852,y,key,19)
            t(939,y,desc,20,GREY)
        if rep:
            t(30,630,f"REPLAY    {self.index} / {len(self.replay)-1}      {self.speed}x",22,TEAL)
            pg.draw.rect(s,"#d1dee8",(250,634,540,8),border_radius=4)
            pg.draw.rect(s,TEAL,(250,634,round(540*self.index/(len(self.replay)-1)),8),border_radius=4)
            t(1090,630,self.path.stem,20,GREY,True)
        else:
            t(30,630,"V   Watch the final moves" if done else "Auto-save   /   Local replay",22,TEAL)
            t(1090,630,self.log.path.name if g.steps else "Ready",20,GREY,True)
        if self.notice:
            t(564,69,self.notice,21,"#ab3748")

def main():
    pg.mixer.pre_init(22050,-16,2,512)
    pg.init()
    pg.display.set_caption("Number Merge   /   JEV V4")
    app=App(pg.display.set_mode((1120,670),pg.SCALED))
    clock=pg.time.Clock()
    try:
        while app.running:
            dt=min(clock.tick(60),75)
            for event in pg.event.get():
                if event.type==pg.QUIT:
                    app.running=False
                elif event.type==pg.KEYDOWN:
                    app.key(event.key)
            if app.running:
                app.tick(dt)
                app.draw()
                pg.display.flip()
    finally:
        pg.quit()
        app.close()

if __name__=="__main__":
    main()
