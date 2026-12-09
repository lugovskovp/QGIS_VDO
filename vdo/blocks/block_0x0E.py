"""
CH_idx_road roads/streets = 0x0f
0x0D -> 0x0C
0x0B ->        -> 0x0D ->        -> 0x0F ->        -> 0x11 ->       ch_idx blocks
      -> 0x0A ->        -> 0x0C ->        -> 0x0E ->        -> 0x10 obj blocks
0x0A    countries
0x0C    cityes
0x0E    roads/streets
0x10    POIs
lzw packeble
CF1 packeble

0x0E - roads information
"""
from __future__ import annotations


# from QGIS_VDO.vdo.block_base import block_base
from QGIS_VDO.vdo.block_base_address import OFFSET_NEXT_BLADDR, OFFSET_PREV_BLADDR
from QGIS_VDO.vdo.block_base_address import BRIF_ADDR, MORE_INFO, ADDRESS
from QGIS_VDO.vdo.datatypes import BLADDR, FAR_LIST, BYTESTRUCT  # , VDO_FILE  LIST,
from QGIS_VDO.vdo.geotypes import COORD
from QGIS_VDO.vdo.consts import struct_0E_MORE, struct_0E_ADDITIONAL_INFO
from QGIS_VDO.vdo.bitstream import bitstream


OFFSET_S2 = 0x10


# -------------------------------------------------------------------------

class block_0x0E(ADDRESS):
    """
    Roads/streets address info block
    fdemusso 03-road-network(c):
    Prologue: T[0x2b] (48 bytes).
    """

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)
        self.lis2_addinfo = self.read_list(OFFSET_S2)
        self.bladdr_0e_next = self.read_bladdr(OFFSET_NEXT_BLADDR)
        self.bladdr_0e_prev = self.read_bladdr(OFFSET_PREV_BLADDR)
        # check always zero  header places
        for ptr in range(0x14, 0x28, 4):
            if self.uint(ptr):
                raise ValueError(f"toc_li: {ptr} not 0 in {bl_addr}")
        # unpack if need, если carin-packed
        if not self.is_unpacked and self.head.arch_type == 1:
            unpacker = bitstream(self)
            self._raw = memoryview(unpacker.decode())
            self.is_unpacked = True
            # сразу записать - на случай если при разборке упадёт
            # self.write_raw(name="c:/temp/_0x0E_block.bin")

    # -------------------------------------------------------------------------------

    def _make_brif(self, buffer: bytearray) -> BRIF_0x0E:
        """Фабричный метод: создаёт BRIF_0xC из буфера."""
        return BRIF_0x0E(buffer)

    def _make_info(self, ptr: int) -> MORE_INFO_0x0E:
        """Фабричный метод: создаёт MORE_INFO_0x0C из буфера."""
        return self.get_moreinfo(ptr)

    def get_moreinfo(self, ptr: int) -> MORE_INFO_0x0E:
        """ """
        #         # TODO: read sizes MORE_INFO_0xA from 0x12
        mi_size = MORE_INFO_0x0E.size       # 6
        buf = self.read(ptr, mi_size)
        moreinfo = MORE_INFO_0x0E(buf, self)
        return moreinfo


class BRIF_0x0E(BRIF_ADDR):
    """**Section 0** (Nodes/Segments, `T[0x2d]` = 8 bytes):"""
    __slots__ = ()
        
    def __init__(self, buffer: bytearray) -> None:
        super().__init__(buffer)


