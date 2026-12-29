# Шаблоны MultiCAD и MCS

Шаблоны копируются в проект плагина. Ссылки на управляемые DLL берутся из установленного nanoCAD: `C:\Program Files\Nanosoft\nanoCAD x64 26.0\bin_nPlat`.

| Файл | Назначение |
|---|---|
| `01_PluginEntry_IExtensionApplication.cs` | точка входа |
| `02_CommandMethod_Registration.cs` | команды |
| `03_GlobalEvents_Subscription.cs` | события документа |
| `04_Selection_ObjectFilter.cs` | выбор объектов |
| `05_ParamObj_ExValue_Operations.cs` | параметры СПДС |
| `06_McTable_Operations.cs` | таблицы |
| `07_MCDI_Database_Import.cs` | импорт MCDI |
| `08_McUMarker_Operations.cs` | маркеры |
| `09_CustomEntity_Skeleton.cs` | CustomEntity |
| `10_WPF_UI_NanoCadChild.cs` | окно WPF |
| `11_ObjectTraversal_ReferenceItems.cs` | обход связей |
| `12_GSMarker_Constants.cs` | GSMarker |
| `13_DocumentCustomProperties.cs` | свойства документа |
| `14_Highlight_Selection_Helper.cs` | подсветка |
| `15_McFormat_PlotOperations.cs` | форматы и печать |
| `16_PluginExceptionHandling.cs` | обработка ошибок UI |
| `17_AttributeMapping_ConfigDriven.cs` | сопоставление атрибутов |
| `18_ParObjResolver_Pattern.cs` | получение ParamObj |
| `19_McUMarker_FeedBackLink.cs` | связь маркера |
| `20_MarkerPropertyReference_RtfLink.cs` | RTF-ссылка свойства |
| `21_MarkerBidirectionalPair_Scenario.cs` | двусторонняя связь маркеров |
| `22_McFormat_SpdsOperations.cs` | форматы СПДС |
| `23_McParametricObject_Operations.cs` | параметрические объекты |
| `24_McGroup_SpdsOperations.cs` | группы СПДС |
| `csproj/PluginTemplate.csproj` | проект плагина |
| `mcs/MCDI_Insert_Leader_Rubberband.header.snippet.mcs` | вставка с резиной |
| `mcs/MCDI_PIDR_Object_Starter.object.mcs` | каркас объекта |
| `mcs/MCDI_PIDR_Object_Starter.graphics.mcs` | графика объекта |
