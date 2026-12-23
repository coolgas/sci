"""End-to-end test using the installed sci, uv, Jupyter, and LaTeX in a fresh folder."""

import subprocess
import sys
from pathlib import Path


def run(base):
    base = base.resolve()
    root = base / "oscillator"
    subprocess.run(
        ["sci", "init", "--name", root.name, "--description", "Study a harmonic oscillator", "--no-open"],
        cwd=base, check=True,
    )
    python = root / ".venv/bin/python"

    def sci(*args):
        subprocess.run(["sci", *args], cwd=root, check=True)

    sci("plan", "dynamics/oscillator")
    subprocess.run([python, "-c", FILL_PLAN], cwd=root, check=True)
    sci("sync", "notebooks/dynamics/oscillator_plan.ipynb")
    sci("align", "dynamics/oscillator", "--scope", "Test fixture: analytic solution only.")
    sci("results", "dynamics/trajectory", "--plan", "dynamics/oscillator")
    subprocess.run([python, "-c", EXECUTE], cwd=root, check=True)
    sci("sync", "notebooks/dynamics/trajectory_results.ipynb")
    (root / ".research/status.md").write_text("Analytic return after one period checked; see trajectory results.\n")
    sci("check")
    print(root / "figures/trajectory.png")


FILL_PLAN = r'''
import nbformat as nb
from pathlib import Path
path = "notebooks/dynamics/oscillator_plan.ipynb"
book = nb.read(path, 4)
assert len(book.cells) == 5 and "prediction" in book.cells[3].source
book.cells[0].source = "# When does a harmonic oscillator return to its starting position?"
book.cells[1].source = "A full cycle should recover the initial displacement. A half cycle should reverse it."
book.cells[2].source = r"""## Motion from rest

Measure displacement $x$ in units of the initial amplitude and time $t$ in units of
the inverse angular frequency. For undamped motion,

$$
\ddot x+x=0,\qquad x(0)=1,\quad \dot x(0)=0.
$$"""
book.cells[3].source = r"""The general solution $x(t)=A\cos t+B\sin t$ gives
$A=x(0)=1$ and $B=\dot x(0)=0$. Thus

$$
x(t)=\cos t,\qquad x(\pi)=-1,\quad x(2\pi)=1.
$$"""
book.cells[4].source = r"""## Check

Sample one period at 201 equally spaced times including both endpoints.
Require absolute errors below $10^{-12}$ at $0$, $\pi$ and $2\pi$."""
book.metadata.sci.spec = {
    "objective": "Check the return after one period",
    "model": {"equation": "x'' + x = 0", "initial": [1, 0]},
    "method": {"solver": "analytic"},
    "parameters": {"samples": 201, "periods": 1},
    "observables": {"x": "normalized displacement"},
    "constraints": ["undamped"],
    "validation": {"turning_points": {"max": 1e-12}},
    "deliverables": {"trajectory": "displacement over one period"},
    "execution": {"target": "local", "scope": "Test fixture: analytic solution only."},
}
nb.write(book, path)
Path("src/dynamics/oscillator/model.py").write_text(
    "from numpy import cos\n\ndef trajectory(t):\n    return cos(t)\n"
)
'''

EXECUTE = r'''
import base64
from pathlib import Path
import nbformat as nb
import yaml
from nbclient import NotebookClient
path = Path("notebooks/dynamics/trajectory_results.ipynb")
book = nb.read(path, 4)
assert len(book.cells) == 5 and "estimator" in book.cells[2].source
book.cells[0].source = book.cells[0].source.replace("Trajectory: results", "Displacement over one period")
book.cells[1:] = [
    nb.v4.new_markdown_cell(r"""The displacement reaches $-1$ at $t=\pi$ and returns to unity at $t=2\pi$.

For unit initial displacement and zero initial velocity, the normalized trajectory is
$x(t)=\cos t$. We evaluate it at $t_j=2\pi j/200$ for $j=0,\ldots,200$."""),
    nb.v4.new_code_cell(r"""
%matplotlib inline
from pathlib import Path
import yaml
import numpy as np
import matplotlib.pyplot as plt
from dynamics.oscillator.model import trajectory
plt.rcParams.update({"text.usetex": True, "font.family": "serif", "font.size": 12})
plan = yaml.safe_load(Path("../../jobs/dynamics/oscillator_plan.yaml").read_text())["spec"]
p = plan["parameters"]
t = np.linspace(0, 2*np.pi*p["periods"], p["samples"])
error = np.max(np.abs(trajectory(t[::100]) - [1, -1, 1]))
assert error <= plan["validation"]["turning_points"]["max"]
print(float(error))
fig, ax = plt.subplots(figsize=(5, 3), layout="constrained")
ax.plot(t, trajectory(t))
ax.set(xlabel=r"$t$", ylabel=r"$x(t)$", xlim=(0, 2*np.pi))
plt.show()
"""),
    nb.v4.new_markdown_cell(r"""The three turning points agree with $(1,-1,1)$ to within
$10^{-12}$ in absolute displacement. This checks the sampling and normalization of
the analytic curve. A numerical integrator would require a separate convergence test."""),
]
NotebookClient(book, timeout=90, kernel_name="python3").execute(cwd=str(path.parent.resolve()))
plan = yaml.safe_load(Path("jobs/dynamics/oscillator_plan.yaml").read_text())["spec"]
error = float(next(o.text for o in book.cells[2].outputs if o.output_type == "stream"))
book.metadata.sci.spec = {
    "actual": {k: plan[k] for k in ("model", "method", "parameters", "observables")},
    "validation": {"turning_points": {"passed": True, "evidence": error}},
    "deliverables": {"trajectory": "figures/trajectory.png"},
    "figures": {"trajectory": {"data": "analytic", "code": "dynamics.oscillator.model.trajectory"}},
    "uncertainty": "analytic; rounding only", "findings": ["Return to unity after one period."],
    "discrepancies": [],
}
nb.validate(book)
nb.write(book, path)
img = next(o.data["image/png"] for cell in book.cells for o in cell.get("outputs", [])
           if "image/png" in o.get("data", {}))
Path("figures/trajectory.png").write_bytes(base64.b64decode(img))
'''


if __name__ == "__main__":
    run(Path(sys.argv[1]))
