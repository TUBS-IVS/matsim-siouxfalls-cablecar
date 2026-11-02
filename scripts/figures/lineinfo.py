"""The cable car line the figures draw, derived from the run's output_cablecar.xml and the analysis files of one iteration.

output_cablecar.xml is the specification of the run with the technology presets expanded, so it has the v1 attributes
(headwaySeconds, travelTimeSeconds, boardingOpen, ...) whichever file the run was started with.

Nothing here names a station, a route or a cabin. The spec gives the routes (in file order), the stations along them,
the sections, the windows and the operating hours; the stations CSV and the per-minute queue file give the strongest
stops and the focus (the stop and the minute of the largest queue). The module needs no matplotlib, so a spec can be
tried on its own: Line(runio.cablecar_spec(path)).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

# Windows around the focus minute and the day axes of the figures
SPACE_TIME_HALF_MIN = 10  # space-time diagram: focus minute -10 .. +10 min
WAITS_BEFORE_MIN, WAITS_AFTER_MIN = 50, 40  # waits and arrivals: focus minute -50 .. +40, within the operating hours
AFTER_LAST_DEPARTURE_MIN = 30  # the day axes end half an hour after the last departure: the queue can outlast it
# Map window: the stations plus a margin of MARGIN_SHARE of the line length, at least MARGIN_MIN_M metres
MARGIN_SHARE, MARGIN_MIN_M = 0.30, 900.0

_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def number_word(n: int) -> str:
    """The English word of a small number, the digits of a large one."""
    return _WORDS[n] if 0 <= n < len(_WORDS) else str(n)


class SpecError(ValueError):
    """The spec cannot be drawn, or it does not belong to the run."""


@dataclass(frozen=True)
class Focus:
    """The stop and the minute the single-station figures look at."""
    station: str
    route: str
    minute: int  # minute of the day
    waiting: int  # the largest queue at that stop; 0 when no boarding stop ever queues
    queueing: int  # number of boarding stops that ever queue ...
    stops: int  # ... out of this many
    fallback: bool  # no stop ever queues: the stop with the most boardings, at its minute with the most queue entries


class Line:
    """The first line of a spec: its routes in file order (any number), the stations along the first route, its boarding
    stops (the stops with a boardingOpen, the definition of samples.py)."""

    def __init__(self, spec: dict):
        if not spec["lines"]:
            raise SpecError("the spec has no <line>")
        self.spec = spec
        self.info = spec["lines"][0]
        self.id = self.info["id"]
        self.routes = list(self.info["routes"])
        if not self.routes:
            raise SpecError(f"line {self.id} has no <route>")
        for route in self.routes:
            if len(self.route_stations(route)) < 2:
                raise SpecError(f"route {route} needs at least two stops")
        # the stations along the first route; every route has to stay on them
        self.stations = self.route_stations(self.routes[0])
        for route in self.routes[1:]:
            stray = [s for s in self.route_stations(route) if s not in self.stations]
            if stray:
                raise SpecError(f"route {route} stops at {', '.join(stray)}, which the first route {self.routes[0]} "
                                f"does not serve; the figures place the stations along the first route")
        for station in self.stations:
            if station not in spec["stations"]:
                raise SpecError(f"route {self.routes[0]} stops at {station}, which the spec does not define")
        # a stop boards if it has a boardingOpen, as in samples.facilities
        self.boarding = [(stop["station"], route) for route in self.routes
                         for stop in spec["routes"][route]["stops"] if "boardingOpen" in stop]
        if not self.boarding:
            raise SpecError(f"no stop of line {self.id} boards (a <stop> with boardingOpen)")
        # metres along the first route, and its length
        self.positions = {self.stations[0]: 0.0}
        for a, b, section in self.sections():
            self.positions[b] = self.positions[a] + section["distance"]
        self.length = self.positions[self.stations[-1]]
        cabin = self.info["cabinType"]
        if cabin not in spec["capacity"]:
            raise SpecError(f"line {self.id} uses the cabin type {cabin!r}, which the spec does not define")
        self.capacity = spec["capacity"][cabin]

    # -- what the spec says ------------------------------------------------------------------------------------------

    def route_stations(self, route: str) -> list[str]:
        """The station ids of a route in stop order."""
        return [stop["station"] for stop in self.spec["routes"][route]["stops"]]

    def arrow(self, route: str) -> str:
        """The direction of a route from its first and last station, e.g. 'S → N'."""
        stations = self.route_stations(route)
        return f"{stations[0]} → {stations[-1]}"

    def destination(self, route: str) -> str:
        return self.route_stations(route)[-1]

    def headway(self, route: str) -> float:
        return self.spec["routes"][route]["headway"]

    def headway_text(self) -> str:
        """The headway of the routes in seconds: one number when they agree, else both."""
        return " / ".join(f"{h:g}" for h in dict.fromkeys(self.headway(r) for r in self.routes))

    def stop(self, station: str, route: str) -> dict:
        """The attributes of the <stop> of a route at a station."""
        return next(s for s in self.spec["routes"][route]["stops"] if s["station"] == station)

    def windows(self, station: str, route: str) -> tuple[float, float, float, float]:
        """alightingClose, boardingOpen, boardingClose and ropeCoupling of a boarding stop in seconds.

        Absent attributes mean what the Java reader makes of them: no alighting window, rope coupling at the close.
        """
        stop = self.stop(station, route)
        close = float(stop["boardingClose"])
        return (float(stop.get("alightingClose", 0.0)), float(stop["boardingOpen"]), close,
                float(stop.get("ropeCoupling", close)))

    def ride_time(self, a: str, b: str) -> float:
        """Seconds from reaching station a to leaving the cabin at b, on the route that runs from a to b.

        Half the headway until a cabin departs (with overlapping windows the head boards the cabin that closes first
        when both doors are free), the rope coupling after the close at a, the sections, the stay at every station in
        between until its rope coupling, and half the alighting window at b.
        """
        for route in self.routes:
            stations = self.route_stations(route)
            if (a, route) in self.boarding and b in stations and stations.index(a) < stations.index(b):
                break
        else:
            raise SpecError(f"no route of line {self.id} runs from {a} to {b}")
        i, j = stations.index(a), stations.index(b)
        _, _, close, rope = self.windows(a, route)
        seconds = self.headway(route) / 2 + rope - close
        times = {frozenset((x, y)): section["time"] for x, y, section in self.sections()}
        seconds += sum(times[frozenset((stations[k], stations[k + 1]))] for k in range(i, j))
        seconds += sum(self.windows(stations[k], route)[3] for k in range(i + 1, j))
        return seconds + float(self.stop(b, route).get("alightingClose", 0.0)) / 2

    def area_text(self) -> str | None:
        """The waiting area of the boarding stops, e.g. '60 m²' (None if the spec sets none)."""
        areas = [float(self.stop(s, r)["waitingAreaSquareMeters"]) for s, r in self.boarding
                 if "waitingAreaSquareMeters" in self.stop(s, r)]
        return " / ".join(f"{a:g}" for a in dict.fromkeys(areas)) + " m²" if areas else None

    def sections(self) -> list[tuple[str, str, dict]]:
        """The sections along the first route as (from station, to station, section).

        A section serves both directions, so it is found whichever way it is written in the spec.
        """
        found = []
        for a, b in zip(self.stations, self.stations[1:]):
            for sid in self.info["sections"]:
                section = self.spec["sections"][sid]
                if (section["frm"], section["to"]) in ((a, b), (b, a)):
                    found.append((a, b, section))
                    break
            else:
                raise SpecError(f"line {self.id} has no section between {a} and {b}")
        return found

    @property
    def hours(self) -> tuple[int, int]:
        """The day axes of the figures in minutes: the first departure to half an hour after the last."""
        first = min(self.spec["routes"][r]["first"] for r in self.routes)
        last = max(self.spec["routes"][r]["last"] for r in self.routes)
        return int(first // 60), math.ceil(last / 60) + AFTER_LAST_DEPARTURE_MIN

    # -- windows ----------------------------------------------------------------------------------------------------

    def space_time_window(self, focus: Focus) -> tuple[int, int]:
        """The space-time diagram around the focus minute, in seconds."""
        return (focus.minute - SPACE_TIME_HALF_MIN) * 60, (focus.minute + SPACE_TIME_HALF_MIN) * 60

    def waits_window(self, focus: Focus) -> tuple[int, int]:
        """The waits and arrivals figures around the focus minute, in minutes, within the operating hours."""
        lo, hi = self.hours
        return max(focus.minute - WAITS_BEFORE_MIN, lo), min(focus.minute + WAITS_AFTER_MIN, hi)

    def map_window(self, aspect: float) -> tuple[float, float, float, float]:
        """x0, x1, y0, y1 of the map detail: the stations plus a margin, widened to the width/height of the axes."""
        xs = [self.spec["stations"][s]["x"] for s in self.stations]
        ys = [self.spec["stations"][s]["y"] for s in self.stations]
        margin = max(MARGIN_SHARE * self.length, MARGIN_MIN_M)
        x0, x1, y0, y1 = min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin
        width, height = x1 - x0, y1 - y0
        if width / height < aspect:
            x0, x1 = x0 - (height * aspect - width) / 2, x1 + (height * aspect - width) / 2
        else:
            y0, y1 = y0 - (width / aspect - height) / 2, y1 + (width / aspect - height) / 2
        return x0, x1, y0, y1

    # -- what the run says -------------------------------------------------------------------------------------------

    def check(self, stations: pd.DataFrame) -> None:
        """Raise a SpecError unless the stations CSV has a row for every boarding stop of the line."""
        have = set(zip(stations.station, stations.route))
        missing = [f"{station} {route}" for station, route in self.boarding if (station, route) not in have]
        if missing:
            raise SpecError(f"the stations CSV has no row for {', '.join(missing)}")

    def facilities(self, stations: pd.DataFrame) -> dict[tuple[str, str], str]:
        """The stop facility id of every boarding stop (station, route), from the stations CSV."""
        ids = {(s, r): f for s, r, f in zip(stations.station, stations.route, stations.stopFacility)}
        return {stop: ids[stop] for stop in self.boarding}

    def _boarding_rows(self, stations: pd.DataFrame) -> list:
        """The stations CSV rows of the boarding stops, in boarding order."""
        by_stop = {(r.station, r.route): r for r in stations.itertuples(index=False)}
        return [by_stop[stop] for stop in self.boarding]

    def strong(self, stations: pd.DataFrame) -> list[tuple[str, str]]:
        """The two boarding stops with the most boardings, the earlier queue peak first."""
        rows = self._boarding_rows(stations)
        top = sorted(rows, key=lambda r: -r.boardings)[:2]  # the sort is stable: ties keep the boarding order
        top.sort(key=lambda r: r.peakHourStart if pd.notna(r.peakHourStart) else math.inf)
        return [(r.station, r.route) for r in top]

    def focus(self, stations: pd.DataFrame, queue: pd.DataFrame) -> Focus:
        """The boarding stop with the largest queue (ties: more boardings) and the minute of that queue.

        If no boarding stop ever queues, the stop with the most boardings and its minute with the most queue entries.
        """
        rows = self._boarding_rows(stations)
        queueing = [r for r in rows if r.maxWaiting > 0]
        fallback = not queueing
        if fallback:
            best = max(rows, key=lambda r: r.boardings)  # max keeps the first of equals: the boarding order
            if best.boardings <= 0:
                raise SpecError("nobody boards at any stop of the line, so there is no focus")
        else:
            best = max(queueing, key=lambda r: (r.maxWaiting, r.boardings))
        own = queue[(queue.station == best.station) & (queue.route == best.route)]
        if own.empty:
            raise SpecError(f"the per-minute queue file has no row for {best.station} {best.route}")
        column = "queueEntries" if fallback else "maxWaiting"
        minute = int(own.loc[own[column].idxmax(), "minute"])
        return Focus(best.station, best.route, minute, int(best.maxWaiting), len(queueing), len(rows), fallback)
