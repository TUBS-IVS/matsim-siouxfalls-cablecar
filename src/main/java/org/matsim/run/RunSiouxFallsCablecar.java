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

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URL;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

import ch.sbb.matsim.config.SBBTransitConfigGroup;
import ch.sbb.matsim.config.SwissRailRaptorConfigGroup;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.dataformat.yaml.YAMLMapper;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.Scenario;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Population;
import org.matsim.application.MATSimApplication;
import org.matsim.contrib.cablecar.Cablecar;
import org.matsim.contrib.cablecar.config.CablecarConfigGroup;
import org.matsim.contrib.cablecar.service.KeyedRandomDurationSource;
import org.matsim.contrib.cablecar.supply.CablecarSupplyBuilder;
import org.matsim.core.config.Config;
import org.matsim.core.config.ConfigAliases;
import org.matsim.core.config.ConfigGroup;
import org.matsim.core.config.ConfigReader;
import org.matsim.core.config.ConfigUtils;
import org.matsim.core.config.groups.ScoringConfigGroup.ModeParams;
import org.matsim.core.controler.Controler;
import org.matsim.core.utils.io.IOUtils;
import org.matsim.pt.config.TransitConfigGroup.TransitRoutingAlgorithmType;
import org.matsim.vehicles.VehicleCapacity;
import org.matsim.vehicles.VehicleType;
import picocli.CommandLine;

/**
 * Runs the Sioux Falls 2026 scenario with an urban cable car, as a {@link MATSimApplication}: the command {@code run} with
 * {@code --config}, {@code --output}, {@code --iterations}, {@code --runId}, {@code --yaml} and
 * {@code --config:<module>.<param>=<value>} of MATSimApplication, plus {@code --cablecar} (or {@code --no-cablecar}, the comparison
 * base without cable car supply but with the same fare and cost analysis), {@code --plans} and {@code --sample}.
 *
 * <pre>
 * java -jar matsim-siouxfalls-cablecar-*-runner.jar run --output output/run1 --iterations 500
 * </pre>
 *
 * <p>The config. {@code --config} is the base config of Sioux Falls 2026 ({@link #CONFIG}, from the git submodule
 * {@code scenarios/siouxfalls-2026}). {@link #prepareConfig} reads it again into a config with the cable car groups, reads the cable car
 * part {@link #CABLECAR_CONFIG} on top and transfers the flat fare from {@code ptFare} to the cable car contrib for billing.
 * It sets the cable car file of {@code --cablecar}, SwissRailRaptor routing, {@code cablecar} as deterministic service mode, {@code --plans} and {@code --sample}.
 * MATSimApplication applies {@code --yaml}, the {@code --config:} overrides, {@code --iterations}, {@code --output} and {@code --runId}
 * afterwards. {@link #prepareScenario} draws the sample and adds the cable car supply, {@link #prepareControler} installs the cable car
 * ({@link Cablecar#install}, with its pt fare).
 *
 * <p>Checks, so that nothing is silently ignored or replaced: {@code --output} and {@code --iterations} are required; an unknown
 * argument fails (MATSimApplication); a {@code --config:} override or a {@code --yaml} value that an option sets afterwards fails
 * ({@code controller.lastIteration}, {@code controller.outputDirectory}, {@code controller.runId} with {@code --runId},
 * {@code cablecar.cablecarFile}); a {@code --yaml} key that the config does not know fails, and so does a {@code --yaml} file without
 * a value; a config file that sets {@code cablecar.cablecarFile} fails. A failure gives a non-zero exit code.
 */
@CommandLine.Command(name = "RunSiouxFallsCablecar", header = ":: Sioux Falls 2026 with a cable car ::", version = "2026.3",
	showDefaultValues = true,
	description = {"", "The Sioux Falls 2026 scenario with an urban cable car. Use \"run\" to run it."},
	footer = "--output and --iterations are required. --config is the base config of Sioux Falls 2026; the runner imports its flat ptFare"
		+ " for billing by the cable car contrib and reads " + RunSiouxFallsCablecar.CABLECAR_CONFIG + " on top of it (the cable car and its fare)."
		+ " The word run may be left out.")
