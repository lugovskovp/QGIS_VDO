"""
Самый первый, 0й блок type = 0x12

08  LIST    ptr to FAR_LIST to bl_07 -
    almanach OFFSET_LIST_PTR_07_LST_WORLD_SCALES = 0x08
0c  FAR_LIST bl_0b - ch_list_countries          OFFSET_FARLIST_0B_CH_COUNTRYES = 0x0C
14  BLADDR bl_13    - bibliografy block -       OFFSET_BLADDR_13_BIBLIOGR = 0x14
18  const_word  0001    sense unknown
1a  word    DB version  -                       OFFSET_DB_REVISION = 0x1a
1c  dword   may by max segs in packed block = 0000000c ?????? unknown
20  const_word  0001    sense unknown
22  word    max segs in block after unarc (08h, 60h)
24  LIST    posible block types? 1f, without 05         OFFSET_KNOWN_BLOCK_TYPES = 0x24
28  LIST unknown, pairs word values like num-val   OFFSET_MAY_BE_HUFFMAN_THREE = 0x28
2c  word    segment size in bytes   0800h or 0200h      OFFSET_ONE_SEG_SIZE
2e  word  0001 in dbrev=22, 0002 in dbrev=1e    sense unknown
30  const_dword     0,   sense unknown
далее в 30 и 34 версиях - разные значения
    ____DB_REV == 30/0x1E
34  BLADDR  07_LST_WORLD_SCALES (сюда из off=08 OFFSET_LIST_PTR_07_LST_WORLD_SCALES)
    - альманах
38  const_dword     00010000,   sense unknown
3c word[1f] - похоже на отсортированный по возрастанию  перечень возможных типов блоков
     (сюда из off=24 OFFSET_KNOWN_BLOCK_TYPES)
7a  const_word[0d] - 0,   sense unknown
94  массив пар word, (сюда из off=28)
    ____DB_REV == 34/0x22
34  Rectangle(area?) A: coo left bott + coo right up
44  FAR_LIST    bl_0b - ch_list_countries (=off=08)
4c  LIST содержимое CD,  (021c 0019)- 25 типов (word type, 0000-align, bladdr idxidx08,
    bl_type_start, bl_type_end)
50  Rectangle(area?) B: coo left bott + coo right up
60  BLADDR  07_LST_WORLD_SCALES (сюда из off=08 OFFSET_LIST_PTR_07_LST_WORLD_SCALES)
    - альманах
64  const_dword     00010000,   sense unknown
68  word[1f] - похоже на отсортированный по возрастанию  перечень возможных типов
    блоков (сюда из off=24 OFFSET_KNOWN_BLOCK_TYPES)
a6  массив пар word, (сюда из off=28 OFFSET_MAY_BE_HUFFMAN_THREE)
21a const_word = 0000, align?    sense unknown
21c карта размещения групп блоков на CD, кроме 08, 09, 19, 1a, 1b, 1f
    word type, const_word = 0 align, bladr_08, first_bl, end_bl (size=0x10)

    
3. Resolution of RECORD_SIZE_TABLE Mapping & OS-9 Dual Module Architecture
The mapping between BLOCK_TYPE and RECORD_SIZE_TABLE section indices is not stored as a unified table on disc.
Instead, it is split across the two primary OS-9 navigation modules, each maintaining an isolated
Global Data Area (GDA, register a6):

A. Map-Rendering Engine (pbp / db_pub)
Copies the disc's RECORD_SIZE_TABLE into its private GDA at -$71cc(a6), accessed as -(0x71cc - 2*idx)(a6).
Hardcodes the section indices for rendering blocks:
0x00: T[0x05], T[0x06], T[0x08], T[0x09], T[0x0B], T[0x0C], T[0x0F], T[0x10], T[0x12], T[0x13], T[0x14], T[0x15],
T[0x40], T[0x4C], T[0x59].
0x0E: T[0x2B], T[0x2D], T[0x41], T[0x42], etc.
0x14, 0x15, 0x16: T[0x3A], T[0x3B], T[0x3C], T[0x3D], T[0x3F].
Non-rendering blocks (0x10, 0x12, etc.): In dispatcher 0x3698, blocks > 0x0E not matched by specific
decoders jump to 0x36d2. Here, pbp calculates size = sectors * 2048, pushes val = 0,
and calls bsr.w $6a06 (memset(dest, 0, size)), zeroing the buffer because map-rendering does not display
routing-only structures.

B. Routing Engine (rpmod)
Operates in its own distinct GDA where the table base is -$7ee8(a6) with cell offset -$7ee8 + (ID * 2).
Factory Defaults (01af8a): Pre-loads 66 hardcoded default constants for IDs 0x01..0x42 (from -$7ee6(a6) to -$7e64(a6)).
Dynamic Disc Override (01b122): Inspects the Superblock. If DB-REL >= 18 (read from +0x1A),
reads the descriptor at +0x28 (0x00A6 on DB-REL 34) and dynamically overwrites
RAM cells (move.w $2(a1), (a0, d0.l * 2)) with values from the disc for all entries ID <= 0x42.
Used extensively (over 100 occurrences) across rpmod for element stride calculation, division
to count records (divs.l -$7ebe(a6), d1), and parcel traversal. Entries with ID > 0x42 are ignored by rpmod.
"""
from __future__ import annotations  # Обязательно на самой первой строчке файла

