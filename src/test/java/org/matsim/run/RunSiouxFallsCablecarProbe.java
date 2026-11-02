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

import org.matsim.api.core.v01.Scenario;
import org.matsim.application.MATSimApplication;
import org.matsim.core.config.Config;

/**
 * {@link RunSiouxFallsCablecar} without the simulation: it runs the command line through {@link MATSimApplication#execute}, that is the
 * whole setup of {@code MATSimApplication.call()} (config file, {@code prepareConfig}, {@code --yaml}, {@code --config:} overrides,
 * {@code --iterations}, {@code --output}, {@code --runId}), and stops before the scenario is loaded or, with {@link #scenario}, after
 * {@code prepareScenario}. Public, because {@code MATSimApplication} creates it by reflection.
 */
public class RunSiouxFallsCablecarProbe extends RunSiouxFallsCablecar {

	private static Config config;
	private static Scenario scenario;
	private static boolean loadScenario;
	private static boolean loadPlans;

	private static final class Stopped extends RuntimeException {
		Stopped() {
			super("stopped by the probe", null, false, false);
		}
	}

	/** The config the runner would simulate with. */
	static Config config(String... args) {
		run(false, false, args);
		return config;
	}

	/** The scenario after {@code prepareScenario}; {@code withPlans} false loads no persons. */
	static Scenario scenario(boolean withPlans, String... args) {
		run(true, withPlans, args);
		return scenario;
	}

	private static void run(boolean withScenario, boolean withPlans, String... args) {
		config = null;
		scenario = null;
		loadScenario = withScenario;
		loadPlans = withPlans;
		try {
			MATSimApplication.execute(RunSiouxFallsCablecarProbe.class, args.clone());
			throw new AssertionError("the probe did not stop the run");
		} catch (Stopped expected) {
			// the setup is done
		}
	}

	@Override
	protected Scenario createScenario(Config c) {
		config = c;
		if (!loadScenario) {
			throw new Stopped();
		}
		if (!loadPlans) {
			c.plans().setInputFile(null);
		}
		return super.createScenario(c);
	}

	@Override
	protected void prepareScenario(Scenario s) {
		super.prepareScenario(s);
		scenario = s;
		throw new Stopped();
	}
}
