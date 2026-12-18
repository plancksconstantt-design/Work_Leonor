#target photoshop

// ==== ЧИТАЕМ КОНФИГ ====
var scriptDir  = new File($.fileName).parent.fsName;
var configFile = new File(scriptDir + "/cup_config.txt");
if (!configFile.exists) {
    throw new Error("Нет файла cup_config.txt — запускайте через launcher.py");
}
configFile.encoding = "UTF-8";
if (!configFile.open("r")) {
    throw new Error("Не удалось открыть cup_config.txt");
}
var raw = configFile.read();
configFile.close();

var lines = raw.split(/\r?\n/);
if (lines.length < 3) {
    throw new Error("Неверный формат cup_config.txt (нужно 3 строки)");
}
var CUP_FOLDER      = lines[0].replace(/^\s+|\s+$/g, "").replace(/^\uFEFF/, "");
var TEMPLATE_PATH   = lines[1].replace(/^\s+|\s+$/g, "").replace(/^\uFEFF/, "");
var EXPERIMENT_NAME = lines[2].replace(/^\s+|\s+$/g, "").replace(/^\uFEFF/, "");

if (!CUP_FOLDER || !TEMPLATE_PATH || !EXPERIMENT_NAME) {
    throw new Error("Пустые значения в cup_config.txt");
}

// ==== ЛОГ / МАРКЕРЫ ====
var logFile  = new File(scriptDir + "/cup_retouch.log");
var doneFile = new File(scriptDir + "/_cup_batch_done.txt");
var logBuf = [], ok = 0, fail = 0;

function log(m) { logBuf.push(m); }
function finish(status, extra) {
    logFile.encoding = "UTF-8";
    logFile.open("w");
    for (var i = 0; i < logBuf.length; i++) logFile.writeln(logBuf[i]);
    logFile.close();
    doneFile.open("w");
    doneFile.writeln(status + " | " + (extra || ""));
    doneFile.close();
}

// ==== РЕКУРСИВНЫЙ ПОИСК СЛОЯ ПО ИМЕНИ (учитывает группы) ====
function findLayerByName(group, name) {
    var lower = name.toLowerCase();
    for (var i = 0; i < group.layers.length; i++) {
        var l = group.layers[i];
        if (l.name.toLowerCase() === lower) return l;
        if (l.typename === "LayerSet") {
            var found = findLayerByName(l, name);
            if (found) return found;
        }
    }
    return null;
}

// ==== НОРМАЛИЗАЦИЯ ТЕКСТА: lowercase + убрать пробелы/подчёркивания/дефисы ====
function norm(s) {
    return s.toLowerCase().replace(/[\s_\-–—]/g, "");
}

// ==== СБОР ВСЕХ ТЕКСТОВЫХ СЛОЁВ + ДИАГНОСТИКА ====
function collectTextLayers(group, arr) {
    for (var i = 0; i < group.layers.length; i++) {
        var l = group.layers[i];
        if (l.typename === "LayerSet") {
            collectTextLayers(l, arr);
        } else if (l.kind === LayerKind.TEXT) {
            try {
                arr.push({ layer: l, text: l.textItem.contents });
            } catch (e) {
                arr.push({ layer: l, text: "[ошибка чтения: " + e.message + "]" });
            }
        }
    }
    return arr;
}

// ==== ПОИСК ТЕКСТОВОГО СЛОЯ ПО КЛЮЧЕВЫМ СЛОВАМ (с нормализацией) ====
// keywords — массив строк; слой считается подходящим, если нормализованный текст
// содержит нормализованное ключевое слово.
function findTextLayerByKeywords(textLayers, keywords) {
    for (var k = 0; k < keywords.length; k++) {
        var kw = norm(keywords[k]);
        for (var i = 0; i < textLayers.length; i++) {
            if (norm(textLayers[i].text).indexOf(kw) !== -1) {
                return textLayers[i].layer;
            }
        }
    }
    return null;
}