# noqa: E501

from QGIS_VDO.vdo.enums import BlockType
from QGIS_VDO.vdo.datatypes import VDO_FILE, BLADDR, FAR_LIST
# from QGIS_VDO.vdo.datatypes import OFFSET_DB_REVISION, OFFSET_ONE_SEG_SIZE
from QGIS_VDO.vdo.geotypes import COORD
from QGIS_VDO.vdo.block_base import block_base


OFFSET_LIST_PTR_07_LST_WORLD_SCALES = 0x08      # 00 34 00 01

OFFSET_FARLIST_0B_CH_COUNTRYES = 0x0C       # RU 00 00 03 01 00 0c 00 14

OFFSET_BLADDR_13_BIBLIOGR = 0x14      # RU 00 00 01 01 00 01 00 1e

OFFSET_ALLWAYS_12 = 0x1e
OFFSET_MAX_SEGS_UNPACKED_SH = 0x22


OFFSET_KNOWN_BLOCK_TYPES = 0x24     # list(0068 001F) - типы блоков по возрастанию от 00 до 1E # noqa 

OFFSET_SEEMS_LIKE_HUFFMAN_WEIGHTS = 0x28  # list(00a6 005d) - похоже на список весов дерева хафмана  # noqa 
# начальный адрес таблицы весов и количество элементов.

# -------- only in dbrev 34
OFFSET_FARLIST_0B_CH_COUNTRYES_num2 = 0x44  # only in dbrev 34
OFFSET_CD_MAP_BLOCKS = 0x4c
OFFSET_AREA_A = 0x34
OFFSET_AREA_B = 0x50


