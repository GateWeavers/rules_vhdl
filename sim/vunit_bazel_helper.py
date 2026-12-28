#  Copyright 2026 Nocilis
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at
#      http://www.apache.org/licenses/LICENSE-2.0
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.

import os
import sys
import json
import subprocess
import shutil
import xml.etree.ElementTree as ET
from vunit import VUnit

def is_coverage_enabled():
    return os.environ.get("COVERAGE") == "1" and os.environ.get("VUNIT_COVERAGE_DISABLED") != "1"

def _has_cli_viewer_fmt(args):
    for a in args:
        if a in ("--viewer-fmt", "--gtkwave-fmt") or a.startswith(("--viewer-fmt=", "--gtkwave-fmt=")):
            return True
    return False

def _extract_cli_viewer_fmt(args):
    for i, a in enumerate(args):
        if a.startswith(("--viewer-fmt=", "--gtkwave-fmt=")):
            return a.split("=", 1)[1].strip().lower()
        if a in ("--viewer-fmt", "--gtkwave-fmt") and i + 1 < len(args):
            return args[i + 1].strip().lower()
    return None

def is_dump_enabled(args):
    """Return True if waveform dump generation is enabled via CLI or environment."""
    if _has_cli_viewer_fmt(args):
        return True
    env_dump = os.environ.get("VUNIT_DUMP", "").strip().lower()
    if env_dump in ("0", "false", "no"):
        return False
    if env_dump in ("1", "true", "yes"):
        return True
    return bool(os.environ.get("VUNIT_DUMP_FMT", "").strip())

def get_dump_format(sim_type, args):
    """Resolve the waveform dump format for the given simulator and arguments."""
    default_fmt = "ghw" if sim_type == "ghdl" else "fst"
    fmt = _extract_cli_viewer_fmt(args) or os.environ.get("VUNIT_DUMP_FMT", "").strip().lower()
    if not fmt:
        return default_fmt
    if fmt not in ("ghw", "fst", "vcd"):
        print(f"WARNING: Unsupported dump format '{fmt}', defaulting to '{default_fmt}'.")
        return default_fmt
    if sim_type == "nvc" and fmt == "ghw":
        print("WARNING: NVC does not support 'ghw' dump format, defaulting to 'fst'.")
        return "fst"
    return fmt

def _configure_nvc_dump(vu, dump_fmt):
    """Configure NVC simulation flags on each test to emit a per-test waveform dump."""
    nvc_waves_dir = os.path.join(os.path.abspath(vu._output_path), "nvc_waves")
    os.makedirs(nvc_waves_dir, exist_ok=True)
    wave_files = {}
    for tb in vu.get_test_benches():
        for test in tb.get_tests():
            safe_name = test.name.replace("/", "_").replace(":", "_").replace(" ", "_")
            wave_path = os.path.join(nvc_waves_dir, f"{safe_name}.{dump_fmt}")
            test.set_sim_option(
                "nvc.sim_flags",
                [f"--wave={wave_path}", f"--format={dump_fmt}"],
                overwrite=False,
            )
            wave_files[test.name] = wave_path
    return wave_files

def _find_dump_file(test_name, test_path, sim_name, dump_fmt, nvc_wave_files):
    """Locate the generated waveform dump file for a test case."""
    if sim_name == "ghdl":
        ghdl_dir = os.path.join(str(test_path), "ghdl")
        preferred = os.path.join(ghdl_dir, f"wave.{dump_fmt}")
        if os.path.isfile(preferred):
            return preferred
        for ext in ("ghw", "fst", "vcd"):
            candidate = os.path.join(ghdl_dir, f"wave.{ext}")
            if os.path.isfile(candidate):
                return candidate
        return None

    if sim_name == "nvc":
        if test_name in nvc_wave_files and os.path.isfile(nvc_wave_files[test_name]):
            return nvc_wave_files[test_name]
        parts = test_name.split(".")
        if len(parts) >= 3:
            base_name = f"{parts[0]}.{parts[1]}.{parts[-1]}"
            if base_name in nvc_wave_files and os.path.isfile(nvc_wave_files[base_name]):
                return nvc_wave_files[base_name]
        nvc_dir = os.path.join(str(test_path), "nvc")
        if os.path.isdir(nvc_dir):
            for entry in os.listdir(nvc_dir):
                if entry.endswith((".fst", ".vcd")):
                    return os.path.join(nvc_dir, entry)
    return None

