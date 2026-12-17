"""Start ARPES viewer with this lab's readers, without editing the program.

Keep this file and your reader modules in a folder of your own (here, the
same folder), and start the program with

    python my_launcher.py

instead of ARPES_viewer.py. An update of the program (git pull, pip
install -U) then never touches your readers. Each reader registers itself
when it is imported.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mylab_scienta  # noqa: E402,F401  -- EDIT: your reader modules
import mylab_mbs      # noqa: E402,F401

from arpes_viewer.app import main  # noqa: E402

sys.exit(main())
