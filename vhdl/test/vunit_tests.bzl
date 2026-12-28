#    Copyright 2026 Nocilis

#    Licensed under the Apache License, Version 2.0 (the "License");
#    you may not use this file except in compliance with the License.
#    You may obtain a copy of the License at

#        http://www.apache.org/licenses/LICENSE-2.0

#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS,
#    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#    See the License for the specific language governing permissions and
#    limitations under the License.

load("@bazel_skylib//lib:unittest.bzl", "asserts", "analysistest")
load("//sim:vunit_rules.bzl", "vunit_context", "vunit_sim")
load("//vhdl:vhdl.bzl", "vhdl_library")

def _vunit_context_analysis_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)

    # 1. Check if config JSON is created
    found_config = False
    for f in target[DefaultInfo].files.to_list():
        if f.basename.endswith("_config.json"):
            found_config = True
            break
    asserts.true(env, found_config, "Config JSON missing from DefaultInfo files")
    
    # 2. Check runfiles (should contain mock binary, sources and config)
    runfiles = target[DefaultInfo].default_runfiles.files.to_list()
    has_mock_bin = False
    has_config = False
    for f in runfiles:
        if "mock_bin.sh" in f.basename:
            has_mock_bin = True
        if f.basename.endswith("_config.json"):
            has_config = True
    
    asserts.true(env, has_mock_bin, "Mock binary missing from runfiles")
    asserts.true(env, has_config, "Config JSON missing from runfiles")

    return analysistest.end(env)

vunit_context_analysis_test = analysistest.make(_vunit_context_analysis_test_impl)

def _vunit_sim_dump_env_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)

    asserts.true(env, RunEnvironmentInfo in target, "RunEnvironmentInfo missing from vunit_sim target")
    fixed_env = target[RunEnvironmentInfo].environment
    asserts.equals(env, "1", fixed_env.get("VUNIT_DUMP"), "VUNIT_DUMP should be '1'")
    asserts.equals(env, "fst", fixed_env.get("VUNIT_DUMP_FMT"), "VUNIT_DUMP_FMT should be 'fst'")
    asserts.equals(env, "0", fixed_env.get("VUNIT_DUMP_ON_FAILURE_ONLY"), "VUNIT_DUMP_ON_FAILURE_ONLY should be '0'")

    return analysistest.end(env)

vunit_sim_dump_env_test = analysistest.make(_vunit_sim_dump_env_test_impl)

def vunit_test_suite(name):
    vhdl_library(
        name = "test_vunit_lib",
        srcs = ["dummy_util.vhd"],
        library_name = "work",
        tags = ["manual"],
    )

    vunit_context(
        name = "test_vunit_ctx",
        dut = ":test_vunit_lib",
        srcs = ["main.vhd"],
        tool_simulator = "ghdl",
        tool_version =  "mock",
        tags = ["manual"],
    )

    vunit_context_analysis_test(
        name = "vunit_context_analysis_test",
        target_under_test = ":test_vunit_ctx",
    )

    vunit_sim(
        name = "test_vunit_dump_sim",
        dut = ":test_vunit_lib",
        srcs = ["main.vhd"],
        tool_simulator = "ghdl",
        tool_version = "mock",
        dump = True,
        dump_fmt = "fst",
        dump_on_failure_only = False,
        tags = ["manual"],
    )

    vunit_sim_dump_env_test(
        name = "vunit_sim_dump_env_test",
        target_under_test = ":test_vunit_dump_sim",
    )

    native.test_suite(
        name = name,
        tests = [
            ":vunit_context_analysis_test",
            ":vunit_sim_dump_env_test",
        ],
    )
