"""
CH_idx_pois = 0x11  # fully parsed chars idxs
lzw packeble

0x0B ->        -> 0x0D ->        -> 0x0F ->        -> 0x11 ->       ch_idx blocks
      -> 0x0A ->        -> 0x0C ->        -> 0x0E ->        -> 0x10 obj blocks

0x0A    countries
0x0C    cityes
0x0E    roads/streets
0x10    POIs
"""

from QGIS_VDO.vdo.blocks import block_0x0B
from QGIS_VDO.vdo.datatypes import BLADDR


class block_0x11(block_0x0B):
    """
    CH_road type 0x11  # буквы адресов (?) idxs
    """
    __slots__ = ()

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)       # pragma: no cover (block absolytly as tested 0x0D)


# -------------------------------------------------------------------------

if __name__ == '__main__':
    pass