public class RunSiouxFallsCablecar extends MATSimApplication {

	/** The base config of Sioux Falls 2026, in the git submodule, relative to the repository root. */
	public static final String CONFIG = "scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/config.xml";

	/** The cable car part of the config, read on top of the base config. */
	public static final String CABLECAR_CONFIG = "scenarios/cablecar/config-cablecar.xml";

	/** The default cable car file, the reference variant of the first line. */
	public static final String CABLECAR = "scenarios/cablecar/cablecar.xml";

	/** The config module of the base's pt fare (MATSim contrib vsp), which the runner removes. */
	static final String BASE_FARE_MODULE = "ptFare";

	private static final Logger LOG = LogManager.getLogger(RunSiouxFallsCablecar.class);

	@CommandLine.Option(names = "--cablecar", paramLabel = "<file>", description = "Cable car file (variants"
		+ " next to scenarios/cablecar/cablecar.xml: cablecar-mdg.xml, cablecar-bdg.xml, cablecar-tdg.xml, cablecar-6seat.xml)."
		+ " Relative to the working directory. Default " + CABLECAR + ". Excludes --no-cablecar.")
	private String cablecarFile;

	@CommandLine.Option(names = "--no-cablecar", description = "Run without a cable car: the comparison base of the variants. The fare"
		+ " (cablecar module, parameter set fare) and the cost analysis stay, so its cablecar_costs.csv is comparable. Excludes --cablecar.")
	private boolean noCablecar;

	@CommandLine.Option(names = "--plans", paramLabel = "<file>", description = "Input plans file, overrides plans.inputPlansFile."
		+ " Relative to the working directory.")
	private String plans;

	@CommandLine.Option(names = "--sample", paramLabel = "<f>", description = "Run a population sample f in [0.001, 1]: keeps a person with"
		+ " a keyed draw on global.randomSeed, sets the flow and storage capacity factors and cablecar.sampleSize to f, scales the seats"
		+ " and standing room of the bus vehicle types by f (rounded, at least 1; the cable car cabins keep theirs) and, below 1,"
		+ " switches swissRailRaptor.useCapacityConstraints off unless --config: sets it.")
	private Double sample;

	@CommandLine.Spec
	private CommandLine.Model.CommandSpec spec;

	/** The base config of Sioux Falls 2026 is the default of {@code --config}. */
	public RunSiouxFallsCablecar() {
		configPath = CONFIG;
	}

	/** Runs the command line; {@code run} is added when it is missing. Exits the JVM with a non-zero code on a failure. */
	public static void main(String[] args) {
		MATSimApplication.runWithDefaults(RunSiouxFallsCablecar.class, args);
	}

	/**
	 * Checks the options, refuses {@code --config:} overrides and {@code --yaml} values that an option would replace or that the config
	 * does not know, and returns the config of the run (see the class comment).
	 */
	@Override
	protected Config prepareConfig(Config loaded) {
		if (output == null) {
			throw new IllegalArgumentException("--output <dir> is required");
		}
		if (iterations < 0) {
			throw new IllegalArgumentException(matched("--iterations") ? "--iterations must be >= 0, but is " + iterations
				: "--iterations <n> is required");
		}
		if (noCablecar && cablecarFile != null) {
			throw new IllegalArgumentException("--cablecar and --no-cablecar exclude each other");
		}
		if (sample != null && !CablecarConfigGroup.isValidSampleSize(sample)) {
			throw new IllegalArgumentException("--sample must lie in [" + CablecarConfigGroup.MIN_SAMPLE_SIZE + ", 1], but is " + sample);
		}
		rejectReplacedOverrides(spec.commandLine().getParseResult().unmatched());
		Config config = createConfig(loaded.getContext(), noCablecar ? null : absolute(cablecarFile == null ? CABLECAR : cablecarFile),
			absolute(plans), sample);
		if (yamlFilename != null) {
			checkYaml(config, yamlFilename);
		}
		return config;
	}

