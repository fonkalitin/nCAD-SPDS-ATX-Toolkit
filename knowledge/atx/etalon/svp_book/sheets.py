"""Состав учебных листов книги схем внешних.

Длины: 15 м до коробки, 250 м до аппаратной, 3 м местный TE→TT (как в эталоне).
Приборы по месту PG/TG на схемы внешних не выносятся.
AT — газоанализаторы, 3-проводные: «+» питание, «S» выход 4-20 мА, «-» общий минус.
LS — сигнализаторы, 4-проводные: «+»/«-» питание, «3»/«4» сухой контакт.
"""

CAB_AI = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0 (Синий)", hose="Герда-МГ-20-нг-LS-ХЛ", fit="РКн20")
CAB_DI = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 3x2x1,0 (Черный)", hose="Герда-МГ-25-нг-LS-ХЛ", fit="РКн25")
CAB_RTD = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0 (Синий)", hose="Герда-МГ-20-нг-LS-ХЛ", fit="РКн20")
CAB_GAS = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0 (Синий)", hose="Герда-МГ-20-нг-LS-ХЛ", fit="РКн20")

DROP, TRUNK, LOCAL = 15, 250, 3
AI, DI, RTD = ["+", "-"], ["+", "-", "3", "4"], ["1", "2", "3"]
GAS = ["+", "S", "-"]
TT = ["1", "2", "3", "+", "-"]


def ai(tag, param, place, route="jb"):
    return dict(tag=tag, param=param, place=place, terms=list(AI), length=TRUNK if route == "direct" else DROP,
                cab=CAB_AI, route=route)


def gas(tag, param, place, route="jb"):
    return dict(tag=tag, param=param, place=place, terms=list(GAS), length=TRUNK if route == "direct" else DROP,
                cab=CAB_GAS, route=route)


def di(tag, param, place, route="jb"):
    return dict(tag=tag, param=param, place=place, terms=list(DI), length=TRUNK if route == "direct" else DROP,
                cab=CAB_DI, route=route)


def te(tag, place, to):
    return dict(tag=tag, param="Температура", place=place, terms=list(RTD), length=LOCAL,
                cab=CAB_RTD, route="local", to=to)


def tt(tag, place):
    return dict(tag=tag, param="Температура", place=place, terms=list(TT), length=DROP,
                cab=CAB_AI, route="jb")


