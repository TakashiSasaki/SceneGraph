"""Display all the locked recheck methods in the standard household review."""
from unittest.mock import patch
import household_view as view
from household_vote import STEM

if __name__=="__main__":
    with patch.dict(view.BASES, {"vote":STEM}):
        view.build(["vote"])
