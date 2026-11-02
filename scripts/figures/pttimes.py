"""The bus network of a scenario as the placement figures need it: which lines stop near a point, where two lines meet,
how long a bus trip between two places takes, and how much of a polyline runs along a bus route. No matplotlib here.

Bus times are plain: half the headway as waiting per boarding, in-vehicle times from the route profiles, and transfer
walks of up to 300 m at 1 m/s on the beeline (a detour factor included). No penalties, no access walk: the places are
taken to be at the stops.
"""

from __future__ import annotations

import gzip
import heapq
import itertools
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np

WALK = 1.0  # m/s on the beeline
TRANSFER = 300.0  # m, as transitRouter.maxBeelineWalkConnectionDistance in the Sioux Falls config


def _seconds(text: str) -> float:
    h, m, s = text.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def line_name(line_id: str) -> str:
    """'Line3_r' -> '3': the name a reader knows the bus line by."""
    return line_id.replace("_r", "").replace("Line", "")


@dataclass
class Route:
    line: str
    stops: list[str]
    offsets: list[float]
    headway: float


class Schedule:
    """Stops and routes of a transitSchedule, with a stop-to-stop travel time search."""

    def __init__(self, stops: dict[str, tuple[float, float]], routes: list[Route]):
        self.stops = stops
        self.routes = routes
        self.ids = sorted(stops)
        self.index = {s: i for i, s in enumerate(self.ids)}
        self.xy = np.array([stops[s] for s in self.ids])
        self.lines_at = {s: set() for s in self.ids}
        for route in routes:
            for s in route.stops:
                self.lines_at[s].add(route.line)
        self._graph = self._build_graph()

    @classmethod
    def load(cls, path: Path) -> Schedule:
        opener = gzip.open if str(path).endswith(".gz") else open
        with opener(path, "rb") as f:
            root = ET.parse(f).getroot()
        stops = {s.get("id"): (float(s.get("x")), float(s.get("y"))) for s in root.iter("stopFacility")}
        routes = []
        for line in root.iter("transitLine"):
            for r in line.iter("transitRoute"):
                profile = list(r.find("routeProfile").iter("stop"))
                deps = sorted(_seconds(d.get("departureTime")) for d in r.find("departures"))
                headway = (deps[-1] - deps[0]) / (len(deps) - 1) if len(deps) > 1 else 3600.0
                routes.append(Route(line_name(line.get("id")), [p.get("refId") for p in profile],
                                    [_seconds(p.get("departureOffset") or p.get("arrivalOffset")) for p in profile],
                                    headway))
        return cls(stops, routes)

    def _build_graph(self):
        n = len(self.ids)
        graph = [[] for _ in range(n)]
        for route in self.routes:
            first = len(graph)
            for k, stop in enumerate(route.stops):
                graph.append([(self.index[stop], 0.0, None)])  # alight
                graph[self.index[stop]].append((first + k, route.headway / 2, route.line))  # board
                if k > 0:
                    graph[first + k - 1].append((first + k, route.offsets[k] - route.offsets[k - 1], None))
        d = np.hypot(self.xy[:, None, 0] - self.xy[None, :, 0], self.xy[:, None, 1] - self.xy[None, :, 1])
        for a, b in zip(*np.nonzero((d <= TRANSFER) & (d > 0))):
            graph[a].append((int(b), d[a, b] / WALK, None))
        return graph

    def stops_near(self, xy: tuple[float, float], radius: float = TRANSFER) -> list[str]:
        d = np.hypot(self.xy[:, 0] - xy[0], self.xy[:, 1] - xy[1])
        return [self.ids[i] for i in np.nonzero(d <= radius)[0]]

    def lines_near(self, xy: tuple[float, float], radius: float = TRANSFER) -> list[str]:
        return sorted({line for s in self.stops_near(xy, radius) for line in self.lines_at[s]})

    def meeting(self, a: str, b: str, radius: float = TRANSFER) -> tuple[float, float] | None:
        """Where bus lines a and b meet: the middle of their closest pair of stops within radius, or None."""
        sa = [i for i, s in enumerate(self.ids) if a in self.lines_at[s]]
        sb = [i for i, s in enumerate(self.ids) if b in self.lines_at[s]]
        if not sa or not sb:
            return None
        d = np.hypot(self.xy[sa][:, None, 0] - self.xy[sb][None, :, 0], self.xy[sa][:, None, 1] - self.xy[sb][None, :, 1])
        i, j = np.unravel_index(np.argmin(d), d.shape)
        if d[i, j] > radius:
            return None
        return tuple((self.xy[sa[i]] + self.xy[sb[j]]) / 2)

    def bus_trip(self, frm: tuple[float, float], to: tuple[float, float]) -> tuple[float, list[str]]:
        """The fastest bus trip between the stops near two places: seconds and the lines ridden, in order."""
        sources = [self.index[s] for s in self.stops_near(frm)]
        targets = {self.index[s] for s in self.stops_near(to)}
        if not sources or not targets:
            return float("inf"), []
        dist = {s: 0.0 for s in sources}
        prev = {}
        queue = [(0.0, s) for s in sources]
        heapq.heapify(queue)
        while queue:
            d, u = heapq.heappop(queue)
            if d > dist.get(u, float("inf")):
                continue
            if u in targets:
                lines = []
                while u in prev:
                    u, line = prev[u]
                    if line:
                        lines.append(line)
                return d, lines[::-1]
            for v, w, line in self._graph[u]:
                if d + w < dist.get(v, float("inf")):
                    dist[v] = d + w
                    prev[v] = (u, line)
                    heapq.heappush(queue, (d + w, v))
        return float("inf"), []


def share_along(path: list[tuple[float, float]], polylines: list[np.ndarray], radius: float = 200.0,
                skip: float = 200.0, step: float = 25.0) -> float:
    """The share of a polyline that runs within radius of any of the polylines, leaving out skip metres at both ends
    of every section (where a station meets its bus stop on purpose)."""
    segments = [(p[k], p[k + 1]) for p in polylines for k in range(len(p) - 1) if np.any(p[k + 1] != p[k])]
    if not segments:
        return 0.0
    p0 = np.array([a for a, _ in segments])
    v = np.array([b for _, b in segments]) - p0
    length2 = (v ** 2).sum(axis=1)
    points = []
    for a, b in itertools.pairwise(np.asarray(path, dtype=float)):
        length = float(np.hypot(*(b - a)))
        points += [a + (b - a) * u / length for u in np.arange(skip, length - skip + 1e-9, step)]
    if not points:
        return 0.0
    pts = np.array(points)
    t = np.clip(((pts[:, None, :] - p0[None]) * v[None]).sum(axis=2) / length2[None], 0, 1)
    nearest = np.hypot(pts[:, None, 0] - (p0[None, :, 0] + t * v[None, :, 0]),
                       pts[:, None, 1] - (p0[None, :, 1] + t * v[None, :, 1])).min(axis=1)
    return float((nearest <= radius).mean())
