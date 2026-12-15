"""Run the frozen 016 stages with their own open-vocabulary object validator."""
from contextlib import contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

import staged


class InventoryServer(staged.v.Server):
    def call(self, folder, spec, raw, stage):
        # Server.call selects the separate 015 graph decoder by this argument.
        # No changes to the prompt, request bytes, task name or downstream 016 decoder.
        if stage == "objects":
            if spec.get("stage") != "objects":
                raise ValueError("inconsistent 016 object request")
            stage = "inventory016"
        return super().call(folder, spec, raw, stage)


@contextmanager
def inventory_mode():
    with patch.object(staged, "SCRIPTS", [*staged.SCRIPTS, Path(__file__)]), \
            patch.object(staged.v, "Server", InventoryServer):
        yield


def main():
    with inventory_mode():
        if sys.argv[1:2] == ["prepare-render"]:
            import render_variants
            if len(sys.argv) != 4 or sys.argv[3] not in ("Q", "G"):
                raise ValueError("use prepare-render <new-render-run> Q|G")
            with patch.object(sys, "argv", [render_variants.__file__, *sys.argv[2:]]):
                render_variants.main()
        else:
            staged.cli()


if __name__ == "__main__":
    main()