// ==== РАСТЯГИВАЕТ/СДВИГАЕТ СЛОЙ ТАК, ЧТОБЫ ЕГО BOUNDS СОВПАЛИ С BOUNDS ЦЕЛЕВОГО СЛОЯ ====
function fitLayerToTarget(layer, targetLayer) {
    var tb = targetLayer.bounds;
    var lb = layer.bounds;
    var tw = tb[2].as("px") - tb[0].as("px");
    var th = tb[3].as("px") - tb[1].as("px");
    var lw = lb[2].as("px") - lb[0].as("px");
    var lh = lb[3].as("px") - lb[1].as("px");
    if (tw < 1 || th < 1) throw new Error("Целевой слой нулевого размера");
    if (lw < 1 || lh < 1) throw new Error("Вставленная фотография пустая после paste");

    layer.resize((tw / lw) * 100, (th / lh) * 100, AnchorPosition.MIDDLECENTER);

    lb = layer.bounds;
    var curCx = (lb[0].as("px") + lb[2].as("px")) / 2;
    var curCy = (lb[1].as("px") + lb[3].as("px")) / 2;
    var tgtCx = (tb[0].as("px") + tb[2].as("px")) / 2;
    var tgtCy = (tb[1].as("px") + tb[3].as("px")) / 2;
    layer.translate(UnitValue(tgtCx - curCx, "px"), UnitValue(tgtCy - curCy, "px"));
}

// ==== СОХРАНЕНИЕ С СОХРАНЕНИЕМ ИСХОДНОГО РАСШИРЕНИЯ ====
function saveDocAs(doc, file) {
    var ext = file.name.split(".").pop().toLowerCase();
    if (ext === "png") {
        var o = new PNGSaveOptions();
        o.interlaced = false;
        o.compression = 9;
        doc.saveAs(file, o, true, Extension.LOWERCASE);
    } else if (ext === "tif" || ext === "tiff") {
        var o = new TIFFSaveOptions();
        o.embedColorProfile = true;
        doc.saveAs(file, o, true, Extension.LOWERCASE);
    } else if (ext === "psd") {
        var o = new PhotoshopSaveOptions();
        doc.saveAs(file, o, true, Extension.LOWERCASE);
    } else {
        var o = new JPEGSaveOptions();
        o.quality = 11;
        o.embedColorProfile = true;
        o.formatOptions = FormatOptions.STANDARDBASELINE;
        doc.saveAs(file, o, true, Extension.LOWERCASE);
    }
}