SHEETS = [
    dict(id="A_GAS", file="SVP_A_GAS", title="Площадка А. Загазованность",
         subsys="ПАЗ", jb="JBAI101",
         devices=[gas("AT1", "Загазованность", "Площадка А, у насосов Н-1/Н-2"),
                  gas("AT2", "Загазованность", "Площадка А, у насосов Н-1/Н-2")]),
    dict(id="A_LS_ESD", file="SVP_A_LS_ESD", title="Площадка А. Сигнализаторы ПАЗ",
         subsys="ПАЗ", jb="JBD101",
         devices=[di("LS1", "Уровень", "Насос Н-1, линия 1"),
                  di("LS2", "Уровень", "Насос Н-2, линия 1"),
                  di("LS3", "Уровень", "Насос Н-3, линия 1")]),
    dict(id="A_TANK_ESD", file="SVP_A_TANK_ESD", title="Площадка А. Уровень ёмкостей ПАЗ",
         subsys="ПАЗ", jb="JBD102",
         devices=[di("LS4", "Уровень", "Ёмкость Б-1"),
                  di("LS12", "Уровень", "Ёмкость Б-2"),
                  di("LS14", "Уровень", "Ёмкость Б-3")]),
    dict(id="A_PT", file="SVP_A_PT", title="Площадка А. Давление ёмкостей",
         subsys="РСУ", jb="JBAI102",
         devices=[ai("PT2", "Давление", "Ёмкость Б-1"),
                  ai("PT3", "Давление", "Ёмкость Б-2"),
                  ai("PT4", "Давление", "Ёмкость Б-3")]),
    dict(id="A_TT", file="SVP_A_TT", title="Площадка А. Температура затворной жидкости",
         subsys="РСУ", jb="JBAI103",
         devices=[te("TE1", "Насос Н-1, обратная линия затворной жидкости", "TT1"),
                  tt("TT1", "Насос Н-1, у TE1"),
                  te("TE2", "Насос Н-2, обратная линия затворной жидкости", "TT2"),
                  tt("TT2", "Насос Н-2, у TE2"),
                  te("TE3", "Насос Н-3, обратная линия затворной жидкости", "TT3"),
                  tt("TT3", "Насос Н-3, у TE3")]),
    dict(id="A_LS_DCS", file="SVP_A_LS_DCS", title="Площадка А. Сигнализаторы РСУ",
         subsys="РСУ", jb="JBD103",
         devices=[di("LS11", "Уровень", "Ёмкость Б-1"),
                  di("LS13", "Уровень", "Ёмкость Б-2"),
                  di("LS15", "Уровень", "Ёмкость Б-3")]),
    dict(id="POST_GAS", file="SVP_POST_GAS", title="Пост арматуры. Загазованность",
         subsys="ПАЗ", jb="JBAI104",
         devices=[gas("AT3", "Загазованность", "Пост арматуры"),
                  gas("AT4", "Загазованность", "Пост арматуры")]),
    dict(id="PARK_GAS_NW", file="SVP_PARK_GAS_NW", title="Парк ёмкостей. Загазованность северо-запад",
         subsys="ПАЗ", jb="JBAI105",
         devices=[gas("AT5", "Загазованность", "Обвалование, северо-запад"),
                  gas("AT6", "Загазованность", "Обвалование, север"),
                  gas("AT7", "Загазованность", "Обвалование, север")]),
    dict(id="PARK_GAS_NE", file="SVP_PARK_GAS_NE", title="Парк ёмкостей. Загазованность северо-восток",
         subsys="ПАЗ", jb="JBAI106",
         devices=[gas("AT8", "Загазованность", "Обвалование, северо-восток"),
                  gas("AT9", "Загазованность", "Обвалование, восток"),
                  gas("AT10", "Загазованность", "Обвалование, восток")]),
    dict(id="PARK_GAS_SE", file="SVP_PARK_GAS_SE", title="Парк ёмкостей. Загазованность юго-восток",
         subsys="ПАЗ", jb="JBAI107",
         devices=[gas("AT11", "Загазованность", "Обвалование, юго-восток"),
                  gas("AT12", "Загазованность", "Обвалование, юг"),
                  gas("AT13", "Загазованность", "Обвалование, юг")]),
    dict(id="PARK_GAS_SW", file="SVP_PARK_GAS_SW", title="Парк ёмкостей. Загазованность юго-запад",
         subsys="ПАЗ", jb="JBAI108",
         devices=[gas("AT14", "Загазованность", "Обвалование, юго-запад"),
                  gas("AT15", "Загазованность", "Обвалование, запад")]),
    dict(id="TANK_A_LS", file="SVP_TANK_A_LS", title="Резервуар Р-1. Верхний уровень",
         subsys="ПАЗ", jb="JBD104",
         devices=[di("LS18", "Уровень", "Резервуар Р-1, HH"),
                  di("LS19", "Уровень", "Резервуар Р-1, HH")]),
    dict(id="TANK_B_LS", file="SVP_TANK_B_LS", title="Резервуар Р-2. Верхний уровень",
         subsys="ПАЗ", jb="JBD105",
         devices=[di("LS20", "Уровень", "Резервуар Р-2, HH"),
                  di("LS21", "Уровень", "Резервуар Р-2, HH")]),
    dict(id="TANK_C_LS", file="SVP_TANK_C_LS", title="Резервуар Р-3. Верхний уровень",
         subsys="ПАЗ", jb="JBD106",
         devices=[di("LS22", "Уровень", "Резервуар Р-3, HH"),
                  di("LS23", "Уровень", "Резервуар Р-3, HH")]),
    dict(id="VESSEL_A_ESD", file="SVP_VESSEL_A_ESD", title="Ёмкость Е-1. ПАЗ",
         subsys="ПАЗ", jb="JBAI109",
         devices=[ai("LT8", "Уровень", "Ёмкость Е-1"),
                  gas("AT16", "Загазованность", "Площадка у ёмкости Е-1"),
                  di("LS17", "Уровень", "Ёмкость Б-4", route="direct")]),
    dict(id="VESSEL_A_DCS", file="SVP_VESSEL_A_DCS", title="Ёмкость Е-1 / насос Н-4. РСУ",
         subsys="РСУ", jb="JBAI110",
         devices=[te("TE4", "Насос Н-4, обратная линия затворной жидкости", "TT4"),
                  tt("TT4", "Насос Н-4, у TE4"),
                  ai("PT1", "Давление", "Ёмкость Б-4"),
                  di("LS16", "Уровень", "Ёмкость Б-4", route="direct")]),
    dict(id="VESSEL_C_ESD", file="SVP_VESSEL_C_ESD", title="Ёмкость Е-3. ПАЗ",
         subsys="ПАЗ", jb="JBAI111",
         devices=[ai("LT9", "Уровень", "Ёмкость Е-3"),
                  gas("AT20", "Загазованность", "Площадка у ёмкости Е-3"),
                  di("LS25", "Уровень", "Ёмкость Б-5", route="direct")]),
    dict(id="VESSEL_C_DCS", file="SVP_VESSEL_C_DCS", title="Ёмкость Е-3 / насос Н-5. РСУ",
         subsys="РСУ", jb="JBAI112",
         devices=[te("TE5", "Насос Н-5, обратная линия затворной жидкости", "TT5"),
                  tt("TT5", "Насос Н-5, у TE5"),
                  ai("PT5", "Давление", "Ёмкость Б-5"),
                  di("LS24", "Уровень", "Ёмкость Б-5", route="direct")]),
    dict(id="SEAL_LS", file="SVP_SEAL_LS", title="Гидрозатвор ГЗ-1",
         subsys="РСУ", jb="JBAI113",
         devices=[ai("LT10", "Уровень", "Гидрозатвор ГЗ-1"),
                  di("LS26", "Уровень", "Гидрозатвор ГЗ-1", route="direct")]),
    dict(id="VESSEL_B_LT", file="SVP_VESSEL_B_LT", title="Ёмкость Е-2. Уровень",
         subsys="РСУ", jb="",
         devices=[ai("LT5", "Уровень", "Ёмкость Е-2", route="direct")]),
    dict(id="RACK_A_GAS", file="SVP_RACK_A_GAS", title="Эстакада путей. Загазованность",
         subsys="ПАЗ", jb="JBAI114",
         devices=[gas("AT17", "Загазованность", "Эстакада путей, запад"),
                  gas("AT18", "Загазованность", "Эстакада путей, центр"),
                  gas("AT19", "Загазованность", "Эстакада путей, восток")]),
    dict(id="RACK_B_GAS", file="SVP_RACK_B_GAS", title="Эстакада налива. Загазованность",
         subsys="ПАЗ", jb="JBAI115",
         devices=[gas("AT21", "Загазованность", "Пост налива 2"),
                  gas("AT22", "Загазованность", "Пост налива 1")]),
]

BY_ID = {s["id"]: s for s in SHEETS}
