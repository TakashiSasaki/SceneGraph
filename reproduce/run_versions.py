"""Explain a public repeat's package mismatches before loading or checking weights."""
from importlib.metadata import PackageNotFoundError, version


def check_versions(expected):
    differences = []
    for name, wanted in sorted(expected.items()):
        try:
            actual = version(name)
        except PackageNotFoundError:
            actual = "missing"
        if actual != wanted:
            differences.append(f"{name} {actual} (need {wanted})")
    if differences:
        raise ValueError("GPU environment mismatch: " + ", ".join(differences) +
                         ". Use the GPU environment in reproduce/order/REPEAT.md, step 2.")
