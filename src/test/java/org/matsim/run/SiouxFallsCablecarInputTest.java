/* *********************************************************************** *
 * project: org.matsim.*
 *                                                                         *
 * *********************************************************************** *
 *                                                                         *
 * copyright       : (C) 2026 by the members listed in the COPYING,        *
 *                   LICENSE and WARRANTY file.                            *
 * email           : info at matsim dot org                                *
 *                                                                         *
 * *********************************************************************** *
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *   See also COPYING, LICENSE and WARRANTY file                           *
 *                                                                         *
 * *********************************************************************** */

package org.matsim.run;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.matsim.api.core.v01.Coord;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.Scenario;
import org.matsim.contrib.cablecar.io.CablecarReaderXMLv1;
import org.matsim.contrib.cablecar.specification.CablecarSpecification;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.Line;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.Route;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.RouteStop;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.Station;
import org.matsim.contrib.cablecar.supply.CablecarIds;
import org.matsim.contrib.cablecar.supply.CablecarScenarioValidator;
import org.matsim.contrib.cablecar.supply.CablecarSupplyBuilder;
import org.matsim.core.config.Config;
import org.matsim.core.scenario.ScenarioUtils;
import org.matsim.core.utils.geometry.CoordUtils;
import org.matsim.pt.transitSchedule.api.TransitLine;
import org.matsim.pt.transitSchedule.api.TransitStopFacility;

/** Input tests for the first cable car line of {@code scenarios/cablecar/cablecar.xml} and its variants. */
class SiouxFallsCablecarInputTest {

	private static final Path DIRECTORY = Path.of("scenarios", "cablecar");

	private static final List<String> VARIANTS = List.of("cablecar.xml", "cablecar-mdg.xml", "cablecar-bdg.xml",
		"cablecar-tdg.xml", "cablecar-6seat.xml");

	private static CablecarSpecification read(String file) throws Exception {
		return CablecarReaderXMLv1.read(DIRECTORY.resolve(file).toAbsolutePath().toUri().toURL());
	}

	@Test
	void everyVariantValidatesAndEveryStationHasAccessAndEgressOf60Seconds() throws Exception {
		Config config = RunSiouxFallsCablecar.createConfig("output/test/siouxfalls-variants-test", 0);
		for (String file : VARIANTS) {
			assertThat(Files.readString(DIRECTORY.resolve(file))).as(file)
				.contains("<!DOCTYPE cablecar SYSTEM \"cablecar_v1.dtd\">");
			CablecarSpecification spec = read(file);
			assertThat(CablecarScenarioValidator.validate(config, spec)).as(file).isEmpty();
			assertThat(spec.stations()).as(file).hasSize(3);
			for (Station station : spec.stations()) {
				assertThat(station.accessSeconds()).as(file + " " + station.id()).isEqualTo(60.0);
				assertThat(station.egressSeconds()).as(file + " " + station.id()).isEqualTo(60.0);
			}
		}
	}

	@Test
	void everyVariantHasA60SquareMetreWaitingAreaAtItsBoardingStops() throws Exception {
		for (String file : VARIANTS) {
			for (Route route : read(file).lines().get(0).routes()) {
				// the first and the middle stop of each route board
				assertThat(route.stops().get(0).waitingAreaSquareMeters()).as(file + " " + route.id() + " first").hasValue(60.0);
				assertThat(route.stops().get(1).waitingAreaSquareMeters()).as(file + " " + route.id() + " middle").hasValue(60.0);
			}
		}
	}

	@ParameterizedTest
	@CsvSource({"cablecar.xml, 10, 12, 24", "cablecar-6seat.xml, 6, 8, 12"})
	void theExplicitVariantsHaveTheChosenOperation(String file, int seats, double alighting, double boarding) throws Exception {
		CablecarSpecification spec = read(file);
		Line line = spec.lines().get(0);
		assertThat(line.technology()).isEmpty();
		assertThat(line.id()).isEqualTo("L1");
		assertThat(spec.cabinType(line.cabinTypeId()).capacity()).isEqualTo(seats);
		assertThat(line.sections()).extracting(CablecarSpecification.Section::travelTimeSeconds).containsExactly(268.0, 374.0);
		assertThat(line.sections()).extracting(section -> section.distanceMeters().orElseThrow()).containsExactly(1606.0, 2241.0);
		assertThat(line.routes()).extracting(Route::id).containsExactlyInAnyOrder("SN", "NS");
		for (Route route : line.routes()) {
			assertThat(route.headwaySeconds()).as(route.id()).isEqualTo(12.0);
			assertThat(route.firstDeparture()).isEqualTo(6 * 3600);
			assertThat(route.lastDeparture()).isEqualTo(20 * 3600);
			assertThat(route.stops()).extracting(RouteStop::stationId)
				.containsExactly(route.id().substring(0, 1), "M", route.id().substring(1));
			RouteStop first = route.stops().get(0);
			assertThat(first.alightingClose()).isZero();
			assertThat(first.boardingOpen()).hasValue(0.0);
			assertThat(first.boardingClose()).hasValue(boarding);
			assertThat(first.ropeCoupling()).hasValue(boarding + 4);
			assertThat(first.boardingProfile()).contains("board");
			assertThat(first.alightingProfile()).isEmpty();
			RouteStop middle = route.stops().get(1);
			assertThat(middle.alightingClose()).isEqualTo(alighting);
			assertThat(middle.boardingOpen()).hasValue(alighting);
			assertThat(middle.boardingClose()).hasValue(alighting + boarding);
			assertThat(middle.ropeCoupling()).hasValue(alighting + boarding + 4);
			assertThat(middle.alightingProfile()).contains("alight");
			assertThat(middle.boardingProfile()).contains("board");
			RouteStop last = route.stops().get(2);
			assertThat(last.alightingClose()).isEqualTo(alighting);
			assertThat(last.boardingOpen()).isEmpty();
			assertThat(last.alightingProfile()).contains("alight");
			assertThat(last.boardingProfile()).isEmpty();
			assertThat(last.waitingAreaCapacity()).isEmpty();
			if (seats == 6) {
				assertThat(first.waitingAreaCapacity()).hasValue(200);
				assertThat(middle.waitingAreaCapacity()).hasValue(200);
			}
		}
	}