	private boolean matched(String option) {
		return spec.commandLine().getParseResult().hasMatchedOption(option);
	}

	/**
	 * The option that sets {@code module.param} after the {@code --yaml} file and the {@code --config:} overrides, or null:
	 * {@code --iterations} and {@code --output}, which are required, {@code --runId} if it is given, and {@code --cablecar}, which has
	 * a default.
	 */
	private String replacingOption(String module, String param) {
		if (module.equals(CablecarConfigGroup.GROUP_NAME) && param.equals("cablecarFile")) {
			return "--cablecar";
		}
		if (!module.equals("controller") && !module.equals("controler")) {
			return null;
		}
		return switch (param) {
			case "lastIteration" -> "--iterations";
			case "outputDirectory" -> "--output";
			case "runId" -> runId != null ? "--runId" : null;
			default -> null;
		};
	}

	/**
	 * Refuses a {@code --config:} override that an option replaces: MATSimApplication applies {@code --iterations}, {@code --output}
	 * and {@code --runId} after the overrides, and the cable car file is the one of {@code --cablecar}.
	 */
	private void rejectReplacedOverrides(List<String> unmatched) {
		for (String arg : unmatched) {
			String key;
			if (arg.startsWith("--config:")) {
				key = arg.substring("--config:".length());
			} else if (arg.startsWith("-c:")) {
				key = arg.substring("-c:".length());
			} else {
				continue;
			}
			key = key.split("=", 2)[0];
			int dot = key.indexOf('.');
			String option = dot < 0 ? null : replacingOption(key.substring(0, dot), key.substring(dot + 1));
			if (option != null) {
				throw new IllegalArgumentException(arg + " would be replaced by " + option + "; use " + option + " instead");
			}
		}
	}

	/**
	 * Checks the {@code --yaml} file against the config before MATSimApplication applies it: every module, parameter set and parameter
	 * must exist in the config, the file must hold at least one value, and it must not set a value that an option replaces. A typo
	 * would otherwise create a new module or parameter set and change nothing.
	 */
	private void checkYaml(Config config, String file) {
		JsonNode root;
		try {
			root = new YAMLMapper().readTree(IOUtils.getBufferedReader(IOUtils.resolveFileOrResource(file)));
		} catch (IOException e) {
			throw new UncheckedIOException("Cannot read the yaml file " + file, e);
		}
		List<String> unknown = new ArrayList<>();
		int values = 0;
		ConfigAliases aliases = new ConfigAliases();
		if (root != null && root.isObject()) {
			for (Iterator<Map.Entry<String, JsonNode>> it = root.properties().iterator(); it.hasNext(); ) {
				Map.Entry<String, JsonNode> module = it.next();
				ConfigGroup group = config.getModules().get(aliases.resolveAlias(module.getKey(), new ArrayDeque<>()));
				if (group == null) {
					unknown.add(module.getKey() + (module.getKey().equals(BASE_FARE_MODULE)
						? " (removed by the runner: the fare is the cablecar module's parameter set fare)" : " (no such module)"));
				} else {
					values += checkYamlGroup(module.getValue(), group, module.getKey(), unknown);
				}
			}
		}
		if (!unknown.isEmpty()) {
			throw new IllegalArgumentException("The yaml file " + file + " has keys that the config does not know: " + unknown);
		}
		if (values == 0) {
			throw new IllegalArgumentException("The yaml file " + file + " holds no config value");
		}
	}