class MORE_INFO_0x0E(MORE_INFO):
    """
    - **Section 1** (Edges/Attributes, `T[0x41]` = 6 bytes):
            struct_0E_MORE = struct.Struct(">HBBxx")
    0: WORD ptr_additional_info_s2
    2: BYTE cnt/qty of its additional_info_s2
    3: BYTE is_has_houseno - (at least one of its S2 records has a non-`0x7FFF` range)
  - 4: WORD: zero_align
    """
    size = 6

    def __init__(self, buffer: bytearray, parent: block_0x0E) -> None:
        # у родителя - get_chidx(), self.parent = parent
        super().__init__(buffer, self, size=self.size)
        # struct_0E_MORE = struct.Struct(">HBBxx")
        (self.ptr_addinfo,
         self.qty,
         self.is_has_houseno,
         ) = struct_0E_MORE.unpack(buffer)

        if self.is_has_houseno not in [0, 1]:
            raise ValueError(f"self.is_has_houseno {self.is_has_houseno} not in [0, 1]")
        self.is_has_houseno = self.is_has_houseno == 1

        addinfo = []
        offset = self.ptr_addinfo
        for _ in range(self.qty):
            # addinfo
            ai = ADDITIONAL_INFO_0E(parent.read(offset, ADDITIONAL_INFO_0E.size), parent)
            offset += ADDITIONAL_INFO_0E.size
            addinfo.append(ai)
        self.addinfo = addinfo
        pass

    def __repr__(self):
        res = f"{self.qty}"
        res += " segs," if self.qty > 1 else " seg,"
        res += "" if self. is_has_houseno else " wo house nums,"
        return res

    def get_chidx(self) -> FAR_LIST | None:
        """
        0: +QWORD   idx_ch_cityes - FAR_PTR
        """
        return {}
        return FAR_LIST(self._raw[:FAR_LIST.size], self.parent.vdo)


class ADDITIONAL_INFO_0E(BYTESTRUCT):
    """
    **Section 2** (street → map link, `T[0x42]` = 24 bytes;
    offset	size	content
    +0	COORD  of the centre of the target 0x00 tile
    +8	u16 from even house numbers, low (0x7FFF pair = none)
    +10	u16	to even house numbers, high
    +12	u16	from odd house numbers, low (0x7FFF pair = none)
    +14	u16	to odd house numbers, high
    +16	u32	FAR_LIST to tile's SECTION_4 (road segments)
    struct_0E_ADDITIONAL_INFO = (">LLHHHHLL")
    """
    size = 24

    def __init__(self, buffer: bytearray, parent: block_0x0E) -> None:
        """
        struct_0E_ADDITIONAL_INFO =  struct.Struct(">LLHHHHLL")
        """
        super().__init__(buffer, self.size)
        (lon, lat,
         self.houseno_even_from, self.houseno_even_to,
         self.houseno_odd_from, self.houseno_odd_to,
         _, _) = struct_0E_ADDITIONAL_INFO.unpack(buffer)
        self.tile_00_coo = COORD(lon, lat)
        self.fl_tile_00 = FAR_LIST(self.read(16, FAR_LIST.size), parent.vdo)

    def __repr__(self):
        def _hn(v):
            return "" if v == 0x7fff else str(v)

        return (
            f"{self.tile_00_coo} "
            f"{_hn(self.houseno_even_from)}-{_hn(self.houseno_even_to)}, "
            f"{_hn(self.houseno_odd_from)}-{_hn(self.houseno_odd_to)}: "
            f"{self.fl_tile_00}"
        )


# -------------------------------------------------------------------------
# -------------------------------------------------------------------------

if __name__ == '__main__':
    from QGIS_VDO.vdo.fixtures_vdo import vdo30, vdo34ee, vdobmv, vdo34bnl, vdoRu  # noqa

    # vdo = vdobmv
    vdo = vdo34bnl
    # vdo = vdo34ee

    if vdo is vdo34bnl:
        int_bla = 0x1fcb01      # 0x0e pure
        int_bla = 0x1f9604      # 0x0e cf1 packed
    elif vdo is vdobmv:
        int_bla = 0x01d1f
    elif vdo is vdo30:
        int_bla = None
    elif vdo is vdo34ee:
        int_bla = 0x0FE6706         # 0x0e pure 00FE6706 000E 00 00 [0E:ROAD]

    e_block: block_0x0E = vdo.get_block(vdo.get_bladdr(int_bla))

    all_brifs = [x for x in e_block.iter_brifs(e_block.lis0_brif)]

    amore = e_block.get_moreinfo(all_brifs[-1].ptr_info)

    for brif in all_brifs:
        aamore = e_block.get_moreinfo(brif.ptr_info)
        print(aamore, brif.name.upper(), f"[{brif.bitemask}]")
        pass
    pass