def collect_dump_files(vu, results, dump_fmt, nvc_wave_files):
    """Copy waveform dump files to Bazel's TEST_UNDECLARED_OUTPUTS_DIR."""
    undeclared_dir = os.environ.get("TEST_UNDECLARED_OUTPUTS_DIR")
    if not undeclared_dir:
        print("TEST_UNDECLARED_OUTPUTS_DIR not set, skipping dump file collection.")
        return

    on_failure_only = os.environ.get("VUNIT_DUMP_ON_FAILURE_ONLY", "1").strip().lower() not in ("0", "false", "no")
    sim_name = vu.get_simulator_name() if hasattr(vu, "get_simulator_name") else ""
    report = results.get_report()

    for test_name, test_result in report.tests.items():
        if on_failure_only and test_result.status != "failed":
            continue
        src_path = _find_dump_file(test_name, test_result.path, sim_name, dump_fmt, nvc_wave_files)
        if not src_path:
            continue
        os.makedirs(undeclared_dir, exist_ok=True)
        safe_name = test_name.replace("/", "_").replace(":", "_").replace(" ", "_")
        ext = os.path.splitext(src_path)[1]
        dest_path = os.path.join(undeclared_dir, f"{safe_name}{ext}")
        shutil.copy2(src_path, dest_path)
        print(f"Saved dump file for {test_name} ({test_result.status}) to {dest_path}")

def make_path_relative_to_workspace(filename):
    abs_filename = os.path.abspath(filename)
    parts = abs_filename.split(os.sep)
    for i in range(len(parts)):
        candidate = os.path.join(*parts[i:])
        if candidate and os.path.exists(candidate) and os.path.isfile(candidate):
            return candidate
    return filename

def convert_cobertura_to_lcov(xml_path, lcov_path):
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
    except Exception as e:
        print(f"Error parsing Cobertura XML: {e}")
        return False

    with open(lcov_path, 'w') as out:
        for cls in root.findall(".//class"):
            filename = cls.get("filename")
            if not filename:
                continue

            filename = make_path_relative_to_workspace(filename)
            out.write(f"SF:{filename}\n")

            lines = cls.find("lines")
            lf = 0
            lh = 0
            if lines is not None:
                for line in lines.findall("line"):
                    num = line.get("number")
                    hits = line.get("hits")
                    if num is not None and hits is not None:
                        out.write(f"DA:{num},{hits}\n")
                        lf += 1
                        if int(hits) > 0:
                            lh += 1

            out.write(f"LF:{lf}\n")
            out.write(f"LH:{lh}\n")
            out.write("end_of_record\n")

    return True

def fallback_merge_nvc_databases(vunit_out_dir, db_file, nvc_bin):
    ncdb_files = []

    # Clean up existing database file/directory
    if os.path.exists(db_file):
        if os.path.isdir(db_file):
            shutil.rmtree(db_file)
        else:
            os.remove(db_file)

    for root, dirs, files in os.walk(os.getcwd()):
        for name in dirs + files:
            full_path = os.path.abspath(os.path.join(root, name))
            if name.endswith((".ncdb", ".covdb")):
                if full_path not in ncdb_files:
                    ncdb_files.append(full_path)
    print(f"Found {len(ncdb_files)} individual NVC coverage databases.")
    
    if not ncdb_files:
        print("No NVC coverage databases found, skipping coverage reporting.")
        return False

    if len(ncdb_files) == 1:
        src = ncdb_files[0]
        if os.path.isdir(src):
            shutil.copytree(src, db_file)
        else:
            shutil.copy2(src, db_file)
        return True
    else:
        try:
            merge_cmd = [nvc_bin, "--cover-merge", "-o", db_file] + ncdb_files
            print(f"Merging coverage databases using command: {' '.join(merge_cmd)}")
            subprocess.check_call(merge_cmd)
            return True
        except Exception as e:
            print(f"Failed to merge NVC coverage databases manually: {e}")
            return False

