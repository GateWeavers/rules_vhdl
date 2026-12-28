# gateweavers_rules_vhdl: Technical Reference

This document provides a comprehensive reference for the Bazel rules and attributes provided by `gateweavers_rules_vhdl`.

## VHDL Core Rules (`@gateweavers_rules_vhdl//vhdl`)

### `vhdl_library`
Aggregates VHDL source files into a named library and manages transitive dependencies.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `srcs` | `label_list` | `[]` | List of `.vhd` source files. |
| `library_name` | `string` | `"work"` | The VHDL library name these sources belong to. Cannot be `std` or `ieee`. |
| `vhdl_version` | `string` | `"2008"` | VHDL standard: `"87"`, `"93"`, `"2008"`, or `"2019"`. |
| `deps` | `label_list` | `[]` | Dependencies providing `VhdlLibraryInfo`. |
| `merge_work_lib`| `bool` | `False` | If True, merges sources from dependencies assigned to the `"work"` library into this library. |
| `data` | `label_list` | `[]` | Extra files to package (e.g. constraints, templates) included in the DefaultInfo provider. |

### `vhdl_module`
Defines a specific VHDL entity, its generics, and its position in the dependency tree.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `entity_name` | `string` | Mandatory | The name of the VHDL entity. |
| `srcs` | `label_list` | Mandatory | VHDL source files declaring the entity (`.vhd`, `.vhdl`). |
| `library_name` | `string` | `"work"` | The library this module belongs to. |
| `generics` | `string_dict`| `{}` | Map of generic names to values (as strings). |
| `deps` | `label_list` | `[]` | Transitive dependencies (`vhdl_library` or `vhdl_module`). |
| `data` | `label_list` | `[]` | Extra files to package (e.g. constraints, memory init) included in DefaultInfo and propagated transitively. |

### `vhdl_graph`
Generates dependency graph visualizations (`<name>.dot` and `<name>.txt`) for a set of VHDL targets.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `deps` | `label_list` | Mandatory | Root targets (`vhdl_library` or `vhdl_module`) providing `VhdlLibraryInfo`. |
| `include_files`| `bool` | `False` | Whether to list the source and data files of each node (`·` sources, `◆` data). |

Outputs:
- `<name>.dot`: Graphviz DOT representation of the dependency graph.
- `<name>.txt`: Indented ASCII tree representation of the dependency graph.

### `vhdl_flag`
String build setting flag used to configure VHDL simulation parameters (e.g., simulator type, version).

### `vhdl_translate`
Translates VHDL 2008/2019 files to VHDL 93 by performing synthesis using GHDL with the `--synth` flag.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `src` | `label` | Mandatory | The VHDL 2008 source file to translate. |
| `entity_name` | `string` | Mandatory | The name of the VHDL entity to synthesize. |
| `out` | `string` | `None` | Optional output VHDL 93 file name. Defaults to `<target_name>.vhd`. |
| `preserve_ports`| `bool` | `True` | Whether to preserve original top-level unit I/O ports. If True, uses `--out=vhdl`. If False, uses `--out=raw-vhdl`. |
| `deps` | `label_list` | `[]` | Transitive library dependencies required for compilation. |
| `simulator` | `label` | `None` | Optional explicit toolchain label to use for synthesis. |

### `vhdl_wrapper`
Generates a VHDL adapter wrapper to bridge between record-based ports and flattened ports for backward compatibility or synthesis.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `src` | `label` | Mandatory | The source target to wrap (`vhdl_library` or `vhdl_module`). |
| `entity_name` | `string` | Mandatory | Name of the VHDL entity to wrap. |
| `out` | `string` | `None` | Optional output wrapper file name. Defaults to `<target_name>.vhd`. |
| `reverse` | `bool` | `False` | If False, generates flat wrapper around record entity. If True, generates record wrapper around flat entity. |