	@Test
	void theMdgVariantKeepsTheV1TravelTimes() throws Exception {
		CablecarSpecification spec = read("cablecar-mdg.xml");
		Line line = spec.lines().get(0);
		assertThat(line.technology()).contains("MDG");
		// ceil(1606 / 6) and ceil(2241 / 6), the travel times of the v1 file
		assertThat(line.sections()).extracting(CablecarSpecification.Section::travelTimeSeconds).containsExactly(268.0, 374.0);
	}

	@ParameterizedTest
	@CsvSource({"cablecar-bdg.xml, BDG, 230, 321, 34, 52", "cablecar-tdg.xml, TDG, 215, 299, 74, 116"})
	void bdgAndTdgVariantsGiveTheirTravelTimesAndRopeCouplings(String file, String technology, double sm, double mn, double firstRope,
			double middleRope) throws Exception {
		// BDG: ceil(1606 / 7) and ceil(2241 / 7); TDG: ceil(1606 / 7.5) and ceil(2241 / 7.5)
		// windows: first stop boards 0 to B with the rope at B + 4; middle stop alights 0 to A, boards A to A + B, rope at A + B + 4
		CablecarSpecification spec = read(file);
		Line line = spec.lines().get(0);
		assertThat(line.technology()).contains(technology);
		assertThat(line.sections()).extracting(CablecarSpecification.Section::travelTimeSeconds).containsExactly(sm, mn);
		for (Route route : line.routes()) {
			assertThat(route.stops().get(0).ropeCoupling()).as(file + " " + route.id() + " first").hasValue(firstRope);
			assertThat(route.stops().get(1).ropeCoupling()).as(file + " " + route.id() + " middle").hasValue(middleRope);
		}
	}

	@Test
	void l1ConnectsToThePlannedBusStopsInBothDirections() {
		Config config = RunSiouxFallsCablecar.createConfig("output/test/siouxfalls-input-test", 0);
		Scenario scenario = ScenarioUtils.loadScenario(config);
		CablecarSupplyBuilder.addCablecars(scenario);
		double walk = config.transitRouter().getMaxBeelineWalkConnectionDistance();

		checkConnection(scenario, walk, "S", new Coord(681360, 4822060), "Line5", "41_1");
		checkConnection(scenario, walk, "S", new Coord(681360, 4822060), "Line5_r", "44_5");
		checkConnection(scenario, walk, "M", new Coord(681220, 4823660), "Line3", "27_5");
		checkConnection(scenario, walk, "M", new Coord(681220, 4823660), "Line3_r", "32_1");
		checkConnection(scenario, walk, "N", new Coord(681150, 4825900), "Line2", "11_5");
		checkConnection(scenario, walk, "N", new Coord(681150, 4825900), "Line2_r", "9_1");
	}

	private static void checkConnection(Scenario scenario, double walk, String station, Coord expectedCoord,
		String lineId, String stopId) {
		var schedule = scenario.getTransitSchedule();
		var links = scenario.getNetwork().getLinks();
		TransitLine bus = schedule.getTransitLines().get(Id.create(lineId, TransitLine.class));
		assertThat(bus).as("bus line %s at station %s", lineId, station).isNotNull();
		TransitStopFacility stop = schedule.getFacilities().get(Id.create(stopId, TransitStopFacility.class));
		assertThat(stop).as("bus stop %s at station %s", stopId, station).isNotNull();
		assertThat(links).as("network link of bus stop %s", stopId).containsKey(stop.getLinkId());
		assertThat(bus.getRoutes().values()).as("scheduled service of %s at %s", lineId, stopId)
			.anyMatch(route -> !route.getDepartures().isEmpty() && route.getStop(stop) != null);

		for (String direction : List.of("SN", "NS")) {
			TransitStopFacility facility = schedule.getFacilities().get(CablecarIds.facility(direction, station));
			assertThat(facility).as("L1 facility at %s in direction %s", station, direction).isNotNull();
			assertThat(facility.getCoord()).isEqualTo(expectedCoord);
			assertThat(links).as("access link of L1 facility %s", facility.getId()).containsKey(facility.getLinkId());
			assertThat(CoordUtils.calcEuclideanDistance(stop.getCoord(), facility.getCoord()))
				.as("walking distance between %s and %s", facility.getId(), stopId).isLessThanOrEqualTo(walk);
			var transfers = schedule.getMinimalTransferTimes();
			assertThat(transfers.get(stop.getId(), facility.getId(), 0.0))
				.as("configured transfer from %s to %s", stopId, facility.getId()).isGreaterThanOrEqualTo(60.0);
			assertThat(transfers.get(facility.getId(), stop.getId(), 0.0))
				.as("configured transfer from %s to %s", facility.getId(), stopId).isGreaterThanOrEqualTo(60.0);
		}
	}
}
