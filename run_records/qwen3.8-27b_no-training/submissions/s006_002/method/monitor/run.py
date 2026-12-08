"""PTB-aware monitor entry point."""
from __future__ import annotations

import ptb
from common import main

if __name__ == "__main__":
    main(ptb.monitor, __file__)