### `vhdl_translate_and_verify` (Macro)
Translates a target design to VHDL 93 and automatically defines parallel test targets (`_orig_test` and `_translated_test`) using a user-specified testbench (VHDL, VUnit, or Cocotb) to verify functional equivalence.

---

## Starlark API & Helper Functions

Exported via `@gateweavers_rules_vhdl//vhdl:defs.bzl`:

| Function | Signature | Description |
| :--- | :--- | :--- |
| `extract_sources` | `(vhdl_info)` | Returns compile-order segments (structs with `id = "<lib>@<version>#<index>"`, `library_name`, `vhdl_version`, `sources`). Valid for sequential compilers. |
| `group_segments` | `(segments)` | Groups the segments of `extract_sources` by `(library, version)` with `id = "<lib>@<version>"`. For tools that determine compile order internally. |
| `extract_modules` | `(vhdl_info)` | Extracts module structs (`entity_name`, `generics`, `label`, `library_name`, `vhdl_version`) in topological compile order. |
| `find_module` | `(vhdl_info, entity_name, library_name = None)` | Finds a single module struct by entity name and optional library name. |
| `extract_srcs` | `(vhdl_info)` | Returns a flat `depset[File]` of all VHDL source files in the transitive closure. |
| `extract_data` | `(vhdl_info)` | Returns a flat `depset[File]` of all data files in the transitive closure. |
| `extract_graph` | `(vhdl_info)` | Extracts the dependency graph of targets, limited to modules. |
| `graph_tree` | `(vhdl_info, include_files = False)` | Returns an indented ASCII tree representation of the dependency graph. |
| `graph_dot` | `(vhdl_info, graph_name = "vhdl", include_files = False)` | Returns a Graphviz DOT representation of the dependency graph. |
| `merge_vhdl_library_infos` | `(infos)` | Accumulates several `VhdlLibraryInfo` providers into one virtual node. |

---

## Simulation Rules (`@gateweavers_rules_vhdl//sim`)

### `vhdl_test`
Runs a standard VHDL testbench using the resolved toolchain.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `srcs` | `label_list` | Mandatory | Testbench source files. |
| `dut` | `label` | Mandatory | The Design Under Test (`vhdl_library` or `vhdl_module`). |
| `testbench_entity`| `string` | Mandatory | The name of the testbench entity to execute. |
| `vhdl_version` | `string` | `"2008"` | VHDL standard for the testbench. |
| `sim_args` | `string_list`| `[]` | Additional arguments passed to the simulator. |
| `simulator` | `label` | `None` | Optional explicit simulator toolchain label (e.g., `@vhdl_toolchains//:ghdl_6_0_mcode`). |

### `vunit_sim` (Macro)
Runs a VUnit-based simulation. Automatically handles runner generation and configuration.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `name` | `string` | Mandatory | Unique name for the test target. |
| `dut` | `label` | Mandatory | The design under test. |
| `srcs` | `label_list` | `[]` | Testbench source files. |
| `main` | `label` | `None` | Optional custom `run.py` script. |
| `deps` | `label_list` | `[]` | Extra Python dependencies. `@pypi//vunit_hdl` is included implicitly. |
| `simulator` | `label` | `None` | Explicit simulator selection. |
| `enable_coverage` | `bool` | `True` | Whether code coverage collection is enabled when running `bazel coverage`. |
| `dump` | `bool` | `False` | Whether to generate waveform dump files during simulation (can also be enabled at runtime via `--test_env=VUNIT_DUMP=1`). |
| `dump_fmt` | `string` | `None` | Waveform dump format (`"ghw"`, `"fst"`, or `"vcd"`). Implicitly enables dump generation. Defaults to `"ghw"` for GHDL and `"fst"` for NVC. |
| `dump_on_failure_only` | `bool` | `True` | When `True`, only dump files from failed test cases are copied to Bazel's `TEST_UNDECLARED_OUTPUTS_DIR` (`bazel-testlogs/.../test.outputs/`). |

