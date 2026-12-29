# Геометрия полки выноски

Объект: «АТХ Материал полки». Процедура описывает Implementation1, Header и grips. Байтовое копирование контролов формы и WPF сюда не входят.

Текст полки читается из фактического поля `UText`. Совпадение `ClassName` не переносит проверку слотового клона на плоскую строку состава.

## Контракт

```
остриё → линия выноски → колено → полка в сторону от острия
текст на полке, прижат к колену; глифы всегда слева направо
```

```
MoveToA(mp);
LineToA(mp+oX*LeadX+oY*LeadY,1,1);
LineToA(mp+oX*ShelfEndX+oY*LeadY,1,1);
UText(mp+oX*TextX+oY*(LeadY+1),0,3.5,1,0,MatPos,TexAlign,2);
```

Графика пишется ASCII.

## Сторона полки

| `LeadX` | `ShelfDir` | `ShelfEndX` | `TextX` | `TexAlign` |
|---|---|---|---|---|
| `>= 0` | `+1` | `LeadX+ShelfW` | `LeadX+Pad` | `0` |
| `< 0` | `-1` | `LeadX-ShelfW` | `LeadX-Pad` | `2` |

`Pad = 0.5*CharW`. `ShelfTail = 0.2*CharW`. `ShelfW = textW + Pad + ShelfTail`. Для строк из шести и более символов `CharFactor=0.72`, иначе `0.6`. `TextH=3.5`.

Если `TexAlign=2` не выравнивает текст вправо, используется левый край `TextX=LeadX-Pad-textW` и повторная проверка.

## Обновление после записи полей

Запись Public-полей меняет вычисляемые свойства и может оставить старый `GeometryCache`. После записи вызывается `McEntity.Update()`. Повтор того же обновления сохраняет геометрию. Индекс передаётся числом.

Новая строка начинается с `Index=0` и пустым `MatPos`. Пересчёт области входит в порядок ввода материала. Текст полки сверяется с `MatPos` после пересчёта и после удаления.

Десятый индекс отображается как `Prefix.1O`.

## Grips

| Grip | Роль |
|---|---|
| 0 | остриё |
| 1 | колено: задаёт `LeadX`/`LeadY`, затем `UpdateDisplay()` |

```
pntGrip1 = pntOrigin + getPerp(vecDirection)*LeadY - getPerp(vecPlane)*LeadX
```

Grip колена не растягивает `ShelfW`.

Вставка с резиной: [13](13_INSERT_LEADER.md). Формы: [31](31_NATIVE_FORMS_PLAYBOOK.md).
