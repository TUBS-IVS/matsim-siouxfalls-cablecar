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

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.matsim.api.core.v01.Scenario;
import org.matsim.contrib.cablecar.io.CablecarReaderXMLv1;
import org.matsim.contrib.cablecar.specification.CablecarSpecification;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.Line;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.Route;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.RouteStop;
import org.matsim.contrib.cablecar.specification.CablecarSpecification.Station;
import org.matsim.contrib.cablecar.supply.CablecarScenarioValidator;
import org.matsim.contrib.cablecar.supply.CablecarSupplyBuilder;
import org.matsim.core.config.Config;
import org.matsim.core.scenario.ScenarioUtils;
import org.matsim.core.utils.geometry.CoordUtils;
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

	@Test
	void theSixSeatVariantHasTheChosenOperation() throws Exception {
		CablecarSpecification spec = read("cablecar-6seat.xml");
		Line line = spec.lines().get(0);
		assertThat(line.technology()).isEmpty();
		assertThat(spec.cabinType(line.cabinTypeId()).capacity()).isEqualTo(6);
		assertThat(line.sections()).extracting(CablecarSpecification.Section::travelTimeSeconds).containsExactly(268.0, 374.0);
		assertThat(line.routes()).hasSize(2);
		for (Route route : line.routes()) {
			assertThat(route.headwaySeconds()).as(route.id()).isEqualTo(12.0);
			RouteStop first = route.stops().get(0);
			assertThat(first.alightingClose()).isZero();
			assertThat(first.boardingOpen()).hasValue(0.0);
			assertThat(first.boardingClose()).hasValue(12.0);
			assertThat(first.ropeCoupling()).hasValue(16.0);
			assertThat(first.boardingProfile()).contains("board");
			assertThat(first.alightingProfile()).isEmpty();
			RouteStop middle = route.stops().get(1);
			assertThat(middle.alightingClose()).isEqualTo(8.0);
			assertThat(middle.boardingOpen()).hasValue(8.0);
			assertThat(middle.boardingClose()).hasValue(20.0);
			assertThat(middle.ropeCoupling()).hasValue(24.0);
			assertThat(middle.alightingProfile()).contains("alight");
			assertThat(middle.boardingProfile()).contains("board");
			RouteStop last = route.stops().get(2);
			assertThat(last.alightingClose()).isEqualTo(8.0);
			assertThat(last.boardingOpen()).isEmpty();
			assertThat(last.alightingProfile()).contains("alight");
			assertThat(last.boardingProfile()).isEmpty();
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
	@CsvSource({"cablecar-bdg.xml, 230, 321, 34, 52", "cablecar-tdg.xml, 215, 299, 74, 116"})
	void bdgAndTdgVariantsGiveTheirTravelTimesAndRopeCouplings(String file, double sm, double mn, double firstRope,
			double middleRope) throws Exception {
		// BDG: ceil(1606 / 7) and ceil(2241 / 7); TDG: ceil(1606 / 7.5) and ceil(2241 / 7.5)
		// windows: first stop boards 0 to B with the rope at B + 4; middle stop alights 0 to A, boards A to A + B, rope at A + B + 4
		CablecarSpecification spec = read(file);
		Line line = spec.lines().get(0);
		assertThat(line.sections()).extracting(CablecarSpecification.Section::travelTimeSeconds).containsExactly(sm, mn);
		for (Route route : line.routes()) {
			assertThat(route.stops().get(0).ropeCoupling()).as(file + " " + route.id() + " first").hasValue(firstRope);
			assertThat(route.stops().get(1).ropeCoupling()).as(file + " " + route.id() + " middle").hasValue(middleRope);
		}
	}

	@Test
	void addCablecarsPassesOnTheBaseScenarioAndEveryStationHasABusStopWithinWalkingDistance() {
		Config config = RunSiouxFallsCablecar.createConfig("output/test/siouxfalls-input-test", 0);
		Scenario scenario = ScenarioUtils.loadScenario(config);

		CablecarSupplyBuilder.addCablecars(scenario);

		CablecarSpecification spec = (CablecarSpecification) scenario.getScenarioElement(CablecarSpecification.ELEMENT_NAME);
		double walk = config.transitRouter().getMaxBeelineWalkConnectionDistance();
		assertThat(spec.stations()).hasSize(3);
		for (Station station : spec.stations()) {
			List<String> busStops = new ArrayList<>();
			for (TransitStopFacility stop : scenario.getTransitSchedule().getFacilities().values()) {
				if (stop.getId().toString().startsWith("cc_")) {
					continue;
				}
				double distance = CoordUtils.calcEuclideanDistance(stop.getCoord(),
					new org.matsim.api.core.v01.Coord(station.x(), station.y()));
				if (distance <= walk) {
					busStops.add(stop.getId() + " (" + Math.round(distance) + " m)");
				}
			}
			System.out.println("Station " + station.id() + " has bus stops within " + walk + " m: " + busStops);
			assertThat(busStops).as("bus stops within %.0f m of station %s", walk, station.id()).isNotEmpty();
		}
	}
}
