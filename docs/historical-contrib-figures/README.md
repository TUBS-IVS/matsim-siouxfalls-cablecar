# Historical figures from the cable car contrib

These figures and notes were published in the contrib at commit `04d442d`.
The [first-line study](../siouxfalls-cablecar-first-line.md) presents the later
v2 reference results at iteration 500. The earlier figures are retained here
with their original run context where documented.

## Alignment and access

![Cable car alignment on the Sioux Falls network](siouxfalls-line.png)

![Transfer modes by boarding and alighting station](siouxfalls-transfers.png)

The study documents the three-station alignment, feeder stops and transfer
patterns on the first-line page. The contrib documented a bus stop within
100 m of every station and a maximum beeline transfer distance of 300 m.

## Cabin operation and ridership

![Five consecutive cabin visits at station S](../img/station-visit.png)

The overlapping windows in this evening-peak figure show boarding at two
cabins at once. The windows are 24 s long and open every 12 s. For the
reference line, two directions of 710 s and a 12 s headway give 118.3 cabins
in service. From 06:00 to the last arrival at 20:11:50 this gives about
1,680 cabin-hours per day.

![Historical ridership by iteration](ridership-iterations.png)

![Space-time diagram of all cabins in the evening peak, brightness by occupancy](space-time.png)

*Space-time diagram of all cabins in the evening peak. The brightness of a cabin shows its occupancy.*

The diagram draws the cabin runs of the evening peak from the trajectories file of iteration 100 of a run of the Sioux Falls study, each as a line over time and position along the line. The occupancy comes from the `cablecarStopVisitClosed` events.

## Stress run

![Stop chart of boarding stop M, route NS, Sioux Falls stress run](stop-chart-siouxfalls-stress.png)

The chart shows stop M, route NS, of a stress run of the Sioux Falls study: line L1, 2-seat cabins every 60 s, iteration 100.

## Reading the results

These charts are drawn from iteration 100 of a run of the Sioux Falls study. The cabin, the headway and the service times of that run are placeholders.

![LOS shares per station and direction, whole day and peak hour, Sioux Falls study](los-overview.png)

*Waiting-time LOS shares at every boarding station and direction, with the area grade.*

For each boarding station and direction, two bars show the shares of waits per Flesser grade: one for the whole day (`losA` to `losF`) and one for the peak hour (`peakLosA` to `peakLosF`), both over trips under 60 min. Next to the bars, the chart gives the number of boardings, the mean, P95 and maximum wait, and the grade of the waiting area per person (`areaLos`). In this run every wait is in grade A: nobody waits longer than 2 s.

![Queue entries per minute against nominal and achieved service rate at station S](arrivals-capacity.png)

*Queue entries per minute at station S, against the nominal and the achieved service rate.*

Per minute at station S, the bars are the people who enter the queue (λ, `queueEntries`) and the line is the boardings started (achieved μ, `servicesStarted`). The horizontal rule is the nominal service rate μ (`nominalMu`), which is 50 persons per minute for this line. Here the line follows the bars: everybody starts boarding in the minute they arrive, because arrivals stay well below the nominal rate. Where arrivals exceed what the station boards, the line stays below the bars and a queue builds.

The script that draws these figures also draws the waits of every passenger by queue-entry minute (`waits-by-minute`) and a heatmap of the mean wait per minute and station (`wait-heatmap`). Both show only zeros in this run, so they are not part of the documentation; they become useful in a run with queues.

The original analysis notes set a target of zero agents entering the queue
at or after the service cutoff in the final iteration of the 500-iteration study.

## Historical input example

The following annotated L1 input was used to explain the file format. See
the [current study configuration](../../scenarios/cablecar/) for the active inputs.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE cablecar SYSTEM "cablecar_v1.dtd">
<cablecar>
	<!-- A cabin type: an id and the number of seats. -->
	<cabinType id="cabin10" capacity="10"/>

	<!-- Service time profiles: the time in seconds that one person needs to board or to alight. -->
	<serviceTimeProfile id="board" type="triangular" min="1.0" mode="1.4" max="2.0"/>
	<serviceTimeProfile id="alight" type="triangular" min="0.6" mode="0.9" max="1.2"/>

	<!-- Stations: x and y are in the scenario's coordinate system, here EPSG:26914. -->
	<station id="S" name="South" x="681360" y="4822060"/>
	<station id="M" name="Middle" x="681220" y="4823660"/>
	<station id="N" name="North" x="681150" y="4825900"/>

	<line id="L1" cabinType="cabin10">
		<!-- Sections: the travel time in whole seconds and the operational distance in meters. -->
		<section id="SM" from="S" to="M" travelTimeSeconds="268" distanceMeters="1606"/>
		<section id="MN" from="M" to="N" travelTimeSeconds="374" distanceMeters="2241"/>

		<!-- A route is one direction. The first cabin leaves S (its boarding close) at 06:00:00, then
		     one every 12 s until 20:00:00. All offsets are seconds after the cabin's arrival. -->
		<route id="SN" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="12">
			<!-- First station: boarding only, from 0 s to 24 s. Rope coupling at 28 s. -->
			<stop station="S" boardingOpen="0" boardingClose="24" ropeCoupling="28" boardingProfile="board"
				  waitingAreaSquareMeters="60"/>
			<!-- Middle station: alighting until 12 s, boarding from 12 s to 36 s, rope coupling at 40 s. -->
			<stop station="M" alightingClose="12" boardingOpen="12" boardingClose="36" ropeCoupling="40"
				  alightingProfile="alight" boardingProfile="board" waitingAreaSquareMeters="60"/>
			<!-- Last station: alighting only, so no boarding attributes. -->
			<stop station="N" alightingClose="12" alightingProfile="alight"/>
		</route>
		<!-- The opposite direction uses the same sections. -->
		<route id="NS" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="12">
			<stop station="N" boardingOpen="0" boardingClose="24" ropeCoupling="28" boardingProfile="board"
				  waitingAreaSquareMeters="60"/>
			<stop station="M" alightingClose="12" boardingOpen="12" boardingClose="36" ropeCoupling="40"
				  alightingProfile="alight" boardingProfile="board" waitingAreaSquareMeters="60"/>
			<stop station="S" alightingClose="12" alightingProfile="alight"/>
		</route>
	</line>
</cablecar>
```

Reading the example:

- A 10-seat cabin every 12 s gives a nominal capacity of 3,000 persons per hour and direction.
- The boarding windows fit a full cabin: 10 seats × 2.0 s longest boarding = 20 s, and the windows last 24 s. With a cabin every 12 s, two cabins board at the same time, see [Parallel boarding](https://github.com/TUBS-IVS/matsim-cablecar/blob/main/docs/model.md#parallel-boarding).
- `firstDeparture` and `lastDeparture` are the departures that passengers see at the first station, that is its boarding close.
- At the first station the alighting window is empty (`alightingClose` is left out, its default is 0). At the last station boarding is off.
- The file has no `geoAnchor` and no geometry. The coordinate system of the scenario can be transformed to WGS84, and the sections are drawn as straight lines.
- The waiting area is given at the stops that board. It is the area of that station and direction, and areas of different directions are never added up.
