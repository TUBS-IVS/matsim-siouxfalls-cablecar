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
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.matsim.api.core.v01.events.PersonMoneyEvent;
import org.matsim.api.core.v01.events.handler.TransitDriverStartsEventHandler;
import org.matsim.api.core.v01.events.handler.PersonMoneyEventHandler;
import org.matsim.application.MATSimApplication;
import org.matsim.core.api.experimental.events.EventsManager;
import org.matsim.core.events.EventsUtils;
import org.matsim.core.utils.io.IOUtils;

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

	@TempDir
	Path tmp;

	@Test
	void everyPtTripPaysTheFareExactlyOnce() throws IOException {
		Path output = tmp.resolve("run");
		int code = MATSimApplication.execute(RunSiouxFallsCablecar.class, "run", "--output", output.toString(), "--iterations", "0",
			"--sample", "0.01", "--runId", "fare", "--config:global.numberOfThreads=2");
		assertThat(code).isZero();
		checkFares(output);
	}

	/** The comparison base: no cable car supply, but the same fare (once per pt trip) and the cost analysis of the bus lines. */
	@Test
	void theBaseWithoutCablecarChargesTheFareOnceAndWritesTheCosts() throws IOException {
		Path output = tmp.resolve("base");
		int code = MATSimApplication.execute(RunSiouxFallsCablecar.class, "run", "--no-cablecar", "--output", output.toString(),
			"--iterations", "0", "--sample", "0.01", "--runId", "fare", "--config:global.numberOfThreads=2");
		assertThat(code).isZero();

		checkFares(output);
		List<String> cablecarLines = new ArrayList<>();
		EventsManager events = EventsUtils.createEventsManager();
		events.addHandler((TransitDriverStartsEventHandler) e -> {
			if (e.getTransitLineId().toString().startsWith("cc_")) {
				cablecarLines.add(e.getTransitLineId().toString());
			}
		});
		EventsUtils.readEvents(events, output.resolve("fare.output_events.xml.gz").toString());
		assertThat(cablecarLines).as("cable car services in the base").isEmpty();

		Path costs = output.resolve("ITERS/it.0/fare.0.cablecar_costs.csv");
		assertThat(costs).as("cost file of the base").isRegularFile();
		try (BufferedReader reader = IOUtils.getBufferedReader(costs.toString())) {
			assertThat(reader.readLine()).as("header of the cost file").isNotBlank();
			assertThat(reader.readLine()).as("a bus line in the cost file").isNotNull();
		}
	}

	private static void checkFares(Path output) throws IOException {

		Trips trips = readTrips(output.resolve("fare.output_trips.csv.gz"));
		List<PersonMoneyEvent> fares = new ArrayList<>();
		Set<String> purposes = new HashSet<>();
		EventsManager events = EventsUtils.createEventsManager();
		events.addHandler((PersonMoneyEventHandler) event -> {
			purposes.add(event.getPurpose());
			if (PURPOSE.equals(event.getPurpose())) {
				fares.add(event);
			}
		});
		EventsUtils.readEvents(events, output.resolve("fare.output_events.xml.gz").toString());

		assertThat(trips.pt).as("pt trips in the run").isNotEmpty();
		assertThat(fares).allSatisfy(e -> assertThat(e.getAmount()).isEqualTo(-1.5));
		Set<String> paid = new HashSet<>();
		int unfinished = 0;
		for (PersonMoneyEvent fare : fares) {
			String person = fare.getPersonId().toString();
			int trip = Integer.parseInt(fare.getReference().substring("trip ".length()));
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
		// no money event of another fare module
		assertThat(purposes).containsOnly(PURPOSE);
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
