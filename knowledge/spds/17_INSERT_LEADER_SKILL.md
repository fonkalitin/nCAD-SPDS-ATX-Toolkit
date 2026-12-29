# Вставка: резина линии выноски

Процедура применяется, когда при вставке параметрического объекта нужно тянуть ножку или головку. Перемещение колена после вставки — grips в [16](16_CALLOUT_SHELF_SKILL.md).

## Минимальный Header

```mcs
function ActHeader {
    NSelect=1;
    NPart=2;
    OnDlgBeforeSelectParam=0;
    ShowWhenSelPnt=1;
    Protected(..., dynamic_selection);
};
```

## Обработчики

```mcs
function BeforeConnect(){
    ResetLastConstraint();
    dynamic_selection=TRUE;
    LeadX=0;
    LeadY=0;
};

function OnConnect(){
    if(rPart == 0) {
        strPromt="Укажите точку вставки выноски";
        NoVectorSelect=1;
        Handled=OBJ_HANDLED;
    };
};

function OnDialog {
    ShowForm("MainForm");
    dynamic_selection=FALSE;
};

function OnSelectParam {
    if(rPart == 0) {
        if(dynamic_selection == FALSE) {
            BreakCur=1;
            OnDialog();
        } else {
            if(abs(rXcoord) < 5) { LeadX=0; } else { LeadX=rXcoord; };
            if(abs(rYcoord) < 5) { LeadY=0; } else { LeadY=rYcoord; };
            UpdateDisplay();
        };
    };
    if(rPart == 1) {
        BreakAll=1;
        dynamic_selection=FALSE;
        UpdateDisplay();
    };
};
```

## Наблюдаемые отказы

| Условие | Результат |
|---|---|
| `NPart=0` | остриё и ориентация, резины нет |
| `NSelect=0` | обработчики не вызываются |
| `NoVectorSelect` только в `BeforeConnect` | резина не стартует |
| `\r\r\n` в Header | объект не вставляется |
| правка другого MCSUID | на проверяемом элементе изменений нет |
| `BreakAll` вместо `BreakCur` и `OnDialog` | двойной щелчок не открывает диалог |
| `ShowForm("MainForm")` при форме `CustomForm` | пустой диалог клона |

После записи в базу элементов проверяются отсутствие `\r\r\n`, `NSelect=1` и наличие `OnConnect`. Затем база перечитывается, объект вставляется заново.

Канон вставки: [13](13_INSERT_LEADER.md).