class block_0x12(block_base):
    """Самый первый, 0-й, уникальный и единственный блок (type = 0x12)."""

    # Жестко фиксируем локальные свойства экземпляра дочернего класса.
    # Свойства родителя ('vdo', 'is_unpacked', и др.) здесь НЕ дублируются.
    __slots__ = ('cd_map',)

    def __init__(self, unused_bladdr: BLADDR) -> None:
        vdo: VDO_FILE = unused_bladdr.vdo
        # Принудительно инициализируем базовый класс с адресом нулевого блока
        bladdr0x12 = BLADDR(b'\x00\x00\x00\x01', vdo)
        
        # Вызов super().__init__ создаст все слоты родительского класса
        super().__init__(bladdr0x12)
        
        # Инициализируем наш слот. Запись в некомпилированные атрибуты теперь вызовет AttributeError
        self.cd_map = None
        
        # В русской версии (dbrev == 30) карты размещения блоков на CD вообще нет
        if self.dbrev == 34:
            CD_MAP_ITEM_SIZE = 0x10
            self.cd_map = {}
            l_cd_map = self.read_list(OFFSET_CD_MAP_BLOCKS)
            
            for i in range(l_cd_map.cnt):
                # Структура элемента: zTzz (4b), BLADDR idxidx08 (4b), BLADDR firstBl (4b), BLADDR lastBl (4b)
                raw = self.read(l_cd_map.ptr + i * CD_MAP_ITEM_SIZE, CD_MAP_ITEM_SIZE)
                
                # Достаем байт типа ДО попытки преобразования в Enum
                type_byte = raw[1]
                
                try:
                    block_type = BlockType(type_byte)
                except ValueError:
                    # Жестко роняем приложение, как и задумано, но с понятным сообщением
                    raise ValueError(
                        f"Все типы блоков известны, но встретился неизвестный тип: 0x{type_byte:02X}"
                    )
                
                idxidx08 = BLADDR(raw[4:8], self.vdo)
                first = BLADDR(raw[8:12], self.vdo)
                last = BLADDR(raw[12:16], self.vdo)
                
                self.cd_map[block_type] = {
                    "first": first,
                    "last": last,
                    "idxidx08": idxidx08
                }

    # -------------------------------------------------------
    # Свойства блока (Вычитка флагов и адресов связанных блоков)

    @property
    def likely_const_ALLWAYS_12(self) -> int:
        """Предположительно: максимальное количество сегментов в распакованном блоке."""
        return self.ushort(OFFSET_ALLWAYS_12)

    @property
    def likely_MAX_SEGS_UNPACKED(self) -> int:
        """Вероятно, максимальное количество сегментов в распакованном виде."""
        return self.ushort(OFFSET_MAX_SEGS_UNPACKED_SH)

    @property
    def bladdr_bibliogr(self) -> BLADDR:
        """Возвращает адрес блока BIBLIOGR (тип 0x13)."""
        return self.read_bladdr(OFFSET_BLADDR_13_BIBLIOGR)

    @property
    def bladdr_scales(self) -> BLADDR:
        """Возвращает адрес блока SCALES (тип 0x07)."""
        li_scales = self.read_list(OFFSET_LIST_PTR_07_LST_WORLD_SCALES)
        return self.read_bladdr(li_scales.ptr)

    def get_farlist_ch_country(self) -> FAR_LIST:
        """Возвращает структуру FAR_LIST для стран CH_country (тип 0x0b)."""
        return self.read_farlist(OFFSET_FARLIST_0B_CH_COUNTRYES)

    @property
    def bladdr_ch_country(self) -> FAR_LIST:
        """Возвращает адрес BLADDR из структуры FAR_LIST стран CH_country."""
        return self.get_farlist_ch_country().bladdr

    # -------------------------------------------------------
    # Географические границы прямоугольных областей карты

    @property
    def area_A(self) -> tuple[COORD, COORD] | None:
        """Ограничивающий прямоугольник области A (left_bottom, right_top)."""
        if self.dbrev != 34:
            return None
        lb = self.read_coord(OFFSET_AREA_A)
        rt = self.read_coord(OFFSET_AREA_A + COORD.size)
        return (lb, rt)

    @property
    def area_B(self) -> tuple[COORD, COORD] | None:
        """Ограничивающий прямоугольник области B (left_bottom, right_top)."""
        if self.dbrev != 34:
            return None
        lb = self.read_coord(OFFSET_AREA_B)
        rt = self.read_coord(OFFSET_AREA_B + COORD.size)
        return (lb, rt)

    
"""
# noqa: E501


    def get_huf_pair(self):
        ''' DEBUG '''
        l_ht = self.list(OFFSET_MAY_BE_HUFFMAN_THREE)
        PAIR_REC_LEN = 4
        for off in range(l_ht.ptr, l_ht.ptr+(PAIR_REC_LEN * l_ht.cnt), PAIR_REC_LEN):
            (ch, val) = (self.ushort(off), self.ushort(off+2))
            yield (ch, val)
"""
# -------------------------------------------------------------------------