	/** Checks the keys of {@code node} against {@code group} as {@code ApplicationUtils.applyConfigUpdate} applies them; returns the values. */
	private int checkYamlGroup(JsonNode node, ConfigGroup group, String path, List<String> unknown) {
		int values = 0;
		for (Iterator<Map.Entry<String, JsonNode>> it = node.properties().iterator(); it.hasNext(); ) {
			Map.Entry<String, JsonNode> field = it.next();
			String key = field.getKey();
			JsonNode value = field.getValue();
			if (value.isArray() && value.isEmpty()) {
				// an empty list sets nothing
				continue;
			}
			if (value.isArray() && allObjects(value)) {
				ConfigGroup template = parameterSet(group, key);
				if (template == null) {
					unknown.add(path + "." + key + " (no such parameter set)");
					continue;
				}
				for (int i = 0; i < value.size(); i++) {
					values += checkYamlGroup(value.get(i), template, path + "." + key + "[" + i + "]", unknown);
				}
			} else if (!group.getParams().containsKey(key)) {
				unknown.add(path + "." + key);
			} else {
				String option = replacingOption(group.getName(), key);
				if (option != null) {
					throw new IllegalArgumentException("The yaml file sets " + path + "." + key + ", which " + option
						+ " replaces; use " + option + " instead");
				}
				values++;
			}
		}
		return values;
	}

	private static boolean allObjects(JsonNode array) {
		for (JsonNode element : array) {
			if (!element.isObject()) {
				return false;
			}
		}
		return true;
	}

	/** A parameter set of the type in {@code group}, the first existing one or a new one; null if the group has no such type. */
	private static ConfigGroup parameterSet(ConfigGroup group, String type) {
		if (!group.getParameterSets(type).isEmpty()) {
			return group.getParameterSets(type).iterator().next();
		}
		try {
			ConfigGroup created = group.createParameterSet(type);
			// the plain ConfigGroup accepts any type; a typed group that falls back to it does not know the type
			return created.getClass() == ConfigGroup.class && group.getClass() != ConfigGroup.class ? null : created;
		} catch (RuntimeException e) {
			return null;
		}
	}

	/** Logs the mode constants and the pt fare of the run, then loads the scenario. */
	@Override
	protected Scenario createScenario(Config config) {
		Map<String, Double> constants = new TreeMap<>();
		for (ModeParams params : config.scoring().getModes().values()) {
			constants.put(params.getMode(), params.getConstant());
		}
		CablecarConfigGroup.FareParameterSet fare = ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getFareParameters();
		LOG.info("Mode constants of the run: {}; pt fare {} per trip, cable car surcharge {} (module cablecar)", constants,
			fare.getFare(), fare.getCablecarSurcharge());
		return super.createScenario(config);
	}

	/** Draws the sample and scales the bus vehicle types; then adds the cable car supply. */
	@Override
	protected void prepareScenario(Scenario scenario) {
		applyToScenario(scenario, noCablecar, sample);
	}

	@Override
	protected void prepareControler(Controler controler) {
		Cablecar.install(controler);
	}

	/** {@code --cablecar} and {@code --plans} against the working directory: MATSim would resolve them against the config file. */
	private static String absolute(String path) {
		return path == null ? null : Path.of(path).toAbsolutePath().toString();
	}

	/**
	 * The config of the default command line with the reference cable car file, the output directory and the last iteration; for
	 * tests and scripts.
	 */
	public static Config createConfig(String output, int iterations) {
		Config config = createConfig(IOUtils.resolveFileOrResource(CONFIG), absolute(CABLECAR), null, null);
		config.controller().setOutputDirectory(output);
		config.controller().setLastIteration(iterations);
		return config;
	}

