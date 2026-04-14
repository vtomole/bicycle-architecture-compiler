import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Literal

from qiskit import transpile
from qiskit.quantum_info import get_clifford_gate_names
from qiskit.transpiler.passes import LitinskiTransformation

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../scripts")))
from qiskit_parser import iter_qiskit_pbc_circuit


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
TARGET_DIR = REPO_ROOT / "target" / "release"
COMPILER_BIN = TARGET_DIR / "bicycle_compiler"


def compile_pbc(circuit):
    """Compile a Qiskit circuit and return PBC instructions as Python dicts."""
    basis = ["rz", "t", "tdg"] + get_clifford_gate_names()
    tqc = transpile(circuit, basis_gates=basis)
    lit = LitinskiTransformation(fix_clifford=False)
    pbc = lit(tqc)
    return list(iter_qiskit_pbc_circuit(pbc))


def compile_pbc_input(circuit) -> str:
    """Render PBC instructions in the newline-delimited format the Rust compiler expects."""
    return "\n".join(json.dumps(inst, separators=(",", ":")) for inst in compile_pbc(circuit))


def measurement_table_path(code: Literal["gross", "two-gross"]) -> Path:
    """Return the cached measurement table path for a code."""
    return DATA_DIR / f"table_{code}"


async def run_command(*cmdlist, input_data=None) -> str:
    """Run a local executable and return stdout."""
    process = await asyncio.create_subprocess_exec(
        *[str(x) for x in cmdlist],
        stdin=asyncio.subprocess.PIPE if input_data is not None else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    stdout, stderr = await process.communicate(
        input=input_data.encode("utf-8") if input_data is not None else None
    )
    stdout_text = stdout.decode()
    stderr_text = stderr.decode()
    if process.returncode != 0:
        raise RuntimeError(
            f"Command {' '.join(map(str, cmdlist))} failed with exit code "
            f"{process.returncode}.\n{stderr_text}"
        )
    if stderr_text:
        print(f"[stderr]\n{stderr_text}")
    return stdout_text


async def ensure_measurement_table(code: Literal["gross", "two-gross"]) -> Path:
    """Build the cached measurement table on demand for notebook runs."""
    if not COMPILER_BIN.exists():
        raise FileNotFoundError(
            f"Missing compiler binary at {COMPILER_BIN}. "
            "Run `cargo build --release -F rsgridsynth` first."
        )

    DATA_DIR.mkdir(exist_ok=True)
    table_path = measurement_table_path(code)
    if table_path.exists() and table_path.stat().st_size > 0:
        return table_path

    await run_command(COMPILER_BIN, code, "generate", table_path)
    return table_path


async def compile_pbc_circuit(circuit: str, code: Literal["gross", "two-gross"]) -> str:
    """Compile newline-delimited PBC instructions into Bicycle ISA instructions."""
    table_path = await ensure_measurement_table(code)
    return await run_command(
        COMPILER_BIN,
        code,
        "--measurement-table",
        table_path,
        input_data=circuit,
    )