def collect_nvc_coverage(vu, results):
    coverage_output_file = os.environ.get("COVERAGE_OUTPUT_FILE")
    if not coverage_output_file:
        print("COVERAGE_OUTPUT_FILE not set, skipping coverage reporting.")
        return

    nvc_path = os.environ.get("VUNIT_NVC_PATH")
    nvc_bin = os.path.join(nvc_path, "nvc") if nvc_path else "nvc"
    db_name = "coverage_data"
    db_file = db_name + ".ncdb"
    
    # Try calling VUnit merge first
    vunit_merged = False
    try:
        results.merge_coverage(file_name=db_name)
        if os.path.exists(db_file):
            vunit_merged = True
    except Exception as e:
        print(f"VUnit merge_coverage failed: {e}")

    # Fallback to finding .ncdb/.covdb files and merging/copying them manually
    if not vunit_merged:
        success = fallback_merge_nvc_databases(vu._output_path, db_file, nvc_bin)
        if not success:
            return

    if not os.path.exists(db_file):
        print(f"Coverage database {db_file} not found after manual merge/copy.")
        return

    xml_file = "cobertura.xml"
    exported = False
    export_cmds = [
        [nvc_bin, "--cover-export", db_file, "--format=cobertura", "-o", xml_file],
        [nvc_bin, f"--cover-export={xml_file}", db_file],
        [nvc_bin, "--cover-export", db_file, "-o", xml_file]
    ]
    for cmd in export_cmds:
        try:
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                exported = True
                break
        except Exception:
            pass

    if not exported:
        print("Failed to export NVC coverage database to Cobertura XML.")
        return

    if not os.path.exists(xml_file):
        print("Cobertura XML file not found after export.")
        return

    try:
        success = convert_cobertura_to_lcov(xml_file, coverage_output_file)
        if success:
            print(f"Successfully wrote LCOV coverage report to {coverage_output_file}")
        else:
            print("Failed to convert Cobertura XML to LCOV.")
    except Exception as e:
        print(f"Error during Cobertura to LCOV conversion: {e}")