	/**
	 * The base config file without its {@code ptFare} module, then {@link #CABLECAR_CONFIG}, the cable car file, SwissRailRaptor
	 * routing, {@code cablecar} as deterministic service mode, {@code plans} and the sample.
	 */
	private static Config createConfig(URL base, String cablecarFile, String plans, Double sample) {
		Config config = ConfigUtils.createConfig(new CablecarConfigGroup(), new SBBTransitConfigGroup());
		new ConfigReader(config).parse(base);
		config.setContext(base);
		ConfigGroup baseCablecar = config.getModules().get("cablecar");
		if (baseCablecar != null && !baseCablecar.getParameterSets(CablecarConfigGroup.FareParameterSet.TYPE).isEmpty()) {
			throw new IllegalArgumentException("The base config " + base + " has a cablecar module with a fare parameter set;"
				+ " use ptFare in the base and set study overrides in --yaml.");
		}
		URL cablecarConfig = IOUtils.resolveFileOrResource(CABLECAR_CONFIG);
		new ConfigReader(config).parse(cablecarConfig);
		CablecarConfigGroup cablecar = ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class);
		if (cablecar.getCablecarFile() != null && !cablecar.getCablecarFile().isBlank()) {
			throw new IllegalArgumentException("The config files set cablecar.cablecarFile to " + cablecar.getCablecarFile()
				+ "; the runner takes the cable car file from --cablecar. Remove the parameter from " + base + " or " + cablecarConfig);
		}
		transferBaseFare(config, cablecar.getFareParameters());
		if (cablecarFile != null) {
			cablecar.setCablecarFile(cablecarFile);
		}
		ConfigUtils.addOrGetModule(config, SBBTransitConfigGroup.class).setDeterministicServiceModes(Set.of("cablecar"));
		config.transit().setRoutingAlgorithmType(TransitRoutingAlgorithmType.SwissRailRaptor);
		// registered, so that a --config:swissRailRaptor.* override finds its module (the config file need not list it)
		ConfigUtils.addOrGetModule(config, SwissRailRaptorConfigGroup.class);
		if (plans != null) {
			config.plans().setInputFile(plans);
		}
		if (sample != null) {
			applySample(config, sample);
		}
		return config;
	}

	/** Transfers the VSP flat fare before MATSimApplication applies the study's overrides. */
	private static void transferBaseFare(Config config, CablecarConfigGroup.FareParameterSet fare) {
		ConfigGroup module = config.getModules().get(BASE_FARE_MODULE);
		if (module == null) {
			throw new IllegalArgumentException("Missing ptFare module in " + config.getContext());
		}
		checkFareKeys(module, Set.of("applyUpperBound", "upperBoundFactor"));
		if (!"false".equalsIgnoreCase(module.getValue("applyUpperBound"))) {
			throw new IllegalArgumentException("ptFare.applyUpperBound must be false for a flat fare per trip");
		}

		ConfigGroup rule = onlyFareSet(module, "ptFareCalculationDistanceBased");
		checkFareKeys(rule, Set.of("minFare", "description", "order", "transactionPartner"));
		ConfigGroup band = onlyFareSet(rule, "distanceClassLinearFare");
		checkFareKeys(band, Set.of("maxDistance", "fareSlope", "fareIntercept"));
		if (!band.getParameterSets().isEmpty()) {
			throw new IllegalArgumentException("Unsupported ptFare.distanceClassLinearFare parameter sets: " + band.getParameterSets().keySet());
		}
		if (fareNumber(band, "maxDistance") != Double.POSITIVE_INFINITY) {
			throw new IllegalArgumentException("ptFare.maxDistance must be Infinity to cover every trip");
		}
		if (fareNumber(band, "fareSlope") != 0) {
			throw new IllegalArgumentException("ptFare.fareSlope must be zero for a flat fare");
		}
		fare.setFare(Math.max(fareNumber(rule, "minFare"), fareNumber(band, "fareIntercept")));
		fare.setTransactionPartner(rule.getValue("transactionPartner"));
		config.removeModule(BASE_FARE_MODULE);
	}

	private static ConfigGroup onlyFareSet(ConfigGroup group, String type) {
		var sets = group.getParameterSets(type);
		if (sets.size() != 1 || group.getParameterSets().size() != 1) {
			throw new IllegalArgumentException("ptFare requires exactly one " + type + " in " + group.getName()
				+ ", found " + sets.size() + " with parameter set types " + group.getParameterSets().keySet());
		}
		return sets.iterator().next();
	}

	private static void checkFareKeys(ConfigGroup group, Set<String> supported) {
		for (String key : group.getParams().keySet()) {
			if (!supported.contains(key)) {
				throw new IllegalArgumentException("Unsupported ptFare parameter " + group.getName() + "." + key);
			}
		}
	}

	private static double fareNumber(ConfigGroup group, String key) {
		// VSP initializes the distance class parameters and minFare to zero.
		String raw = group.getParams().getOrDefault(key, "0");
		double value;
		try {
			value = Double.parseDouble(raw);
		} catch (NumberFormatException e) {
			throw new IllegalArgumentException("Invalid ptFare." + key + ": " + raw, e);
		}
		if (value < 0 || Double.isNaN(value) || (Double.isInfinite(value) && !key.equals("maxDistance"))) {
			throw new IllegalArgumentException("Invalid ptFare." + key + ": " + raw);
		}
		return value;
	}

	/**
	 * The sample size f in the config: flow and storage capacity factors f and {@code cablecar.sampleSize} f. Below 1 capacity learning
	 * is switched off, because it does not support scaled vehicles with companions; a {@code --config:} override is applied
	 * afterwards, so an explicit {@code true} stays and the validator refuses the run.
	 */
	private static void applySample(Config config, double f) {
		config.qsim().setFlowCapFactor(f);
		config.qsim().setStorageCapFactor(f);
		ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).setSampleSize(f);
		SwissRailRaptorConfigGroup raptor = ConfigUtils.addOrGetModule(config, SwissRailRaptorConfigGroup.class);
		if (f < 1 && raptor.isUseCapacityConstraints()) {
			raptor.setUseCapacityConstraints(false);
			LOG.info("Sample {}: swissRailRaptor.useCapacityConstraints set to false, capacity learning on scaled vehicles is not supported"
				+ " (a --config: override of it is applied afterwards)", f);
		}
	}

	/**
	 * With a {@code sample} it keeps the share of the persons of {@link #keepSample} and scales the transit vehicle types of the schedule
	 * by it, before the cable car supply adds the cable car types, which keep their capacity; then it adds the cable car supply.
	 */
	static void applyToScenario(Scenario scenario, boolean noCablecar, Double sample) {
		if (sample != null) {
			keepSample(scenario.getPopulation(), sample, scenario.getConfig().global().getRandomSeed());
			scaleVehicleTypes(scenario, sample);
		}
		if (noCablecar) {
			LOG.info("--no-cablecar: no cable car supply; the fare and the cost analysis of the cablecar module stay");
		} else {
			CablecarSupplyBuilder.addCablecars(scenario);
		}
	}

	/**
	 * Keeps a person if a keyed uniform draw of the seed and the person id is below f, and removes the others. The draw does not depend on
	 * the order of the population or on the other persons, and it is the draw of the base runner, so a sample keeps the same persons as
	 * the base run with the same sample size and seed. The kept share is f with the usual binomial spread.
	 *
	 * @return the number of persons kept
	 */
	static int keepSample(Population population, double f, long seed) {
		List<Id<Person>> remove = new ArrayList<>();
		for (Id<Person> id : population.getPersons().keySet()) {
			if (KeyedRandomDurationSource.uniform(seed, "sample|" + id) >= f) {
				remove.add(id);
			}
		}
		remove.forEach(population::removePerson);
		LOG.info("Sample {}: kept {} persons, removed {}", f, population.getPersons().size(), remove.size());
		return population.getPersons().size();
	}

	/**
	 * Multiplies seats and standing room of every transit vehicle type by f, rounded and at least 1 (a room of 0 stays 0). Types of
	 * the cable car supply are not in the schedule's vehicles at this point.
	 */
	static void scaleVehicleTypes(Scenario scenario, double f) {
		for (VehicleType type : scenario.getTransitVehicles().getVehicleTypes().values()) {
			VehicleCapacity capacity = type.getCapacity();
			int seats = scaled(capacity.getSeats(), f);
			int standing = scaled(capacity.getStandingRoom(), f);
			LOG.info("Sample {}: vehicle type {} seats {} -> {}, standing room {} -> {}", f, type.getId(), capacity.getSeats(), seats,
				capacity.getStandingRoom(), standing);
			if (seats == 0 && standing == 0) {
				LOG.warn("Sample {}: vehicle type {} has no seats and no standing room left", f, type.getId());
			}
			capacity.setSeats(seats);
			capacity.setStandingRoom(standing);
		}
	}

	private static int scaled(int value, double f) {
		return value == 0 ? 0 : Math.max(1, (int) Math.round(value * f));
	}
}
