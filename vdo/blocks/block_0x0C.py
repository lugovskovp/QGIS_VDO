"""
block 0x0C - Cities information, CH_city = 0x0d, 0x0D -> 0x0C

0x0B ->        -> 0x0D ->        -> 0x0F ->        -> 0x11 ->       ch_idx blocks
      -> 0x0A ->        -> 0x0C ->        -> 0x0E ->        -> 0x10 obj blocks

0x0A    countries
0x0C    cityes
0x0E    roads/streets
0x10    POIs
lzw packeble

lis0_ -> BRIF
lis1_ -> CITY_INFO
lis3_poicat -> категории POI [FAR_LIST 0x11, ushort en_POICAT, ushort ptr_some (v30 - beg lis7)]
lis5_ ->
lis7_ -> v30 brands?
    v30 2 bytes: one from [01 00, 01 01, 01 02]
"""
from __future__ import annotations

from itertools import groupby
# from collections import defaultdict

# from QGIS_VDO.vdo.block_base import block_0x10
from QGIS_VDO.vdo.blocks.block_0x10 import block_0x10
from QGIS_VDO.vdo.block_base_address import BRIF_ADDR, ADDRESS
from QGIS_VDO.vdo.datatypes import BLADDR, LIST, FAR_LIST   # , BYTESTRUCT     # BYTESTRUCT, , VDO_FILE
# from QGIS_VDO.vdo.enums import en_TeleAtlasRegion   # en_CARINET_LANGUAGE, en_POI_CAT,
from QGIS_VDO.vdo.consts import struct_UINT, struct_2UINT, struct_0C_S1_MORE  # , struct_0C_S5_BRANDS
from QGIS_VDO.vdo.geotypes import POI_CATEGORY, POI_BRAND, POI

# OFFSET_MORE_P_POI_CAT = 24      # offset 24: LIST to poi categories
# OFFSET_MORE_NEXT_CHIDX = 0      # offset 0: FAR_LIST на блок CH_city = 0x0d, ch_idx_cityes

# OFFSET_S3 = 0x14
# OFFSET_S7 = 0x24


def toc_offset(i: int) -> int:
    """offset toc LIST number i"""
    offset = 0x8 + i * 4
    return offset


# -------------------------------------------------------------------------

class block_0x0C(ADDRESS):
    """
    Cityes info block
    """
    __slots__ = ("lis3_poicat", "lis5_", "lis7_")

    def __init__(self, bl_addr: BLADDR) -> None:
        super().__init__(bl_addr)
        self.lis3_poicat = self.read_list(toc_offset(3))
        self.lis5_ = self.read_list(toc_offset(5))      # vdo30 == 0
        self.lis7_ = self.read_list(toc_offset(7))      # vdo30 != 0

    def read_item(self, brif: BRIF_ADDR) -> CITY_INFO:
        """
        return one CITY object by brif
        """
        item = CITY_INFO(brif)
        return item

    def get_chidx_nexlev(self, brif: BRIF_ADDR) -> FAR_LIST:
        """
        return FAR_LIST chidx roads (next level LOD) by brif
        """
        item = self.read_item(brif)
        return item.nxt_lev_chidx


