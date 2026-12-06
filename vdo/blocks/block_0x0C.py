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
from QGIS_VDO.vdo.consts import struct_UINT     # struct_2UINT,

# OFFSET_MORE_P_POI_CAT = 24      # offset 24: LIST to poi categories
# OFFSET_MORE_NEXT_CHIDX = 0      # offset 0: FAR_LIST на блок CH_city = 0x0d, ch_idx_cityes


# -------------------------------------------------------------------------

class block_0x0C(ADDRESS):
    """
    Cityes address info block
    """

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)

    def _make_brif(self, buffer: bytearray) -> BRIF_0xC:
        """Фабричный метод: создаёт BRIF_0xC из буфера."""
        return BRIF_0xC(buffer)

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


class BRIF_0xC(BRIF_ADDR):
    """
    [empirical bnl 0xFE08]: p_location = pstr_region, bitemask in [0, 1, 2, 10]
    """
    def __init__(self, buffer: bytearray) -> None:
        super().__init__(buffer)
        # find another variants
        if self.bitemask not in [0, 1, 2, 0x10, 0x11, 0x12]:
            raise ValueError(f"bitemask 0x{self.bitemask:02X} not in [0, 1, 2, 16, 17, 18]")
        
        # 0 отмечает вариант орфографии без диакритики (ü → ue) pure-ascii
        # 1 — написание с заменой диакритики, синонимическое, языковой дубль топонима (FR↔NL), non-pure-ascii
        # 2 — вариант названия в другом официальном языке страны:
        # -     itter : waals brabant : 2 — Itter, нидерландская форма
        # -     ittre : brabant wallon : 0 - франкоязычная строка
        # 16 — составное название, требующее инверсии, имя содержит служебный элемент
        # -     (артикль, предлог, saint/sint), поэтому в указателе оно записано в инвертированном виде
        # -     : разрез ставится после первого «служебного» токена — артикля, Saint/Sint,
        # -      частицы sous/sur/in/à/aan/op, прилагательных haut/bas, притяжательных mon/ma

    @property
    def is_diacritic_synonim(self) -> bool:
        """ Is brif alias (oesterreich is alias for österreich) """
        return self.bitemask & 1

    @property
    def is_another_lang_synonim(self) -> bool:
        """ 2 — вариант названия в другом официальном языке страны: """
        return self.bitemask & 2

    @property
    def is_shifted_name(self) -> bool:
        """ 16 — составное название, требующее инверсии, имя содержит служебный элемент """
        return self.bitemask & 16


class MORE_INFO_0x0C(MORE_INFO):
    """
        0:  FAR_LIST idx_ch_low_level;  //streets and roads far ptr list
        8:  LIST     pl_category_POI; // inblock list of POI categories country/city
        12: BL_ADDR  block_type_00; // unknown data type
        16: ushort   seems_ID <bgcolor=cYellow, fgcolor=cBlue>;
        18: CONST_S  align(0);
        20: v34: CONST_I  align(0);
        20: v30: LIST ?
    """
    size = 24

    def __init__(self, buffer: bytearray, parent: block_0x0C) -> None:
        super().__init__(buffer, self.size)
        self.parent = parent

        # struct_MORE_0C = struct.Struct(">LLLLHxxL")
        # (int_fl_bla,
        #  int_fl_list,
        #  int_li_poi,
        #  int_bla_00,
        #  id,
        #  unkn
        #  ) = struct_MORE_0C.unpack(buffer)
        # self.fl_chidx_next_level = FAR_LIST(struct_2UINT.pack(int_fl_bla, int_fl_list), parent)

        # 8:  LIST     pl_category_POI; // inblock list of POI categories country/city
        self.li_poicat = LIST(self._raw[8:12])                      # 8 + LIST.size
        # 12: BL_ADDR  block_type_00; // unknown data type
        self.bladr_00 = BLADDR(self._raw[12:16])     # bladdr size
        unkn = struct_UINT.unpack(self._raw[20:24])[0]
        if unkn:
            raise ValueError(f"unkn {unkn} is not zero")
        pass

    def get_chidx(self) -> FAR_LIST | None:
        """
        0: +QWORD   idx_ch_cityes - FAR_PTR
        """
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
    offset = c_block.li_brif.ptr
    for _ in range(c_block.li_brif.cnt):
        brif = c_block.read_brif(offset)
        all_brifs.append(brif)
        offset += BRIF_0xC.size

    all_brifs = [x for x in c_block.iter_brifs(c_block.li_brif)]
    print(all_brifs[0].bitemask)
    for item in all_brifs:
        print(f"{item.name} : {item.location} : {item.bitemask}")
    pass

    chidx = c_block.get_chidx_nexlev(item)

    pass

    """


    """