if __name__ == '__main__':
    
    vdo2 = VDO_FILE()

    fpath30 = 'c:\\DIY\\VDO\\db_src\\NAV_DB\\carindb'
    vdo30 = VDO_FILE(fpath30)

    fpath34 = 'c:\\DIY\\VDO\\db_src\\1. BNL_13_14\\carindb'
    vdo34 = VDO_FILE(fpath34)

    fpathRu = 'c:\\DIY\\VDO\\db_src\\ru_2013\\ru\\carindb'
    vdoRu = VDO_FILE(fpathRu)

    fpathbmw = 'c:\\DIY\\VDO\\db_src\\bmw34-2010\\DB\\DB_0'
    vdobmv = VDO_FILE(fpathbmw)

    vdo = vdobmv
    vdo = vdo34
    vdo = vdoRu
    bla = BLADDR(b'\x00\x00\x00\x01', vdo)

    tos = block_0x12(bla)

    from QGIS_VDO.vdo.datatypes import LIST
    li0 = LIST(b'\x01\x00\x00\x10')
    li_WORLD_SCALES = tos.read_list(OFFSET_LIST_PTR_07_LST_WORLD_SCALES)

    # v30: T = LIST(jffset_0x28), OFFSET_SEEMS_LIKE_HUFFMAN_WEIGHTS
    T = {}
    li_t = LIST(tos.read(OFFSET_SEEMS_LIKE_HUFFMAN_WEIGHTS, 4))
    offset = li_t.ptr
    for c in range(li_t.cnt):
        k = tos.ushort(offset)
        v = tos.ushort(offset + 2)
        key = f"0x{k:02X}"
        T[key] = v
        offset += 4

    print(T)

    ba0x13 = tos.bladdr_bibliogr
    ba0x07 = tos.bladdr_scales
    ba0x0b = tos.bladdr_ch_country

    coo1 = tos.read(OFFSET_AREA_A, 8)
    # b'\x06\xe6y\xaa\x0b\xb1\xde\x1f'
    # b'\nlvM\x10_\xf3\xf9'
    coo2 = tos.read(OFFSET_AREA_B + 8, 8)
    # b'(\xc7\xb2\xb8\x17)\x94p'
    # b'\x0cS\xbd\xcb\x11\xb7\x02='

    fl_CH_COUNTRYES = tos.farlist(OFFSET_FARLIST_0B_CH_COUNTRYES)
    fl_CH_COUNTRYES2 = tos.farlist(OFFSET_FARLIST_0B_CH_COUNTRYES_num2)
    
    # bmw
    # a (35.317104N 9.161808W, 70.479517N 93.151702E)
    # b (41.282694N 19.767135E, 70.479517N 93.151702E)
    # bnl
    # a (49.450295N 1.478463E, 55.251335N 7.226644E)
    # b (49.450295N 2.555703E, 55.251335N 7.226644E)
    # rus
    # a (35.317104N 9.161808W, 70.479517N 149.996368E)
    # b (41.282694N 19.767135E, 70.479517N 149.996368E)
    pass

