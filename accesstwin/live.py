"""A test that runs in the background while the page shows it.

The visits run in their own thread, one browser per visitor, and write what each visitor sees into a `Track`.
The page only reads these tracks, so it can switch the visitor on screen or enlarge it without touching the run."""

import base64
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from accesstwin import replay, runner
from accesstwin.personas import ALL


def _b64(image, width):
    return base64.b64encode(replay.jpeg(image, width=width)).decode()


@dataclass
class Track:
    key: str
    name: str
    state: str = "run"  # run, ok, ko, skip, unclear, stop
    thought: str = "Opening the website"
    big: str = ""  # whole browser window, base64 jpeg
    thumb: str = ""
    lines: list = field(default_factory=list)  # what the screen reader said (Sarah)
    at: float = 0.0  # when this visitor last acted


@dataclass
class Phase:
    label: str  # "Before the fix" or ""
    url: str
    goal: str
    success: str = ""


class LiveRun:
    """plan() returns the phases to run (it may call Claude to find the tasks, so it runs in the thread too)."""

    def __init__(self, plan, keys, brain, state_of, on_error, max_steps=None):
        self.plan, self.keys, self.brain = plan, list(keys), brain
        self.state_of, self.on_error, self.max_steps = state_of, on_error, max_steps
        self.stop = threading.Event()
        self.phase = None
        self.tracks = {}
        self.results = []  # (phase, visits)
        self.error = None
        self.done = False
        self.last = None  # key of the visitor who acted last
        self.started = time.time()
        self.thread = threading.Thread(target=self._main, daemon=True)

    def start(self):
        self.thread.start()
        return self

    @property
    def stopped(self):
        return self.stop.is_set()

    def _main(self):
        try:
            for phase in self.plan():
                if self.stop.is_set():
                    break
                self.results.append((phase, self._run(phase)))
        except Exception as e:  # shown to the person as one readable sentence
            self.error = e
        finally:
            self.done = True

    def _step(self, persona, step):
        t = self.tracks[persona.key]
        image = replay.screen(persona, step)
        t.big, t.thumb = _b64(image, 960), _b64(image, 260)
        t.thought = step.thought
        if persona.key == "sarah":
            t.lines.append(replay.spoken((step.marks or {}).get("announce") or step.outcome)[:90])
        t.at = time.time()
        self.last = persona.key

    def _run(self, phase):
        self.tracks = {k: Track(k, ALL[k]().name) for k in self.keys}
        self.phase = phase
        with ThreadPoolExecutor(max_workers=len(self.keys)) as pool:
            jobs = {pool.submit(runner.visit_alone, phase.url, phase.goal, k, self.brain, phase.success,
                                self.max_steps, self._step, self.stop): k for k in self.keys}
            visits = {}
            for job in as_completed(jobs):  # each visitor's result shows as soon as their visit ends
                k = jobs[job]
                try:
                    v = job.result()
                except Exception as e:  # one visitor's failure must not end the others' visits
                    v = self.on_error(k, e)
                visits[k] = v
                t = self.tracks[k]
                if not t.big and v.steps:  # a visit that ended on its first look still shows its screen
                    image = replay.screen(v.persona, v.steps[-1])
                    t.big, t.thumb = _b64(image, 960), _b64(image, 260)
                t.state, t.thought, t.at = self.state_of(v), v.reason, time.time()
        return [visits[k] for k in self.keys]