class CITY_INFO(BRIF_ADDR):       # MORE_INFO_0x0C(BYTESTRUCT):
    """
    S1
        0:  FAR_LIST idx_ch_low_level;  //streets and roads far ptr list
        8:  LIST     pl_category_POI (S5); // inblock list of POI categories country/city
        12: BL_ADDR  block_type_00; // unknown data type
        16: ushort   seems_ID
        18: CONST_S  align(0) UPD! SOMETIMES == 1
        20: v34: CONST_I  align(0);
        20: v30: LIST to S7 (POI brands?): ptr_some
    """
    size = 24

    # def __init__(self, buffer: bytearray, parent: block_0x0C) -> None:
    def __init__(self, brif: BRIF_ADDR) -> None:
        # переносим значения brif в потомка
        super().__init__(brif._raw, brif.parent)
        self.parent: block_0x0C
        self.name = brif.name
        self.location = brif.location
        """
        dbver30 001EC310 0025CC0823940002  60B00001 01A35802   02780000 64F80002'
        0025CC0823940002  fl_chidx_next_level
        60B00001 li_poicat
        01A35802 bladr_00
        0278 0000  id align?
        64F80002 li_fl_poicat_idx_0x11
        """
        # struct_MORE_0C = struct.Struct(">LLLLHHL")
        (int_fl_bla,
         int_fl_list,
         int_li_poi,    # 8:  LIST     pl_category_POI; // inblock list of POI categories country/city
         int_bla_00,    # 12: BL_ADDR  block_type_00;
         id,
         unk_align,
         int_li_poicat_last      # 20: v30: LIST li_poicat
         ) = struct_0C_S1_MORE.unpack(self.parent.read(brif.ptr_info, struct_0C_S1_MORE.size))

        if unk_align:        # dbver30 001EC310 000C 00 00 [0C:CITY] 0x64f80002
            # '0025 CC08 2394 0002   60B0 0001 01A3 5802    02780000 64F80002'
            raise ValueError(f"unk_align {unk_align} is not zero")
           
        #
        self.nxt_lev_chidx = FAR_LIST(struct_2UINT.pack(int_fl_bla, int_fl_list), self.parent.vdo)
        self.li_poicat = LIST(struct_UINT.pack(int_li_poi))
        self.id = id
        self.bladr_00 = BLADDR(struct_UINT.pack(int_bla_00), self.parent.vdo)     # bladdr size
        self.li_poicat_last = LIST(struct_UINT.pack(int_li_poicat_last))

        self.poi_categories = []
        # для каждой категории
        offset = self.li_poicat.ptr
        for _ in range(self.li_poicat.cnt):
            """
            S3
            POI_CATEGORY 3*DWORD
                0     QWORD   POIs  FAR_LIST
                8     WORD    en_POI_CATEGORY - enum тип, категория POI
                10    WORD    brand_ptr_start  В 0x0a - УКАЗЫВАЕТ НА НАЧАЛО СТРОКОВЫХ ДАННЫХ '''
                    !!! Из следующего POI_CATEGORY берется reference_addr_start для расчета
            ( 0045в798 000с 0007 0014 0210)
            """
            pcat = POI_CATEGORY(offset, self.parent)
            # if has addinfo
            if pcat.li_brands.cnt:
                ptr = pcat.li_brands.ptr
                for n in range(pcat.li_brands.cnt):
                    # struct_0C_S5_BRANDS: bladdr list pstr s_align; size = 12
                    brand = POI_BRAND(ptr, brif.parent)
                    pcat.brands.append(brand)
                    ptr += 12       # struct_0C_S5_BRANDS.size
            self.poi_categories.append(pcat)
            offset += POI_CATEGORY.size

        pass

    def get_POIs(self) -> list[POI]:
        """
        gets ALL pois chidxes from categories and from brands
        """
        pois_chidxes = []    # [(5686024, b'o', 1, 69206017), (5686024, b's', 1, 74973185)...]
        
        for pcat in self.poi_categories:
            pcat: POI_CATEGORY
            # chidxs of category
            # chidx_POIs = self.parent.vdo.get_ch_idxs(pcat.fl_0x11_chidx_POIs)
            for k, v in pcat.chidx_POIs.items():
                pois_chidxes.append(v)
                # DEBUG а точно ли указанные chidx - в блок 0x10?
                (_, _, one, _) = v
                if one != 1:
                    raise ValueError(f"value out is not 1, but {one}")
            # chidxs of category brands
            for brand in pcat.brands:
                brand: POI_BRAND
                for k, v in brand.chidx_POIs.items():
                    pois_chidxes.append(v)
                    # DEBUG а точно ли указанные chidx - в блок 0x10?
                    (_, _, one, _) = v
                    if one != 1:
                        raise ValueError(f"value brand out is not 1, but {one}")
                pass

        # sort
        pois_chidxes = list(dict.fromkeys(pois_chidxes))     # порядок сохраняется, дубликаты удаляются
        pois_chidxes_sorted = sorted(pois_chidxes, key=lambda x: x[0])  # по возрастанию
        all_pois = []
        # and group pois_chidxes, чтобы не перечитывать block_10
        for bladr10, group in groupby(pois_chidxes_sorted, key=lambda x: x[0]):
            # bla_0x10 = self.vdo.get_bladdr(bladr10)
            bl_0x10: block_0x10 = self.parent.vdo.get_block(self.parent.vdo.get_bladdr(bladr10))
            for (_, _, _, int_list) in group:
                li = LIST(struct_UINT.pack(int_list))
                pois = bl_0x10.read_pois(li)
                # yield poi
                all_pois += pois
            pass
        
        pass


# -------------------------------------------------------------------------
# -------------------------------------------------------------------------

if __name__ == '__main__':
    from QGIS_VDO.vdo.fixtures_vdo import vdo30, vdo34ee, vdobmv, vdo34bnl, vdoRu  # noqa

    vdo = vdobmv
    vdo = vdo34bnl
    # vdo = vdo34ee
    # vdo = vdo30

    if vdo is vdo34bnl:
        int_bla = 0xFE08
    elif vdo is vdobmv:
        int_bla = 0x01d1f
    elif vdo is vdo34ee:
        int_bla = 0x0d7308
    elif vdo is vdo30:
        int_bla = 0x01ec310

    c_block: block_0x0C = vdo.get_block(vdo.get_bladdr(int_bla))

    # check all brifs
    all_brifs = []
    offset = c_block.lis0_brif.ptr
    for _ in range(c_block.lis0_brif.cnt):
        brif = c_block.read_brif(offset)
        all_brifs.append(brif)
        offset += BRIF_ADDR.size

    all_brifs = [x for x in c_block.iter_brifs(c_block.lis0_brif)]

    brif = all_brifs[7]         # bnl 0xFE08 == 5

    city = c_block.read_item(brif)

    pois = city.get_POIs()

    print(all_brifs[0].bitemask)
    for item in all_brifs:
        print(f"{item.name} / {item.name_recovered} : {item.location} : {item.bitemask}")
    pass

    chidx = c_block.get_chidx_nexlev(item)

    pass

    """
    vdo34bnl 0000FE08 000C 00 00 [0C:CITY]    '35011001351702C8'   poi categories
    addinfo size = 0x0c , bl offset 7f000
    Bank:2 [b,k]
    addinfo 2134:0002 cnt:2  2134+1800 = 3934

    shop 2158:0001 cnt:1

    bladdr   list     pstr align
    00499308 39180001 3438 0000
    00499308 39240001 34f8 0000

    """
