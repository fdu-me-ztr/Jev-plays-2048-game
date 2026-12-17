from pathlib import Path
import json
from datetime import datetime
from game import Game

ROOT = Path(__file__).resolve().parent / "replays"

def snapshot(game, action="", gain=0, result=None):
    return dict(board=game.get_board(), score=game.score, step=game.steps,
                action=action, gain=gain, decision=result or {})

def restore(game, frame):
    game.board = [row[:] for row in frame["board"]]
    game.score, game.steps = frame["score"], frame["step"]

class Journal:
    """One complete board per line. A partial last line can be ignored."""
    def __init__(self, game):
        self.frames = [snapshot(game)]
        self.path = ROOT / datetime.now().strftime("%Y%m%d_%H%M%S_%f.jsonl")
        self.saved = 0

    def flush(self):
        ROOT.mkdir(exist_ok=True)
        with self.path.open("a", encoding="utf8") as f:
            while self.saved < len(self.frames):
                f.write(json.dumps(self.frames[self.saved], separators=(",",":")) + "\n")
                f.flush()
                self.saved += 1

def read(path):
    frames = []
    g = Game.__new__(Game)
    g.size = 5
    with path.open(encoding="utf8") as f:
        for line in f:
            if not line.endswith("\n"):
                break
            row = json.loads(line)
            board = row["board"]
            if len(board)!=5 or any(len(r)!=5 for r in board) or board[2][2]!=-1:
                raise ValueError("Invalid board")
            if row["step"] != len(frames):
                raise ValueError("Invalid step")
            if frames:
                predicted, gain = g.simulate_move(row["action"])
                diff = [(a,b) for r,s in zip(predicted,board) for a,b in zip(r,s) if a!=b]
                if (predicted == g.board or diff not in ([(0,2)],[(0,4)])
                    or gain != row["gain"] or g.score+gain != row["score"]):
                    raise ValueError("Broken replay")
            restore(g,row)
            frames.append(row)
    if len(frames)<2:
        raise ValueError("Empty replay")
    return frames