// ==== ОСНОВНОЙ ЗАПУСК ====
try {
    app.bringToFront();
    app.preferences.rulerUnits = Units.PIXELS;
    app.preferences.typeUnits  = TypeUnits.POINTS;

    log("SCRIPT VERSION: cup v2 (гибкий поиск текста)");
    log("CUP_FOLDER:    " + CUP_FOLDER);
    log("TEMPLATE_PATH: " + TEMPLATE_PATH);
    log("EXPERIMENT:    " + EXPERIMENT_NAME);

    var cupFolder    = new Folder(CUP_FOLDER);
    var templateFile = new File(TEMPLATE_PATH);

    if (!cupFolder.exists)    throw new Error("Нет папки cup: " + CUP_FOLDER);
    if (!templateFile.exists) throw new Error("Нет шаблона: " + TEMPLATE_PATH);

    // ==== ДИАГНОСТИКА ШАБЛОНА: выводим все текстовые слои ====
    var diagDoc = app.open(templateFile);
    app.activeDocument = diagDoc;
    var allTextLayers = collectTextLayers(diagDoc, []);
    log("\n=== ДИАГНОСТИКА ШАБЛОНА ===");
    log("Всего текстовых слоёв в шаблоне: " + allTextLayers.length);
    for (var d = 0; d < allTextLayers.length; d++) {
        var tl = allTextLayers[d];
        log("  Слой '" + tl.layer.name + "' -> текст: [" + tl.text + "]");
        log("    нормализованный: [" + norm(tl.text) + "]");
    }
    diagDoc.close(SaveOptions.DONOTSAVECHANGES);
    log("===========================\n");

    var colorFolders = cupFolder.getFiles();
    var processedFolders = 0;

    for (var i = 0; i < colorFolders.length; i++) {
        var colorFolder = colorFolders[i];
        if (!(colorFolder instanceof Folder)) continue;

        processedFolders++;
        log("\n=== Папка цвета: " + colorFolder.name + " ===");

        var imageFiles = colorFolder.getFiles(/\.(jpg|jpeg|png|tif|tiff|bmp)$/i);
        log("Файлов в папке: " + imageFiles.length);

        for (var j = 0; j < imageFiles.length; j++) {
            var imgFile = imageFiles[j];
            if (imgFile instanceof Folder) continue;

            try {
                log("[" + (j + 1) + "/" + imageFiles.length + "] " + imgFile.name);

                var templateDoc = app.open(templateFile);
                app.activeDocument = templateDoc;

                var photoDoc = app.open(imgFile);
                app.activeDocument = photoDoc;
                photoDoc.selection.selectAll();
                photoDoc.selection.copy();
                photoDoc.close(SaveOptions.DONOTSAVECHANGES);

                app.activeDocument = templateDoc;

                var leftLayer  = findLayerByName(templateDoc, "left");
                var rightLayer = findLayerByName(templateDoc, "right");
                if (!leftLayer)  throw new Error("Не найден слой 'left'");
                if (!rightLayer) throw new Error("Не найден слой 'right'");

                // Собираем все текстовые слои шаблона
                var textLayers = collectTextLayers(templateDoc, []);

                // Ищем по нескольким ключевым словам (с нормализацией)
                var keywords = [
                    "НОМЕР САДА",
                    "номер сада",
                    "Номер сада",
                    "НОМЕР_САДА",
                    "номер_сада",
                    "НОМЕР-САДА",
                    "САДА"
                ];
                var textLayer = findTextLayerByKeywords(textLayers, keywords);

                if (!textLayer) {
                    if (textLayers.length > 0) {
                        // fallback: берём первый текстовый слой
                        textLayer = textLayers[0].layer;
                        log("  ⚠️ Текст 'НОМЕР САДА' не найден, использую первый текстовый слой: '" + textLayer.name + "'");
                    } else {
                        throw new Error("В шаблоне нет ни одного текстового слоя");
                    }
                }

                // Вставляем фото на left + обтравочная маска
                app.activeDocument.activeLayer = leftLayer;
                var pastedLeft = templateDoc.paste();
                pastedLeft.name = "photo_left";
                pastedLeft.move(leftLayer, ElementPlacement.PLACEBEFORE);
                fitLayerToTarget(pastedLeft, leftLayer);
                pastedLeft.grouped = true;

                // Вставляем фото на right + обтравочная маска
                app.activeDocument.activeLayer = rightLayer;
                var pastedRight = templateDoc.paste();
                pastedRight.name = "photo_right";
                pastedRight.move(rightLayer, ElementPlacement.PLACEBEFORE);
                fitLayerToTarget(pastedRight, rightLayer);
                pastedRight.grouped = true;

                // Меняем текст
                textLayer.textItem.contents = EXPERIMENT_NAME;

                templateDoc.selection.deselect();

                var baseName  = imgFile.name.replace(/\.[^.]+$/, "");
                var extension = imgFile.name.split(".").pop().toLowerCase();
                var outFile   = new File(colorFolder.fsName + "/" + baseName + "__tmp__." + extension);

                saveDocAs(templateDoc, outFile);
                templateDoc.close(SaveOptions.DONOTSAVECHANGES);

                if (!outFile.exists) throw new Error("saveAs не создал файл");

                var finalFile = new File(colorFolder.fsName + "/" + baseName + "." + extension);
                var bakFile   = new File(colorFolder.fsName + "/" + baseName + ".bak");
                if (bakFile.exists)   bakFile.remove();
                if (finalFile.exists) finalFile.rename(baseName + ".bak");

                outFile.rename(baseName + "." + extension);

                var bak2 = new File(colorFolder.fsName + "/" + baseName + ".bak");
                if (bak2.exists) bak2.remove();

                ok++;
                log("  OK");

            } catch (e) {
                fail++;
                log("  ОШИБКА: " + e.message);
                try {
                    while (app.documents.length > 0) {
                        app.activeDocument.close(SaveOptions.DONOTSAVECHANGES);
                    }
                } catch (_) {}
            }
        }
    }

    log("\n=== ИТОГО ===");
    log("Обработано папок: " + processedFolders);
    log("Успешно: " + ok);
    log("Ошибок:  " + fail);

    finish("DONE", "ok=" + ok + " fail=" + fail);

    alert(fail === 0
        ? "Готово!\nОбработано: " + ok + "\nЛог: " + logFile.fsName
        : "Завершено с ошибками!\nOK: " + ok + ", ошибок: " + fail + "\nЛог: " + logFile.fsName);

} catch (e) {
    log("FATAL: " + e.message);
    finish("ERROR", e.message);
    alert("Ошибка пакета:\n" + e.message + "\nЛог: " + logFile.fsName);
}