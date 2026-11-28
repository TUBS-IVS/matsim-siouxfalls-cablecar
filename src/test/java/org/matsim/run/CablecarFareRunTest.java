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

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.events.PersonMoneyEvent;
import org.matsim.api.core.v01.events.handler.ActivityStartEventHandler;
import org.matsim.api.core.v01.events.handler.PersonEntersVehicleEventHandler;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.events.handler.TransitDriverStartsEventHandler;
import org.matsim.api.core.v01.events.handler.PersonMoneyEventHandler;
import org.matsim.application.MATSimApplication;
import org.matsim.core.api.experimental.events.EventsManager;
import org.matsim.core.events.EventsUtils;
import org.matsim.core.router.TripStructureUtils;
import org.matsim.core.utils.io.IOUtils;
import org.matsim.vehicles.Vehicle;

/**
 * One iteration of a 1 % sample with the cable car: every pt trip pays the fare exactly once. The base config carries the pt fare of
 * MATSim contrib vsp (module {@code ptFare}); with it on top of the cable car contrib's fare, every pt trip would pay twice.
 *
 * <p>The cable car contrib charges at the first boarding of a trip ({@code reference="trip <n>"}, n the trip number of the person's
 * plan), so a trip that is still running at the end of the simulation has paid but has no row in {@code output_trips.csv.gz}. Such a
 * fare is allowed for the trip after the person's last recorded trip only.
 */
class CablecarFareRunTest {

	private static final String PURPOSE = "pt fare";
	private static final String SURCHARGE_PURPOSE = "cablecar surcharge";
	private static final String L1 = "cc_L1";
	private static final double BASE_FARE = 2.25;
	private static final double SURCHARGE = 0.75;

	@TempDir
	Path tmp;

	@Test
	void l1ChargesTheChangedFareAndOneSurchargeIncludingOnTransfers() throws IOException {
		Path output = run(false);
		checkFares(output, false);
		checkCosts(output, false);
	}

	@Test
	void theReferenceChargesTheChangedFareAndWritesBusCostsWithoutCablecarSupply() throws IOException {
		Path output = run(true);
		checkFares(output, true);
		checkCosts(output, true);
	}

	private Path run(boolean reference) throws IOException {
		Path base = Path.of(RunSiouxFallsCablecar.CONFIG).toAbsolutePath();
		String config = Files.readString(base)
			.replace("name=\"minFare\" value=\"1.5\"", "name=\"minFare\" value=\"" + BASE_FARE + "\"")
			.replace("name=\"fareIntercept\" value=\"1.5\"", "name=\"fareIntercept\" value=\"" + BASE_FARE + "\"");
		for (String input : List.of("network.xml.gz", "population.xml.gz", "facilities.xml.gz", "vehicles.xml",
			"transitSchedule.xml.gz", "Siouxfalls_vehicles.xml")) {
			config = config.replace("value=\"" + input + "\"", "value=\"" + base.resolveSibling(input).toUri() + "\"");
		}
		Path changedBase = Files.writeString(tmp.resolve("base.xml"), config);
		Path yaml = Files.writeString(tmp.resolve("surcharge.yaml"), "cablecar:\n  fare:\n  - cablecarSurcharge: " + SURCHARGE + "\n");
		Path output = tmp.resolve("run");
		List<String> args = new ArrayList<>(List.of("run", "--config", changedBase.toString(), "--yaml", yaml.toString(),
			"--output", output.toString(), "--iterations", "0", "--sample", "0.01", "--runId", "fare",
			"--config:global.numberOfThreads=2"));
		if (reference) {
			args.add("--no-cablecar");
		}
		assertThat(MATSimApplication.execute(RunSiouxFallsCablecar.class, args.toArray(String[]::new))).isZero();
		return output;
	}

	private static void checkCosts(Path output, boolean reference) throws IOException {
		List<String> rows = Files.readAllLines(output.resolve("ITERS/it.0/fare.0.cablecar_costs.csv"));
		assertThat(rows.getFirst()).contains("mode", "line", "total", "fareRevenue");
		assertThat(rows).anyMatch(row -> row.startsWith("bus;Line5;"));
		assertThat(rows.stream().filter(row -> row.startsWith("cablecar;")).toList()).hasSize(reference ? 0 : 1);
	}