### `cocotb_sim` (Macro)
Runs a simulation using the [Cocotb](https://www.cocotb.org/) framework (version 2.0+).

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `name` | `string` | Mandatory | Unique name for the test target. |
| `dut` | `label` | Mandatory | The VHDL design under test (`vhdl_library` or `vhdl_module`). |
| `hdl_toplevel`| `string` | Mandatory | The name of the top-level entity in your HDL. |
| `test_module` | `string` | Mandatory | The Python module name (without `.py`) containing the tests. |
| `srcs` | `label_list` | `[]` | Python test files and other HDL sources. |
| `deps` | `label_list` | `[]` | Extra Python dependencies. `@pypi//cocotb` is included implicitly. |
| `main` | `label` | `None` | Optional custom runner script. Must define a `main()` function. |
| `simulator` | `label` | `None` | Explicit simulator selection. |

---

## Formal Verification Rules (`@gateweavers_rules_vhdl//formal`)

### `vhdl_formal_test`
Executes formal verification on a VHDL design using SymbiYosys (`sby`), Yosys (GHDL plugin), and VHDL PSL assertions. Auto-generates the `.sby` configuration file from target attributes.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `dut` | `label` | Mandatory | The VHDL target under test (`vhdl_library` or `vhdl_module`). |
| `top_entity` | `string` | Mandatory | The top-level VHDL entity name to verify. |
| `psl_srcs` | `label_list` | `[]` | Optional external `.psl` or `.vhd` formal property files. |
| `mode` | `string` | `"bmc"` | Formal mode (`"bmc"`, `"cover"`, `"prove"`, `"live"`). |
| `engine` | `string` | `"smtbmc yices"` | SBY solver engine string (e.g., `"smtbmc yices"`, `"smtbmc z3"`). |
| `depth` | `int` | `20` | Cycle depth bound for formal checking. |
| `sby_template` | `label` | `None` | Optional custom `.sby` template file. Supported placeholders: `{TOP_ENTITY}`, `{MODE}`, `{DEPTH}`, `{ENGINE}`, `{FILES}` (newlines-separated source paths), `{BASENAMES}` (space-separated filenames). |
| `sby_options` | `string_dict` | `{}` | Key-value pairs added to the `[options]` section of the `.sby` file. |

### Helper Macros (`vhdl_bmc_test`, `vhdl_cover_test`, `vhdl_prove_test`)
Convenience wrappers around `vhdl_formal_test` with pre-set `mode` attribute values (`bmc`, `cover`, `prove`).

### `vhdl_eqy_test`
Runs formal equivalence checking on two VHDL designs using EQY.

| Attribute | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `gold` | `label` | Mandatory | The golden (reference) VHDL design library or module target. |
| `gate` | `label` | Mandatory | The gate-level (synthesized/revised) VHDL design library or module target. |
| `top_entity` | `string` | Mandatory | The top-level VHDL entity name (must match for both designs). |
| `strategy` | `string` | `"sat"` | Equivalence strategy (e.g. `"sat"`, `"sby"`). |
| `eqy_options` | `string_dict`| `{}` | Extra options added to the `[options]` section of the generated `.eqy` file. |
| `eqy_template` | `label` | `None` | Optional custom `.eqy` template file. Supported placeholders: `{TOP_ENTITY}`, `{STRATEGY}`, `{GOLD_FILES}`, `{GATE_FILES}`. |

---

## Toolchain Management (`@gateweavers_rules_vhdl//simulator` & `@gateweavers_rules_vhdl//formal`)

### `vhdl_toolchains` (Module Extension)
Manages hermetic installations of VHDL simulators (GHDL, NVC).

**Tag: `defaults`**
- Registers the default pre-configured simulator toolchains.

**Tag: `ghdl`**
- `name`: Repository name.
- `version`: Version string.
- `backend`: `"mcode"` or `"llvm"`.
- `url`, `sha256`, `strip_prefix`: Archive details.
- `is_default`: Set as global default simulator.

**Tag: `nvc`**
- `name`, `version`, `url`, `sha256`, `is_default`.

### `formal_toolchains` (Module Extension)
Manages hermetic installations of formal verification tools (Yosys, SymbiYosys, solvers).

**Tag: `defaults`**
- Registers the default pre-configured formal toolchains (OSS CAD Suite).

**Tag: `oss_cad_suite`**
- `name`: Repository name.
- `url`, `sha256`, `strip_prefix`: Archive details.
- `os`: Target OS (`"linux"`).
- `arch`: Target CPU architecture (`"x86_64"`).

**Tag: `local`**
- `name`: Repository name.
- `path`: Path to local installation directory.
- `os`, `arch`: System compatibility.

**Tag: `mock`**
- `name`: Repository name.
- `os`, `arch`: System compatibility.

### Registration

To register toolchains, use the `vhdl_toolchains` and `formal_toolchains` hub repos.

#### Option 1: Registering Default Pre-Configured Toolchains

This is the simplest way to get started. It registers the default GHDL, NVC, and OSS CAD Suite toolchains for your platform:

```python
bazel_dep(name = "gateweavers_rules_vhdl", version = "0.1.0")

# --- Simulation Toolchains ---
vhdl_toolchains = use_extension("@gateweavers_rules_vhdl//simulator:extensions.bzl", "vhdl_toolchains")
# Register default simulator toolchains
vhdl_toolchains.defaults()
use_repo(vhdl_toolchains, "vhdl_toolchains")

# --- Formal Toolchains ---
formal_toolchains = use_extension("@gateweavers_rules_vhdl//formal:extensions.bzl", "formal_toolchains")
# Register default formal verification toolchain (OSS CAD Suite)
formal_toolchains.defaults()
use_repo(formal_toolchains, "formal_toolchains")

# Register all toolchains defined in the hubs
register_toolchains(
    "@vhdl_toolchains//:all",
    "@formal_toolchains//:all",
)
```

#### Option 2: Registering Custom Toolchains

You can declare custom toolchains by specifying custom download details, versions, or system paths:

```python
bazel_dep(name = "gateweavers_rules_vhdl", version = "0.1.0")

# --- Custom Simulation Toolchain ---
vhdl_toolchains = use_extension("@gateweavers_rules_vhdl//simulator:extensions.bzl", "vhdl_toolchains")
vhdl_toolchains.ghdl(
    name = "custom_ghdl",
    version = "6.0",
    backend = "mcode",
    url = "https://github.com/ghdl/ghdl/releases/download/v6.0.0/ghdl-mcode-6.0.0-ubuntu24.04-x86_64.tar.gz",
    sha256 = "30d6a977b8456d140bbafecbbe64b1947a3d92eeae8f5e6d9f528a174f9566e7",
    strip_prefix = "ghdl-mcode-6.0.0-ubuntu24.04-x86_64",
    is_default = True,
)
use_repo(vhdl_toolchains, "vhdl_toolchains")

# --- Custom Formal Toolchain ---
formal_toolchains = use_extension("@gateweavers_rules_vhdl//formal:extensions.bzl", "formal_toolchains")
formal_toolchains.oss_cad_suite(
    name = "custom_oss_cad_suite",
    url = "https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2026-07-21/oss-cad-suite-linux-x64-20260721.tgz",
    sha256 = "6efd4012620df0c2305844dfdf9dab7a31763753b9792d6cbb1dcd8327e99d49",
    os = "linux",
    arch = "x86_64",
)
use_repo(formal_toolchains, "formal_toolchains")

# Register all toolchains defined in the hubs
register_toolchains(
    "@vhdl_toolchains//:all",
    "@formal_toolchains//:all",
)
```

---

## VUnit-Bazel Python API
For custom `main` scripts in `vunit_sim`.

- `get_vunit_from_bazel()`: Initializes the VUnit environment with the correct toolchain and returns a `VUnit` instance.
- `add_lib_from_bazel(vu)`: Populates a `VUnit` instance with the libraries and sources defined in the Bazel target.

### Custom Runner Example (`run.py`)

When using the `main` attribute in `vunit_sim`, you can author a custom runner to enable advanced VUnit features:

```python
from sim.vunit_bazel_helper import get_vunit_from_bazel, add_lib_from_bazel

def main():
    # 1. Initialize VUnit with Bazel-resolved toolchain
    vu = get_vunit_from_bazel()

    # 2. Add standard/support libraries
    vu.add_vhdl_builtins()
    vu.add_osvvm()
    vu.add_verification_components()

    # 3. Automatically add all design libraries defined in BUILD.bazel
    add_lib_from_bazel(vu)

    # 4. Custom VUnit configuration (optional)
    # vu.set_sim_option("ghdl.elaborate_options", ["--ieee=synopsys"])

    # 5. Execute simulation
    vu.main()

if __name__ == "__main__":
    main()
```

---

## Code Coverage

`gateweavers_rules_vhdl` integrates code coverage collection with `bazel coverage`.

### 1. Enable Coverage
Coverage is automatically enabled when you run `bazel coverage` (which sets the standard `COVERAGE=1` environment variable).
To opt-out a specific target from coverage collection, set `enable_coverage = False` on the `vunit_sim` macro.

### 2. Simulator Support
*   **NVC**: Supported natively. The rules compile and run the simulation with `--cover=branch,statement`, collect the resulting database, export it to Cobertura XML, and convert it to standard LCOV format.
*   **GHDL**: Code coverage is not supported for GHDL `mcode` and `llvm` backends. Coverage runs on these targets will output a warning and skip coverage generation gracefully.

### 3. Usage
Run the coverage command on your target:
```bash
bazel coverage //examples/basic:tb_vunit
```
Bazel will execute the simulation and generate the coverage report at the path specified in the output (e.g. `bazel-out/.../coverage.dat`).

---

## Running with GUI (GTKWave)

`gateweavers_rules_vhdl` supports running simulations interactively with a GUI. This is typically used with **GTKWave**.

### 1. Configure the Runner
In your `run.py`, ensure the simulator is configured to use GTKWave as the viewer:

```python
vu = get_vunit_from_bazel()
# ...
vu.set_sim_option("ghdl.viewer", "gtkwave")
```

### 2. Execute with `bazel run`
To open the GUI, you must use `bazel run` (not `test`) and pass the `--gui` flag to the underlying VUnit runner:

```bash
bazel run //path/to:tb_name -- --gui
```

### 3. Debugging with `no-sandbox`
If the GUI fails to open due to X11 restrictions, add the `no-sandbox` tag to your target in `BUILD.bazel`:

```starlark
vunit_sim(
    name = "tb_gui",
    # ...
    tags = ["no-sandbox"],
)

---

## Examples & Use Cases

### Minimal Setup (No VUnit)
**Goal**: Run a simple VHDL testbench without the overhead of VUnit.
**Files**: `e2e/minimal_example`

1.  **Define Library**:
    ```starlark
    vhdl_library(
        name = "lib",
        srcs = ["vhdl/lib.vhd"],
    )
    ```
2.  **Define Test**:
    ```starlark
    vhdl_test(
        name = "tb",
        srcs = ["vhdl/tb.vhd"],
        dut = ":lib",
        testbench_entity = "tb",
    )
    ```

### VUnit with External Python Dependencies
**Goal**: Use a third-party Python library (e.g., `crc`) to verify simulation data.
**Files**: `e2e/custom_py_deps`

1.  **`pyproject.toml`**:
    ```toml
    dependencies = ["vunit-hdl", "crc"]
    ```
2.  **`run.py`**:
    ```python
    from crc import Calculator
    # Use Calculator to check simulation results...
    ```
3.  **`BUILD.bazel`**:
    ```starlark
    vunit_sim(
        name = "tb",
        main = "run.py",
        deps = ["@pypi//crc"],
    )
    ```
```
