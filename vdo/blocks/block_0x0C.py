"""
CH_country = 0x0b
0x0D -> 0x0C
0x0B ->        -> 0x0D ->        -> 0x0F ->        -> 0x11 ->       ch_idx blocks
      -> 0x0A ->        -> 0x0C ->        -> 0x0E ->        -> 0x10 obj blocks
0x0A    countries
0x0C    cityes
0x0E    roads/streets
0x10    POIs
lzw packeble

0x0C - Cities information
"""
from __future__ import annotations


# import struct

# from QGIS_VDO.vdo.block_base import block_base
from QGIS_VDO.vdo.block_base_address import BRIF_ADDR, MORE_INFO, ADDRESS
from QGIS_VDO.vdo.datatypes import BLADDR, LIST, FAR_LIST     # BYTESTRUCT, , VDO_FILE
# from QGIS_VDO.vdo.enums import en_TeleAtlasRegion   # en_CARINET_LANGUAGE, en_POI_CAT,
from QGIS_VDO.vdo.consts import struct_UINT, struct_2UINT, struct_MORE_0C

# OFFSET_MORE_P_POI_CAT = 24      # offset 24: LIST to poi categories
# OFFSET_MORE_NEXT_CHIDX = 0      # offset 0: FAR_LIST на блок CH_city = 0x0d, ch_idx_cityes

OFFSET_S3 = 0x14
OFFSET_S7 = 0x24


# -------------------------------------------------------------------------

class block_0x0C(ADDRESS):
    """
    Cityes address info block

    """

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)
        self.lis3_poicat = self.read_list(OFFSET_S3)
        self.lis7_poicat = self.read_list(OFFSET_S7)

    def _make_brif(self, buffer: bytearray) -> BRIF_0x0C:
        """Фабричный метод: создаёт BRIF_0xC из буфера."""
        return BRIF_0x0C(buffer)

    def get_moreinfo(self, ptr: int) -> MORE_INFO_0x0C:
        """ """
        # mi_size = 56 if self.dbrev == 34 else 44        # TODO: read sizes MORE_INFO_0xA from 0x12
        mi_size = MORE_INFO_0x0C.size
        buf = self.read(ptr, mi_size)
        moreinfo = MORE_INFO_0x0C(buf, self)
        return moreinfo

    def _make_info(self, ptr: int) -> MORE_INFO_0x0C:
        """Фабричный метод: создаёт MORE_INFO_0x0C из буфера."""
        return self.get_moreinfo(ptr)


class BRIF_0x0C(BRIF_ADDR):
    """
    [empirical bnl 0xFE08]: p_location = pstr_region, bitemask in [0, 1, 2, 10]
    """
    def __init__(self, buffer: bytearray) -> None:
        super().__init__(buffer)


class MORE_INFO_0x0C(MORE_INFO):
    """
        0:  FAR_LIST idx_ch_low_level;  //streets and roads far ptr list
        8:  LIST     pl_category_POI; // inblock list of POI categories country/city
        12: BL_ADDR  block_type_00; // unknown data type
        16: ushort   seems_ID <bgcolor=cYellow, fgcolor=cBlue>;
        18: CONST_S  align(0);
        20: v34: CONST_I  align(0);
        20: v30: LIST li_poicat
    """
    size = 24

    def __init__(self, buffer: bytearray, parent: block_0x0C) -> None:
        super().__init__(buffer, parent, self.size)
        # self.parent = parent

        # struct_MORE_0C = struct.Struct(">LLLLHHL")
        (int_fl_bla,
         int_fl_list,
         int_li_poi,    # 8:  LIST     pl_category_POI; // inblock list of POI categories country/city
         int_bla_00,    # 12: BL_ADDR  block_type_00;
         id,
         unk_align,
         int_li_poicat_last      # 20: v30: LIST li_poicat
         ) = struct_MORE_0C.unpack(buffer)
        self.fl_chidx_next_level = FAR_LIST(struct_2UINT.pack(int_fl_bla, int_fl_list), parent.vdo)
        self.li_poicat = LIST(struct_UINT.pack(int_li_poi))
        self.id = id
        self.bladr_00 = BLADDR(struct_UINT.pack(int_bla_00), parent.vdo)     # bladdr size
        self.li_poicat_last = LIST(struct_UINT.pack(int_li_poicat_last))

        if unk_align:        # dbver30 001EC310 000C 00 00 [0C:CITY] 0x64f80002
            # '0025 CC08 2394 0002   60B0 0001 01A3 5802    02780000 64F80002'
            raise ValueError(f"unk_align {unk_align} is not zero")
        pass
        """
        dbver30 001EC310 0025CC0823940002  60B00001 01A35802   02780000 64F80002'
        0025CC0823940002  fl_chidx_next_level
        60B00001 li_poicat
        01A35802 bladr_00
        0278 0000  id align?
        64F80002 li_fl_poicat_idx_0x11
        """

    def get_chidx(self) -> FAR_LIST | None:
        """
        0: +QWORD   idx_ch_cityes - FAR_PTR
        """
        if self.fl_chidx_next_level.bladdr.isZero:
            return None
        return self.fl_chidx_next_level
        return FAR_LIST(self._raw[:FAR_LIST.size], self.parent.vdo)
    
        pass


# -------------------------------------------------------------------------
# -------------------------------------------------------------------------

if __name__ == '__main__':
    from QGIS_VDO.vdo.fixtures_vdo import vdo30, vdo34ee, vdobmv, vdo34bnl, vdoRu  # noqa

    vdo = vdobmv
    vdo = vdo34bnl
    vdo = vdo34ee

    if vdo is vdo34bnl:
        int_bla = 0xFE08
    elif vdo is vdobmv:
        int_bla = 0x01d1f
    elif vdo is vdo34ee:
        int_bla = 0x0d7308

    c_block: block_0x0C = vdo.get_block(vdo.get_bladdr(int_bla))

    # check all brifs
    all_brifs = []
    offset = c_block.lis0_brif.ptr
    for _ in range(c_block.lis0_brif.cnt):
        brif = c_block.read_brif(offset)
        all_brifs.append(brif)
        offset += BRIF_0x0C.size

    all_brifs = [x for x in c_block.iter_brifs(c_block.lis0_brif)]
    print(all_brifs[0].bitemask)
    for item in all_brifs:
        print(f"{item.name} : {item.location} : {item.bitemask}")
    pass

    chidx = c_block.get_chidx_nexlev(item)

    pass

    """


    """
