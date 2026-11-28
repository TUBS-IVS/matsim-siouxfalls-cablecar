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
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import ch.sbb.matsim.config.SBBTransitConfigGroup;
import ch.sbb.matsim.config.SwissRailRaptorConfigGroup;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.Scenario;
import org.matsim.api.core.v01.population.Population;
import org.matsim.application.MATSimApplication;
import org.matsim.contrib.cablecar.config.CablecarConfigGroup;
import org.matsim.contrib.cablecar.specification.CablecarSpecification;
import org.matsim.contrib.cablecar.supply.CablecarScenarioValidator;
import org.matsim.contrib.cablecar.supply.ValidationProblem;
import org.matsim.contrib.cablecar.supply.ValidationProblem.Code;
import org.matsim.core.config.Config;
import org.matsim.core.config.ConfigGroup;
import org.matsim.core.config.ConfigUtils;
import org.matsim.core.config.groups.ControllerConfigGroup.CompressionType;
import org.matsim.core.controler.OutputDirectoryHierarchy.OverwriteFileSetting;
import org.matsim.core.population.PopulationUtils;
import org.matsim.pt.config.TransitConfigGroup.TransitRoutingAlgorithmType;
import org.matsim.vehicles.VehicleType;

/**
 * The command line of the MATSimApplication runner. Most tests go through {@link RunSiouxFallsCablecarProbe}, which runs the whole setup
 * of {@code MATSimApplication} and stops before the simulation.
 */
class RunSiouxFallsCablecarTest {

	private static final String SIOUX_FALLS = RunSiouxFallsCablecar.CONFIG;

	@TempDir
	Path tmp;

	/** The {@code run} command, the required options and {@code extra}. */
	private static String[] args(String... extra) {
		List<String> args = new ArrayList<>(List.of("run", "--output", "o", "--iterations", "0"));
		args.addAll(List.of(extra));
		return args.toArray(new String[0]);
	}

	private static Config config(String... extra) {
		return RunSiouxFallsCablecarProbe.config(args(extra));
	}

	@Test
	void helpPrintsTheOptionsAndDoesNotRun() {
		Path output = tmp.resolve("must-not-exist");
		PrintStream original = System.out;
		ByteArrayOutputStream captured = new ByteArrayOutputStream();
		System.setOut(new PrintStream(captured, true, StandardCharsets.UTF_8));
		int code;
		try {
			code = MATSimApplication.execute(RunSiouxFallsCablecar.class, "--help", "--output", output.toString(), "--iterations", "0");
		} finally {
			System.setOut(original);
		}
		String text = captured.toString(StandardCharsets.UTF_8);
		assertThat(code).isZero();
		assertThat(text).contains("--config", "--output", "--iterations", "--cablecar", "--no-cablecar", "--yaml", "--plans", "--runId",
			"--sample", "--config:", "run", "--output and --iterations are required", "ptFare", "scenarios/cablecar/config-cablecar.xml");
		assertThat(Files.exists(output)).isFalse();
	}

	@Test
	void unknownArgumentFailsAndDoesNotRun() throws Exception {
		Path output = tmp.resolve("must-not-exist");
		assertThat(exitCodeOfMain("--bogus", "--output", output.toString(), "--iterations", "0")).isNotZero();
		assertThat(Files.exists(output)).isFalse();
	}