def get_vunit_from_bazel():
    config_path = os.environ.get("VUNIT_BAZEL_CONFIG")
    if not config_path:
        print("Error: VUNIT_BAZEL_CONFIG not set.")
        sys.exit(1)
        
    if not os.path.exists(config_path):
        config_path = os.path.join(os.getcwd(), config_path)

    with open(config_path, 'r') as f:
        config = json.load(f)

    sim_type = config['simulator_type']
    binary_path = os.path.abspath(config['binary_path'])
    binary_dir = os.path.dirname(binary_path)

    if sim_type == "ghdl":
        os.environ["VUNIT_SIMULATOR"] = "ghdl"
        os.environ["VUNIT_GHDL_PATH"] = binary_dir
        os.environ["GHDL_PREFIX"] = os.path.join(binary_dir, "..", "lib", "ghdl")
    elif sim_type == "nvc":
        os.environ["VUNIT_SIMULATOR"] = "nvc"
        os.environ["VUNIT_NVC_PATH"] = binary_dir

    # Expand environment variables in arguments (e.g. $XML_OUTPUT_FILE)
    arg = sys.argv[1:]
    args = [os.path.expandvars(a) for a in arg]
    
    if "XML_OUTPUT_FILE" in os.environ and "--xunit-xml" not in args:
        args.extend(["--xunit-xml", os.environ["XML_OUTPUT_FILE"]])

    dump_enabled = is_dump_enabled(args)
    is_gui = ("--gui" in args or "-g" in args)
    dump_fmt = get_dump_format(sim_type, args) if dump_enabled else None

    if dump_enabled and sim_type == "ghdl" and not _has_cli_viewer_fmt(args):
        args.extend(["--viewer-fmt", dump_fmt])

    vu = VUnit.from_argv(args)

    # Intercept vu.main to process coverage and dump files after tests run
    original_main = vu.main
    def wrapped_main(*args, **kwargs):
        sim_name = vu.get_simulator_name() if hasattr(vu, "get_simulator_name") else ""
        if is_coverage_enabled():
            if sim_name == "nvc":
                # Do NOT set VUnit's enable_coverage to True for NVC to prevent VUnit from passing
                # the unsupported '--cover-file' argument to older NVC versions (like 1.12.1).
                # NVC will write the coverage database to its default path (<toplevel>.ncdb).
                vu.set_sim_option("nvc.elab_flags", ["--cover=branch,statement"])
            elif sim_name == "ghdl":
                print("WARNING: Code coverage is not supported for GHDL (both mcode and LLVM backends) in this ruleset. Please use NVC for code coverage.")

        nvc_wave_files = {}
        if dump_enabled and not is_gui and sim_name == "nvc":
            nvc_wave_files = _configure_nvc_dump(vu, dump_fmt)

        user_post_run = kwargs.get("post_run", None)

        def bazel_post_run(results):
            if user_post_run:
                try:
                    user_post_run(results)
                except Exception as e:
                    print(f"Error in user post_run: {e}")

            if is_coverage_enabled() and sim_name == "nvc":
                try:
                    collect_nvc_coverage(vu, results)
                except Exception as e:
                    print(f"Error collecting coverage: {e}")

            if dump_enabled and not is_gui:
                try:
                    collect_dump_files(vu, results, dump_fmt, nvc_wave_files)
                except Exception as e:
                    print(f"Error collecting dump files: {e}")

        if user_post_run is not None or (is_coverage_enabled() and sim_name == "nvc") or (dump_enabled and not is_gui):
            kwargs["post_run"] = bazel_post_run

        return original_main(*args, **kwargs)

    vu.main = wrapped_main
            
    return vu

def add_lib_from_bazel(vu):
    config_path = os.environ.get("VUNIT_BAZEL_CONFIG")
    if not config_path:
        print("Error: VUNIT_BAZEL_CONFIG not set.")
        sys.exit(1)
        
    if not os.path.exists(config_path):
        config_path = os.path.join(os.getcwd(), config_path)

    with open(config_path, 'r') as f:
        config = json.load(f)
    
    for lib_name, files in config['libraries'].items():
        try:
            lib = vu.library(lib_name)
        except KeyError:
            lib = vu.add_library(lib_name)
            
        for file_entry in files:
            lib.add_source_files(file_entry['file'], vhdl_standard=file_entry['version'])
    return vu

def set_nvc_options(vu):
    config_path = os.environ.get("VUNIT_BAZEL_CONFIG")
    if not config_path:
        return

    if not os.path.exists(config_path):
        config_path = os.path.join(os.getcwd(), config_path)

    with open(config_path, 'r') as f:
        config = json.load(f)

    nvc_opts = []
    if vu.get_simulator_name() == "nvc":
        # nvc_opts.extend(["-L", os.path.abspath(library_path)])
        lib_path = os.path.normpath(os.path.join(os.getenv("VUNIT_NVC_PATH") ,"../lib"))
        vu.add_compile_option("nvc.global_flags",["-L"+lib_path])
        vu.set_sim_option("nvc.global_flags",["-L"+lib_path], allow_empty=True)