	private static void checkFares(Path output, boolean reference) throws IOException {
		Trips trips = readTrips(output.resolve("fare.output_trips.csv.gz"));
		List<PersonMoneyEvent> fares = new ArrayList<>();
		List<PersonMoneyEvent> surcharges = new ArrayList<>();
		Map<Id<Vehicle>, String> transitLines = new HashMap<>();
		Set<Id<Person>> drivers = new HashSet<>();
		Map<Id<Person>, Integer> endedTrips = new HashMap<>();
		Map<String, Set<String>> boardedLines = new HashMap<>();
		EventsManager events = EventsUtils.createEventsManager();
		events.addHandler((TransitDriverStartsEventHandler) event -> {
			transitLines.put(event.getVehicleId(), event.getTransitLineId().toString());
			drivers.add(event.getDriverId());
		});
		events.addHandler((ActivityStartEventHandler) event -> {
			if (!TripStructureUtils.isStageActivityType(event.getActType())) {
				endedTrips.merge(event.getPersonId(), 1, Integer::sum);
			}
		});
		events.addHandler((PersonEntersVehicleEventHandler) event -> {
			String line = transitLines.get(event.getVehicleId());
			Id<Person> person = event.getPersonId();
			if (line != null && !drivers.contains(person)) {
				String key = person + "|" + (endedTrips.getOrDefault(person, 0) + 1);
				boardedLines.computeIfAbsent(key, ignored -> new HashSet<>()).add(line);
			}
		});
		events.addHandler((PersonMoneyEventHandler) event -> {
			assertThat(event.getPurpose()).isIn(PURPOSE, SURCHARGE_PURPOSE);
			(PURPOSE.equals(event.getPurpose()) ? fares : surcharges).add(event);
		});
		EventsUtils.readEvents(events, output.resolve("fare.output_events.xml.gz").toString());

		assertThat(trips.pt).as("pt trips in the run").isNotEmpty();
		assertThat(fares).allSatisfy(e -> assertThat(e.getAmount()).isEqualTo(-BASE_FARE));
		Set<String> paid = new HashSet<>();
		int unfinished = 0;
		for (PersonMoneyEvent fare : fares) {
			String person = fare.getPersonId().toString();
			int trip = tripNumber(fare);
			String key = person + "|" + trip;
			assertThat(paid.add(key)).as("trip %s pays once", key).isTrue();
			if (!trips.pt.contains(key)) {
				assertThat(trips.all).as("trip %s with a fare is not a pt trip", key).doesNotContain(key);
				assertThat(trip).as("trip %s with a fare but no row is the one after the last recorded trip", key)
					.isEqualTo(trips.last.getOrDefault(person, 0) + 1);
				unfinished++;
			}
		}
		assertThat(paid).as("every recorded pt trip pays").containsAll(trips.pt);
		assertThat(unfinished).as("fares of trips still running at the end").isLessThan(trips.pt.size() / 10);
		Set<String> cablecarTrips = new HashSet<>();
		Set<String> transfers = new HashSet<>();
		boardedLines.forEach((trip, lines) -> {
			if (lines.contains(L1)) {
				cablecarTrips.add(trip);
				if (lines.size() > 1 && trips.pt.contains(trip)) {
					transfers.add(trip);
				}
			}
		});
		assertThat(surcharges).allSatisfy(event -> assertThat(event.getAmount()).isEqualTo(-SURCHARGE));
		assertThat(surcharges).extracting(event -> event.getPersonId() + "|" + tripNumber(event))
			.as("one surcharge for each trip that boarded L1").containsExactlyInAnyOrderElementsOf(cablecarTrips);
		if (reference) {
			assertThat(transitLines.values()).noneMatch(line -> line.startsWith("cc_"));
		} else {
			assertThat(transfers).as("completed L1/bus transfers").isNotEmpty();
			assertThat(paid).containsAll(transfers);
		}
	}

	private static int tripNumber(PersonMoneyEvent event) {
		assertThat(event.getReference()).startsWith("trip ");
		return Integer.parseInt(event.getReference().substring("trip ".length()));
	}

	/** The trips of an output_trips.csv.gz: all of them and the pt ones as person|trip_number, and the last trip number per person. */
	private record Trips(Set<String> all, Set<String> pt, Map<String, Integer> last) {
	}

	private static Trips readTrips(Path file) throws IOException {
		Trips trips = new Trips(new HashSet<>(), new HashSet<>(), new HashMap<>());
		try (BufferedReader reader = IOUtils.getBufferedReader(file.toString())) {
			List<String> header = List.of(reader.readLine().split(";"));
			int person = header.indexOf("person");
			int number = header.indexOf("trip_number");
			int mode = header.indexOf("main_mode");
			assertThat(List.of(person, number, mode)).as("columns of " + file).allSatisfy(c -> assertThat(c).isNotNegative());
			for (String line = reader.readLine(); line != null; line = reader.readLine()) {
				String[] row = line.split(";", -1);
				String key = row[person] + "|" + row[number];
				trips.all.add(key);
				if (row[mode].equals("pt")) {
					trips.pt.add(key);
				}
				trips.last.merge(row[person], Integer.parseInt(row[number]), Math::max);
			}
		}
		return trips;
	}
}