	@Test
	void outputAndIterationsAreRequired() {
		assertThatThrownBy(() -> RunSiouxFallsCablecarProbe.config("run", "--iterations", "0"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("--output");
		assertThatThrownBy(() -> RunSiouxFallsCablecarProbe.config("run", "--output", "o"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("--iterations");
	}

	@Test
	void theDefaultConfigIsSiouxFallsWithWhatTheCableCarNeeds() {
		Config config = config();

		assertThat(config.getContext().toString()).endsWith("scenarios/siouxfalls-2026/scenarios/siouxfalls-2026/config.xml");
		assertThat(ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getCablecarFile())
			.isEqualTo(Path.of("scenarios/cablecar/cablecar.xml").toAbsolutePath().toString());
		assertThat(ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getWriteAnalysisInterval()).isEqualTo(10);
		assertThat(config.transit().getRoutingAlgorithmType()).isEqualTo(TransitRoutingAlgorithmType.SwissRailRaptor);
		assertThat(ConfigUtils.addOrGetModule(config, SBBTransitConfigGroup.class).getDeterministicServiceModes()).containsExactly("cablecar");
		assertThat(config.getModules().get(CablecarConfigGroup.GROUP_NAME)).isInstanceOf(CablecarConfigGroup.class);
		assertThat(config.getModules().get(SwissRailRaptorConfigGroup.GROUP)).isInstanceOf(SwissRailRaptorConfigGroup.class);
	}

	@Test
	void yamlSetsTheModeConstants() throws Exception {
		Path yaml = tmp.resolve("run7.yaml");
		Files.writeString(yaml, String.join("\n",
			"scoring:",
			"  scoringParameters:",
			"  - modeParams:",
			"    - mode: car",
			"      constant: -0.19211930109292855",
			"    - mode: pt",
			"      constant: -0.04074454530231969",
			"    - mode: walk",
			"      constant: 0.0", ""));
		Config config = config("--yaml", yaml.toString());

		assertThat(config.scoring().getModes().get("car").getConstant()).isEqualTo(-0.19211930109292855);
		assertThat(config.scoring().getModes().get("pt").getConstant()).isEqualTo(-0.04074454530231969);
		assertThat(config.scoring().getModes().get("walk").getConstant()).isEqualTo(0.0);
	}

	@Test
	void noCablecarAddsNoSupplyAndKeepsTheFare() {
		Scenario scenario = RunSiouxFallsCablecarProbe.scenario(false, args("--no-cablecar"));
		Config config = RunSiouxFallsCablecarProbe.config(args("--no-cablecar", "--sample", "0.05"));
		CablecarConfigGroup group = ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class);

		assertThat(scenario.getScenarioElement(CablecarSpecification.ELEMENT_NAME)).isNull();
		assertThat(scenario.getTransitSchedule().getTransitLines().keySet().stream().map(Object::toString)).noneMatch(l -> l.startsWith("cc_"));
		assertThat(group.getCablecarFile()).isNull();
		assertThat(group.getFareParameters().getFare()).isEqualTo(releaseFare());
		assertThat(group.getSampleSize()).isEqualTo(0.05);
		assertThat(config.getModules()).doesNotContainKey(RunSiouxFallsCablecar.BASE_FARE_MODULE);
	}

	@Test
	void cablecarAndNoCablecarExcludeEachOther() {
		assertThatThrownBy(() -> RunSiouxFallsCablecarProbe.config(args("--cablecar", "c.xml", "--no-cablecar")))
			.hasMessageContaining("exclude each other");
	}

	@Test
	void theCableCarSupplyIsAdded() {
		Scenario scenario = RunSiouxFallsCablecarProbe.scenario(false, args());

		assertThat(scenario.getScenarioElement(CablecarSpecification.ELEMENT_NAME)).isNotNull();
	}

	@Test
	void configOverridesApply() {
		Config config = config("--config:global.numberOfThreads=8", "--config:qsim.numberOfThreads=1");

		assertThat(config.global().getNumberOfThreads()).isEqualTo(8);
		assertThat(config.qsim().getNumberOfThreads()).isEqualTo(1);
	}

	/** A base config with a cablecar fare would lose to the overlay's fare without notice: the runner refuses it. */
	@Test
	void aBaseConfigWithACablecarFareIsRefused() throws IOException {
		Path file = tmp.resolve("fare-config.xml");
		Files.writeString(file, String.join("\n", "<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
			"<!DOCTYPE config SYSTEM \"http://www.matsim.org/files/dtd/config_v2.dtd\">", "<config>", "\t<module name=\"cablecar\">",
			"\t\t<parameterset type=\"fare\">", "\t\t\t<param name=\"fare\" value=\"2.0\" />", "\t\t</parameterset>", "\t</module>", "</config>", ""));
		assertThatThrownBy(() -> RunSiouxFallsCablecarProbe.config("run", "--config", file.toString(), "--output", tmp.resolve("out").toString(),
			"--iterations", "0")).isInstanceOf(IllegalArgumentException.class).hasMessageContaining("cablecar module with a fare");
	}

	/** An own --config is the base: the runner removes its ptFare module, keeps the rest and reads the cable car part on top. */
	@Test
	void anOwnConfigFileIsTheBase() throws IOException {
		Path file = tmp.resolve("own-config.xml");
		Files.writeString(file, String.join("\n", "<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
			"<!DOCTYPE config SYSTEM \"http://www.matsim.org/files/dtd/config_v2.dtd\">", "<config>",
			"\t<module name=\"controller\">", "\t\t<param name=\"writeEventsInterval\" value=\"7\" />",
			"\t\t<param name=\"compressionType\" value=\"zst\" />", "\t</module>",
			FLAT_FARE, "</config>", ""));
		Config own = RunSiouxFallsCablecarProbe.config("run", "--config", file.toString(), "--output", tmp.resolve("out").toString(),
			"--iterations", "2");

		assertThat(own.getContext().toString()).endsWith("own-config.xml");
		assertThat(own.controller().getWriteEventsInterval()).isEqualTo(7);
		assertThat(own.controller().getCompressionType()).isEqualTo(CompressionType.zst);
		assertThat(own.controller().getLastIteration()).isEqualTo(2);
		assertThat(own.getModules()).doesNotContainKey("ptFare");
		assertThat(ConfigUtils.addOrGetModule(own, CablecarConfigGroup.class).getFareParameters().getFare()).isEqualTo(3.75);
		assertThat(ConfigUtils.addOrGetModule(own, CablecarConfigGroup.class).getWriteAnalysisInterval()).isEqualTo(10);

		// the static helper of the input tests builds the config of the default command line
		Config helper = RunSiouxFallsCablecar.createConfig(tmp.resolve("out").toString(), 0);
		assertThat(helper.controller().getCompressionType()).isEqualTo(CompressionType.gzip);
		assertThat(helper.controller().getOverwriteFileSetting()).isEqualTo(OverwriteFileSetting.deleteDirectoryIfExists);
		assertThat(helper.controller().getOutputDirectory()).isEqualTo(tmp.resolve("out").toString());
		assertThat(helper.transit().getRoutingAlgorithmType()).isEqualTo(TransitRoutingAlgorithmType.SwissRailRaptor);
		assertThat(helper.getModules()).doesNotContainKey("ptFare");
	}

	private static final String FLAT_FARE = """
		<module name="ptFare">
			<param name="applyUpperBound" value="false" />
			<parameterset type="ptFareCalculationDistanceBased">
				<param name="minFare" value="2.25" />
				<param name="transactionPartner" value="test operator" />
				<parameterset type="distanceClassLinearFare">
					<param name="maxDistance" value="Infinity" />
					<param name="fareSlope" value="0" />
					<param name="fareIntercept" value="3.75" />
				</parameterset>
			</parameterset>
		</module>
		""";

	private Path baseWithFare(String module) throws IOException {
		Path path = tmp.resolve("base.xml");
		Files.writeString(path, """
			<?xml version="1.0" encoding="UTF-8"?>
			<!DOCTYPE config SYSTEM "http://www.matsim.org/files/dtd/config_v2.dtd">
			<config>
			""" + module + "</config>");
		return path;
	}

	@Test
	void flatFareUsesTheHigherOfMinimumAndInterceptAndKeepsTheOperator() throws IOException {
		Path path = baseWithFare(FLAT_FARE);
		CablecarConfigGroup.FareParameterSet fare = ConfigUtils.addOrGetModule(config("--config", path.toString()),
			CablecarConfigGroup.class).getFareParameters();
		assertThat(fare.getFare()).isEqualTo(3.75);
		assertThat(fare.getTransactionPartner()).isEqualTo("test operator");

		baseWithFare(FLAT_FARE.replace("2.25", "4.25"));
		assertThat(ConfigUtils.addOrGetModule(config("--config", path.toString()), CablecarConfigGroup.class)
			.getFareParameters().getFare()).isEqualTo(4.25);
	}

	@Test
	void aStudyCanOverrideTheInheritedFareAndAddASurcharge() throws IOException {
		Path base = baseWithFare(FLAT_FARE);
		Path variant = yaml("cablecar:", "  fare:", "  - fare: 0.0", "    cablecarSurcharge: 0.75");
		CablecarConfigGroup.FareParameterSet fare = ConfigUtils.addOrGetModule(
			config("--config", base.toString(), "--yaml", variant.toString()), CablecarConfigGroup.class).getFareParameters();
		assertThat(fare.getFare()).isZero();
		assertThat(fare.getCablecarSurcharge()).isEqualTo(0.75);
		assertThat(fare.getTransactionPartner()).isEqualTo("test operator");
	}

	@Test
	void incompatibleBaseFaresIdentifyTheOffendingParameter() throws IOException {
		for (var change : List.of(
			List.of("false", "true", "applyUpperBound"),
			List.of("Infinity", "1000", "maxDistance"),
			List.of("\"0\"", "\"0.12\"", "fareSlope"),
			List.of("3.75", "NaN", "fareIntercept"),
			List.of("2.25", "-1", "minFare"),
			List.of("transactionPartner", "fareZoneShp", "fareZoneShp"),
			List.of("ptFareCalculationDistanceBased", "ptFareCalculationFareZoneBased", "ptFareCalculationFareZoneBased"),
			List.of("</module>", "<parameterset type=\"ptFareCalculationDistanceBased\" /></module>", "ptFareCalculationDistanceBased"),
			List.of("distanceClassLinearFare", "futureClass", "futureClass"))) {
			Path file = baseWithFare(FLAT_FARE.replace(change.get(0), change.get(1)));
			assertThatThrownBy(() -> config("--config", file.toString())).as(change.toString())
				.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("ptFare").hasMessageContaining(change.get(2));
		}
		Path missing = baseWithFare("");
		assertThatThrownBy(() -> config("--config", missing.toString())).hasMessageContaining("ptFare");
	}

	/** Expected charge from the published base config, before the application reads the study overlay. */
	private static double releaseFare() {
		ConfigGroup module = ConfigUtils.loadConfig(SIOUX_FALLS).getModules().get("ptFare");
		ConfigGroup rule = module.getParameterSets("ptFareCalculationDistanceBased").iterator().next();
		ConfigGroup band = rule.getParameterSets("distanceClassLinearFare").iterator().next();
		return Math.max(Double.parseDouble(rule.getParams().getOrDefault("minFare", "0")),
			Double.parseDouble(band.getParams().getOrDefault("fareIntercept", "0")));
	}

	/** The base config has the pt fare of MATSim contrib vsp (module ptFare); the runner removes it, the cable car contrib charges. */
	@Test
	void theBaseFareModuleIsRemovedAndTheCablecarFareApplies() {
		Config base = ConfigUtils.loadConfig(RunSiouxFallsCablecar.CONFIG);
		assertThat(base.getModules()).as("the base config has the vsp pt fare").containsKey("ptFare");

		Config config = config();

		assertThat(config.getModules()).doesNotContainKey("ptFare");
		CablecarConfigGroup.FareParameterSet fare = ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getFareParameters();
		assertThat(fare.getFare()).isEqualTo(releaseFare());
		assertThat(fare.getCablecarSurcharge()).isZero();
	}

	@Test
	void aYamlForTheRemovedFareModuleIsRejected() throws IOException {
		Path file = yaml("ptFare:", "  applyUpperBound: true");

		assertThatThrownBy(() -> config("--yaml", file.toString())).isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("ptFare").hasMessageContaining("removed by the runner");
	}

	@Test
	void theCablecarSurchargeCanBeSetByYaml() throws IOException {
		Path file = yaml("cablecar:", "  fare:", "  - cablecarSurcharge: 0.5");

		Config config = config("--yaml", file.toString());

		CablecarConfigGroup.FareParameterSet fare = ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getFareParameters();
		assertThat(fare.getFare()).isEqualTo(releaseFare());
		assertThat(fare.getCablecarSurcharge()).isEqualTo(0.5);
	}

	@Test
	void aConfigFileThatSetsTheCablecarFileIsRejected() throws IOException {
		Path file = tmp.resolve("with-file.xml");
		Files.writeString(file, String.join("\n", "<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
			"<!DOCTYPE config SYSTEM \"http://www.matsim.org/files/dtd/config_v2.dtd\">", "<config>",
			"\t<module name=\"cablecar\">", "\t\t<param name=\"cablecarFile\" value=\"other.xml\" />", "\t</module>", "</config>", ""));

		assertThatThrownBy(() -> RunSiouxFallsCablecarProbe.config("run", "--config", file.toString(), "--output", "o", "--iterations", "0"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("cablecar.cablecarFile").hasMessageContaining("--cablecar");
	}

	@Test
	void outputIsGzipAndPrefixedByTheRunId() {
		Config config = RunSiouxFallsCablecarProbe.config("run", "--plans", "plans.xml.gz", "--output", "out", "--runId", "007",
			"--iterations", "3");

		assertThat(config.controller().getCompressionType()).isEqualTo(CompressionType.gzip);
		assertThat(config.controller().getRunId()).isEqualTo("007");
		assertThat(config.controller().getOutputDirectory()).isEqualTo("out");
		assertThat(config.plans().getInputFile()).isEqualTo(Path.of("plans.xml.gz").toAbsolutePath().toString());
		assertThat(config.controller().getLastIteration()).isEqualTo(3);
	}

	@Test
	void theCapacityLearningOverrideReachesTheRaptorModule() {
		Config config = config("--config:swissRailRaptor.useCapacityConstraints=true");

		assertThat(ConfigUtils.addOrGetModule(config, SwissRailRaptorConfigGroup.class).isUseCapacityConstraints()).isTrue();
	}

	/** A long command line, as a calibration or a scripted study writes it, with both forms of the plans. */
	@Test
	void aLongCommandLineWorks() throws IOException {
		Path yaml = tmp.resolve("params").resolve("run7.yaml");
		Files.createDirectories(yaml.getParent());
		Files.writeString(yaml, String.join("\n", "scoring:", "  scoringParameters:", "  - modeParams:", "    - mode: car",
			"      constant: -0.25", "    - mode: pt", "      constant: 0.5", "    - mode: walk", "      constant: 0.0", ""));
		Path out = tmp.resolve("runs").resolve("007").toAbsolutePath();
		Path plans = tmp.resolve("runs").resolve("006").resolve("006.output_plans.xml.gz").toAbsolutePath();
		List<String> command = List.of("run", "--config", SIOUX_FALLS, "--yaml", yaml.toAbsolutePath().toString(),
			"--output", out.toString(), "--runId", "007", "--iterations", "500", "--config:global.numberOfThreads=8",
			"--config:qsim.numberOfThreads=1", "--config:swissRailRaptor.useCapacityConstraints=true");

		List<String> withPlans = new ArrayList<>(command);
		withPlans.addAll(List.of("--plans", plans.toString()));
		List<String> withOverride = new ArrayList<>(command);
		withOverride.add("--config:plans.inputPlansFile=" + plans);
		for (List<String> line : List.of(withPlans, withOverride)) {
			Config config = RunSiouxFallsCablecarProbe.config(line.toArray(new String[0]));

			assertThat(config.scoring().getModes().get("car").getConstant()).as(line.toString()).isEqualTo(-0.25);
			assertThat(config.scoring().getModes().get("pt").getConstant()).isEqualTo(0.5);
			assertThat(config.controller().getOutputDirectory()).isEqualTo(out.toString());
			assertThat(config.controller().getRunId()).isEqualTo("007");
			assertThat(config.controller().getLastIteration()).isEqualTo(500);
			assertThat(config.global().getNumberOfThreads()).isEqualTo(8);
			assertThat(config.qsim().getNumberOfThreads()).isEqualTo(1);
			assertThat(ConfigUtils.addOrGetModule(config, SwissRailRaptorConfigGroup.class).isUseCapacityConstraints()).isTrue();
			assertThat(Path.of(config.plans().getInputFile())).isEqualTo(plans);
			// the fare of the cable car contrib
			assertThat(ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getFareParameters().getFare()).isEqualTo(releaseFare());
		}
	}

	@Test
	void anOverrideOrAYamlOfTheCablecarFileIsRejected() throws IOException {
		assertThatThrownBy(() -> config("--config:cablecar.cablecarFile=c.xml"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("cablecar.cablecarFile").hasMessageContaining("--cablecar");
		Path file = yaml("cablecar:", "  cablecarFile: c.xml");
		assertThatThrownBy(() -> config("--yaml", file.toString()))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("cablecar.cablecarFile").hasMessageContaining("--cablecar");
	}

	@Test
	void relativePlansAndCablecarPathsBecomeAbsolute() {
		Config config = config("--plans", "p/plans.xml.gz", "--cablecar", "c.xml");

		assertThat(Path.of(config.plans().getInputFile())).isAbsolute().isEqualTo(Path.of("p/plans.xml.gz").toAbsolutePath());
		assertThat(Path.of(ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getCablecarFile())).isAbsolute()
			.isEqualTo(Path.of("c.xml").toAbsolutePath());
	}

	@Test
	void cablecarOptionReplacesTheFileOfTheConfig() {
		Config config = config("--cablecar", "scenarios/cablecar/cablecar-6seat.xml");

		assertThat(ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getCablecarFile())
			.isEqualTo(Path.of("scenarios/cablecar/cablecar-6seat.xml").toAbsolutePath().toString());
	}

	private static Set<String> keptIds(Scenario scenario) {
		return scenario.getPopulation().getPersons().keySet().stream().map(Object::toString).collect(Collectors.toSet());
	}

	@Test
	void theSampleKeepsAboutTheShareOfPersonsAndIsDeterministic() {
		Set<String> first = keptIds(RunSiouxFallsCablecarProbe.scenario(true, args("--sample", "0.1")));
		Set<String> second = keptIds(RunSiouxFallsCablecarProbe.scenario(true, args("--sample", "0.1")));
		Set<String> all = keptIds(RunSiouxFallsCablecarProbe.scenario(true, args()));

		assertThat(all).hasSize(84_110);
		assertThat(first.size()).isBetween(8_411 - 100, 8_411 + 100);
		assertThat(first).isEqualTo(second).isSubsetOf(all);
	}

	@Test
	void theDrawIsIndependentOfThePopulationOrder() {
		Population forward = PopulationUtils.createPopulation(ConfigUtils.createConfig());
		Population backward = PopulationUtils.createPopulation(ConfigUtils.createConfig());
		for (int i = 0; i < 2_000; i++) {
			forward.addPerson(forward.getFactory().createPerson(Id.createPersonId("p" + i)));
			backward.addPerson(backward.getFactory().createPerson(Id.createPersonId("p" + (1_999 - i))));
		}
		RunSiouxFallsCablecar.keepSample(forward, 0.25, 4711L);
		RunSiouxFallsCablecar.keepSample(backward, 0.25, 4711L);

		assertThat(forward.getPersons().keySet()).isEqualTo(backward.getPersons().keySet());
		assertThat(forward.getPersons().size()).isBetween(400, 600);
	}

	@Test
	void busCapacitiesAreScaled() {
		Scenario scaled = RunSiouxFallsCablecarProbe.scenario(false, args("--sample", "0.1"));
		Scenario plain = RunSiouxFallsCablecarProbe.scenario(false, args());

		VehicleType bus = scaled.getTransitVehicles().getVehicleTypes().get(Id.create("Bus MAN NL323F", VehicleType.class));
		assertThat(bus.getCapacity().getSeats()).isEqualTo(4);
		assertThat(bus.getCapacity().getStandingRoom()).isEqualTo(5);
		// the cable car types keep the real cabin capacity
		assertThat(plain.getTransitVehicles().getVehicleTypes().keySet()).hasSizeGreaterThan(1);
		for (VehicleType type : plain.getTransitVehicles().getVehicleTypes().values()) {
			if (!type.getId().toString().equals("Bus MAN NL323F")) {
				VehicleType other = scaled.getTransitVehicles().getVehicleTypes().get(type.getId());
				assertThat(other.getCapacity().getSeats()).isEqualTo(type.getCapacity().getSeats());
				assertThat(other.getCapacity().getStandingRoom()).isEqualTo(type.getCapacity().getStandingRoom());
			}
		}
	}

	@Test
	void aSampleSetsTheFactorsAndSwitchesCapacityLearningOff() {
		Config config = config("--sample", "0.1", "--config:swissRailRaptor.useCapacityConstraints=false");
		assertThat(config.qsim().getFlowCapFactor()).isEqualTo(0.1);
		assertThat(config.qsim().getStorageCapFactor()).isEqualTo(0.1);
		assertThat(ConfigUtils.addOrGetModule(config, CablecarConfigGroup.class).getSampleSize()).isEqualTo(0.1);

		// no override: the sample alone turns capacity learning off and the validator has nothing to say
		Config plain = config("--sample", "0.1");
		assertThat(ConfigUtils.addOrGetModule(plain, SwissRailRaptorConfigGroup.class).isUseCapacityConstraints()).isFalse();
		assertThat(CablecarScenarioValidator.validateConfig(plain)).extracting(ValidationProblem::code).doesNotContain(Code.SAMPLE_SIZE);
		assertThat(CablecarScenarioValidator.sampleSizeWarnings(plain)).isEmpty();
	}

	@Test
	void anExplicitCapacityLearningStaysAndTheValidatorRefusesIt() {
		Config config = config("--sample", "0.1", "--config:swissRailRaptor.useCapacityConstraints=true");

		assertThat(ConfigUtils.addOrGetModule(config, SwissRailRaptorConfigGroup.class).isUseCapacityConstraints()).isTrue();
		assertThat(CablecarScenarioValidator.validateConfig(config)).extracting(ValidationProblem::code).contains(Code.SAMPLE_SIZE);
	}

	@Test
	void aSampleOutOfRangeIsRejected() {
		for (String bad : List.of("0", "0.0005", "1.5", "-1")) {
			assertThatThrownBy(() -> config("--sample", bad)).isInstanceOf(IllegalArgumentException.class).hasMessageContaining("--sample");
		}
	}

	// --- fix round 1 ---------------------------------------------------------------------------------------------------------

	@Test
	void anOverrideThatAnOptionWouldReplaceIsRejected() {
		assertThatThrownBy(() -> config("--config:controller.lastIteration=5"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("controller.lastIteration").hasMessageContaining("--iterations");
		assertThatThrownBy(() -> config("--config:controler.outputDirectory=x"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("outputDirectory").hasMessageContaining("--output");
		assertThatThrownBy(() -> config("--runId", "007", "--config:controller.runId", "008"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("controller.runId").hasMessageContaining("--runId");
		assertThatThrownBy(() -> config("-c:controller.lastIteration=5"))
			.isInstanceOf(IllegalArgumentException.class).hasMessageContaining("--iterations");

		// without --runId, the override is the only run id and passes
		assertThat(config("--config:controller.runId=008").controller().getRunId()).isEqualTo("008");
	}

	private Path yaml(String... lines) throws IOException {
		Path file = Files.createTempFile(tmp, "params", ".yaml");
		Files.writeString(file, String.join("\n", lines) + "\n");
		return file;
	}

	@Test
	void aYamlKeyTheConfigDoesNotKnowIsRejected() throws IOException {
		Path typoParam = yaml("scoring:", "  scoringParameters:", "  - modeParams:", "    - mode: car", "      constnat: -0.2");
		Path typoSet = yaml("scoring:", "  scoringParameters:", "  - modeParam:", "    - mode: car", "      constant: -0.2");
		Path typoModule = yaml("scorin:", "  scoringParameters:", "  - modeParams:", "    - mode: car", "      constant: -0.2");

		assertThatThrownBy(() -> config("--yaml", typoParam.toString())).isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("scoring.scoringParameters[0].modeParams[0].constnat");
		assertThatThrownBy(() -> config("--yaml", typoSet.toString())).isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("modeParam");
		assertThatThrownBy(() -> config("--yaml", typoModule.toString())).isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("scorin");
	}

	@Test
	void aYamlWithoutValuesOrWithAValueAnOptionReplacesIsRejected() throws IOException {
		Path empty = yaml("scoring:", "  scoringParameters:", "  - modeParams: []");
		Path iterations = yaml("controller:", "  lastIteration: 5");

		assertThatThrownBy(() -> config("--yaml", empty.toString())).isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("no config value");
		assertThatThrownBy(() -> config("--yaml", iterations.toString())).isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("controller.lastIteration").hasMessageContaining("--iterations");
	}

	@Test
	void aYamlWithKnownKeysOfSeveralModulesApplies() throws IOException {
		Path file = yaml("scoring:", "  scoringParameters:", "  - modeParams:", "    - mode: car", "      constant: -0.3",
			"global:", "  numberOfThreads: 3");

		Config config = config("--yaml", file.toString());

		assertThat(config.scoring().getModes().get("car").getConstant()).isEqualTo(-0.3);
		assertThat(config.global().getNumberOfThreads()).isEqualTo(3);
	}

	@Test
	void negativeIterationsAreRejected() {
		assertThatThrownBy(() -> RunSiouxFallsCablecarProbe.config("run", "--output", "o", "--iterations", "-3"))
			.isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("--iterations must be >= 0").hasMessageContaining("-3");
	}

	@Test
	void executeFailsOnABadOptionValueAndOnAnInvalidOption() {
		assertThatThrownBy(() -> MATSimApplication.execute(RunSiouxFallsCablecar.class, "run", "--output", "o", "--iterations", "abc"))
			.isInstanceOf(RuntimeException.class);
		assertThatThrownBy(() -> MATSimApplication.execute(RunSiouxFallsCablecar.class, "run", "--output", "o", "--iterations", "0",
			"--sample", "5")).isInstanceOf(IllegalArgumentException.class).hasMessageContaining("--sample");
	}

	/**
	 * The exit code of {@code main} in its own JVM. The class path goes through a java argument file: on Windows it can be longer
	 * than a command line may be.
	 */
	private int exitCodeOfMain(String... args) throws Exception {
		Path argFile = tmp.resolve("classpath.args");
		String classPath = System.getProperty("java.class.path").replace('\\', '/');
		Files.writeString(argFile, "-cp \"" + classPath + "\"\n");
		List<String> command = new ArrayList<>(List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString(),
			"@" + argFile, RunSiouxFallsCablecar.class.getName()));
		command.addAll(List.of(args));
		Process process = new ProcessBuilder(command).redirectErrorStream(true).redirectOutput(tmp.resolve("main.log").toFile()).start();
		assertThat(process.waitFor(5, java.util.concurrent.TimeUnit.MINUTES)).as("main finished").isTrue();
		return process.exitValue();
	}

	@Test
	void mainExitsNonZeroAfterAnErrorAndZeroAfterTheHelp() throws Exception {
		Path output = tmp.resolve("must-not-exist");

		assertThat(exitCodeOfMain("--bogus", "--output", output.toString(), "--iterations", "0")).isNotZero();
		assertThat(exitCodeOfMain("run", "--output", output.toString(), "--iterations", "abc")).isNotZero();
		assertThat(exitCodeOfMain("run", "--output", output.toString(), "--iterations", "0", "--sample", "5")).isNotZero();
		assertThat(exitCodeOfMain("--help")).isZero();
		assertThat(Files.exists(output)).isFalse();
	}
}