"""
# noqa
fdemusso 03-road-network(c):


- **Prologue**: `T[0x2b]` (48 bytes).

- **Bitstream pre-header** (raw bytes, copied before `bits_init`):
  - 2 bytes: Count *N* (number of 12-byte anchor structs)
  - *N* × 12 bytes: anchor table (reference points for Section 2 delta decode; NOT output to dst)
  - 1 byte: `M_hi` — delta field width for Section 2
  - 1 byte: `M_lo` — val2 field width for Section 2

- **Section 0** (Nodes/Segments, `T[0x2d]` = 8 bytes):
  - `+0 (u16) A`: internal pointer, `getbits(ptrbits)` → Section 2 byte offset.
  - `+2 (u8) FLAGS`: `getbits(2)` bits 0–1, `getbits(1)<<4` bit 4. (**NB**: m68k asm annotation "getbits(4)" is wrong for DB-REL 34.)
  - `+3 (u8) B`: If `getbits(1)`==1 → `getbits(3)`, else inherit from previous record. (**NB**: m68k annotation "getbits(8)" is wrong for DB-REL 34.)
  - `+4 (u16) C`: If same `getbits(1)`==1 → `getbits(ptrbits)`, else inherit.
  - `+6 (u16) D`: pointer to Section 1. `getbits(bits_needed(S1_count)) * T[0x41] + S1_offset`.

- **Section 1** (Edges/Attributes, `T[0x41]` = 6 bytes):
  - `+0 (u16)`: pointer to Section 2. `getbits(bits_needed(S2_count)) * T[0x42] + S2_offset`.
  - `+2 (u8)`: span count. If `getbits(1)`==1 → `getbits(bits_needed(S2_count)) + 2`, else `1`.
  - `+3 (u8)`: flag. `getbits(1)`. **1 = the entry has house numbers** (at least one of its
    S2 records has a non-`0x7FFF` range): 2,510 / 2,510, and 0 for all 4,363 others (CD-ID 21594).
  - `+4–5`: zero (not decoded); 0 in all 6,873 records sampled on CD-ID 21594.

- **Section 2** (street → map link, `T[0x42]` = 24 bytes; earlier read as geometry):
  unpacked from the bitstream using the anchor table. 
  Algorithm (2026-09-19, from the pbp m68k write trace `pbp+0x41c0`; hand-read, 
  so partial — CODEC-0004; the 15-bit width from sub-revision 9 is verified, CODEC-0011):
  - `idx_N = getbits(bits_needed(count_N))` → selects 12-byte anchor
  - `has_deltas = getbits(1)`
  - if `has_deltas`: for each of 4 fields: `is_16=getbits(1)`; `val=getbits(16 if is_16 else M_hi)`
  - else: 4 × sentinel `0x7FFF` — no geometry
  - `val1 = getbits(13 if subrel < 9 else 15) << 1`; `val2 = getbits(M_lo)`
  - **Output byte layout** (2026-09-19, pbp m68k write trace; the field meanings below it are ROAD-0038, verified):

    | offset | size | content |
    |--------|------|---------|
    | `+0`   | i32  | `x_anc` — anchor bytes 0-3 (raw copy, `memmove pbp+0x41d4`) |
    | `+4`   | i32  | `y_anc` — anchor bytes 4-7 (raw copy) |
    | `+8`   | u16  | `raw_delta[0]` — unsigned, width = `is_16?16:M_hi` |
    | `+10`  | u16  | `raw_delta[1]` |
    | `+12`  | u16  | `raw_delta[2]` |
    | `+14`  | u16  | `raw_delta[3]` |
    | `+16`  | i32  | `anchor_f2` — anchor bytes 8-11 (raw copy, `memmove pbp+0x41ee`) |
    | `+20`  | u16  | `val1 = getbits(13 or 15) << 1` (15 from sub-revision 9) |
    | `+22`  | u16  | `val2 = getbits(M_lo)` |

    ** text_section**

"""
