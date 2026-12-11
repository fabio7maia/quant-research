# Test evidence — initial implementation

2026-12-11. The source files from commit 6f8caa052ea1dcb5fb50837024de24e3ead32c26 were copied into an isolated
Python test environment. All eight targeted unittest cases passed:
grid, FICO/TPR/MU/SNDK regression, missing factor, sector cap and passive residual,
passive accounting, unfilled halted target, forced settlement and reinvestment,
unexplained execution price failure. Syntax compilation passed for the new
modules and their core engine dependencies.

A separate synthetic integration check used the real simulator and portfolio
summary, bootstrap, Holm adjustment, matched random target generator and
strict forward observation functions. It passed. The market was generated,
not historical; no investment conclusion follows. Unrelated dataset-loading
and legacy factor/inference imports were stubbed to fail if called; they were
not exercised. The final change moves the dirty-tree check before the panel
build, rechecks free space afterwards and corrects the documented test command.

The full repository suite, real PIT v4/QARP loader and local data execution
were not run in this environment. No Git executable was available in the
isolated test environment; local snapshots are not in Git. These remain
required local checks. Do not treat this implementation as a completed
empirical study or an authorization to trade.