'''
# noqa: E501
b'\x00\x00\x02\x01'
b'\x00\x00\x01\x01'


    MAP__05k200 	= 0x14  # scale 5   14_MAP_POLI_5_k200	//[5] 5(9:200h)-0x14
    MAP__06k80 	= 0x15  	# scale 6   15_MAP_POLI_6_k80	//[6] 6(7:80h)-0x15
    MAP__07k40 	= 0x16  	# scale 7   16_MAP_POLI_7_k40	//[7] 7(6:40h)-0x16
                            #								//[8] - всегда всё 0.
    MAP__09k100 	= 0x1c  # scale 9   1c_MAP_POLI_9_k100	//[9]  9(8:100h)-0x1c
    MAP__10k400 	= 0x1d  # scale 10  1d_MAP_POLI_10_k400 //[10] a(a:400h)-0x1d
    MAP__11k_11	= 0x1e  # scale 11  1e_MAP_POLI_11			//[11] b(b:666h)-0x1e

//--- 010 Editor v13.0.1 Binary Template
#ifndef H_VDO_INC_0x12
#define H_VDO_INC_0x12

/*
BT_0x12 первый блок - размером х800, даже если потом переопределится
BTYPE_FORMAT
*/
struct BTYPE_FORMAT;
struct BLOCKS_ON_CD;
//---------------------------------------;
typedef struct{
//header start
    // local ushort DB_BLOCK_SIZE = 0x800;
    BL_HEAD head; // заголовок
    local ushort size <format=hex, hidden=true> = head.addr.size * 0x800; // size of this block
    local uint   offset <hidden=true> = head.addr.offset;     // absolute block offset

    LIST    ptr_to_07_LST_WORLD_SCALES;//ptr2 far ptr 2 - 07_LST_WORLD_SCALES
    FAR_LIST ch_countryes;//_0B_chars_countries
    FAR_LIST bd_description;//_13_carindb_info
    CONST_S zero(0);
    WORD    global_max_block_len <bgcolor=cLtGreen,fgcolor=cRed> ;
    // Maximal blocks qty in one block,  waz CONST_I mb_qty_scales_in_0x07(0x0c);

    CONST_I hz_10008(0x10008);//bmw - 10060
    LIST    mb_knownBlockTypes; // except: 5, 1f,
    LIST    like_askii_list; //1-c 2-10, 3-8 4-1c 5-8
    // 02 - no coords and addinfo
    WORD    global_block_size <bgcolor=cLtGreen,fgcolor=cRed> ;
    CONST_S is_34(1);
    CONST_I zero(0);
    if (IS_OFICIAL_MAP){  //DB v34 - 13_14 years files
        LON_LAT corner_bott_left, corner_upper_right;
// bnl 49,45N 1.5E - 55.25N 7.22E
// ee  41.26N 12.1E - 59.89N 29.7E
        FAR_LIST ch_countryes_again;
        LIST     CD_offsets_map;
        LON_LAT  corn_bott_left, corn_upper_right;
    }
    FAR_LIST almanach_07_LST_WORLD;

    struct{
        struct{
            byte zero;
            en_BL_TYPE type;
        }mb_bl_types [ mb_knownBlockTypes.cnt ]
            <format=hex,bgcolor=cLtBlue,fgcolor=cBlue, optimize=true>;
    }FoldTypes;

    if(!IS_OFICIAL_MAP){ struct{WORD z1; QWORD z1,z2,z3;}zero<fgcolor=cGray>;}

    BTYPE_FORMAT  items[ like_askii_list.cnt ]<format=hex, fgcolor=cBlue>;

    if (IS_OFICIAL_MAP){  //DB v34 - 13_14 years files
        WORD align;
        //BLOCKS_ON_CD cd1;
        //BLOCKS_ON_CD cd2;
        BLOCKS_ON_CD cd_map[CD_offsets_map.cnt]<optimize=false>;
    }
}BT_0x12<read=Read_BT_0x12>;
string Read_BT_0x12(BT_0x12 &a){
    return "database description";
}
//------------------------------------

// BTYPE_FORMAT pointer to data and data
// in carinds ee and bnl both ARRAYs[92] is equal
// but in rus - differs from ee and bnl starting from [22] item
// in all 3 - last (??) 3 items - not by ordered
typedef struct{
    WORD   num <format = hex>;
    WORD   val <format = hex, fgcolor=cDkGreen>;
}BTYPE_FORMAT <read=Read_BTYPE_FORMAT>;
string Read_BTYPE_FORMAT(BTYPE_FORMAT &a){
    local string s;
//    SPrintf(s, "%02i\t %02i %02X - %02X [%o] %i",
//            a.num-1, a.num, a.num, a.val, a.val, a.val);
SPrintf(s, "%02i\t %i", a.num, a.val);
Printf("%s\n",s);
    return s;
}
//BTYPE_FORMAT 346543 618610
// --------------------------------------------------------------------

typedef struct{
//bnl 4801800h - 00 90 03: 08 exist, type 08 only one rec
// bnl 4901800h - 00 92 03: 04 exist - 00 - 01 08 - crypted
// bnl 9006000h - 01 20 0c:03 exist -00- 0105 crypted Fg:Fg:0xFFFFE0 Bg:0xFF8080
    uchar align <fgcolor=0xFFFFE0, bgcolor=0xFF8080>;
    en_BL_TYPE  en_block_data_type<format=hex, fgcolor=0xFFFFE0, bgcolor=0xFF8080>;// <format=hex, fgcolor=0xFFFFE0, bgcolor=0xFF8080>;
    WORD    zero_value <fgcolor=cGray>; //, hidden=true
    BL_ADDR almanac_idxidx08;    //bnl 4801800h - 00 90 03: 08 exist, type 08 only one rec
    BL_ADDR first_block_data;    // bnl 4901800h - 00 92 03: 04 exist - 00 - 01 08 - crypted
    BL_ADDR last_block_data;    // bnl 9006000h - 01 20 0c:03 exist -00- 0105 crypted
//  08/03/03 1e;  ||||10/10 11; 11/11 12; 12/12 13; 13/13 17;  17/17 18; 18/18 00;
}BLOCKS_ON_CD <read=Read_BLOCKS_ON_CD>;
string Read_BLOCKS_ON_CD(BLOCKS_ON_CD &a){
    local string s;
    SPrintf(s, "Bl. from 0x%06X to 0x%06X - %02X--%s (idx: 0x%06X)",
        a.first_block_data.raw, a.last_block_data.raw,
        a.en_block_data_type, EnumToString(a.en_block_data_type),
        a.almanac_idxidx08.raw);
    return s;
}
// --------------------------------------------------------------------

#endif
'''
