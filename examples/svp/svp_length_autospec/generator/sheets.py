# -*- coding: utf-8 -*-
"""Состав листа для примера с автоспецификацией.

Повторяет эталонный лист «Насосная №1. Давление бачков» из учебной книги
(три преобразователя давления PT2/PT3/PT4 через коробку JBAI02, магистраль 250 м
в аппаратную, подсистема РСУ). Данные условные, учебный пример.
"""

CAB_AI = dict(mark="ИнСил-ОЭз-нг(А)-FRLS 2x2x1,0 (Синий)", hose="Герда-МГ-20-нг-LS-ХЛ", fit="РКн20")
DROP, TRUNK = 15, 250
AI = ["+", "-"]


def ai(tag, param, place, route="jb"):
    return dict(tag=tag, param=param, place=place, terms=list(AI),
                length=TRUNK if route == "direct" else DROP, cab=CAB_AI, route=route)


SHEETS = [
    dict(id="NS_PT", file="SVP_LENGTH_AUTOSPEC_r2", title="Насосная №1. Давление бачков",
         subsys="РСУ", jb="JBAI02",
         devices=[ai("PT2", "Давление", "Бачок Б-1"),
                  ai("PT3", "Давление", "Бачок Б-2"),
                  ai("PT4", "Давление", "Бачок Б-3")]),
]
BY_ID = {s["id"]: s for s in SHEETS}
