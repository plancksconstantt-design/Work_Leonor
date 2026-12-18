#target photoshop

// ==== ЧИТАЕМ КОНФИГ ИЗ %TEMP% ====
var tempFolder = Folder.temp;
var configFile = new File(tempFolder.fsName + "/config_7x10.txt");
if (!configFile.exists) {
    throw new Error("Нет файла config_7x10.txt в %TEMP% - запускайте через launcher_7x10.py");
}
configFile.encoding = "UTF-8";
if (!configFile.open("r")) {
    throw new Error("Не удалось открыть config_7x10.txt");
}
var raw = configFile.read();
configFile.close();

var lines = raw.split(/\r?\n/);
if (lines.length < 2) {
    throw new Error("Неверный формат config_7x10.txt (нужно 2 строки)");
}
var FOLDER_7X10   = lines[0].replace(/^\s+|\s+$/g, "").replace(/^\uFEFF/, "");
var ROTATE_ANGLE  = parseInt(lines[1].replace(/^\s+|\s+$/g, ""), 10);
if (isNaN(ROTATE_ANGLE)) ROTATE_ANGLE = 90;

if (!FOLDER_7X10) {
    throw new Error("Пустой путь в config_7x10.txt");
}

// ==== ЛОГ / МАРКЕРЫ ====
var scriptDir = new File($.fileName).parent.fsName;
var logFile   = new File(scriptDir + "/retouch_7x10.log");
var doneFile  = new File(scriptDir + "/_batch_done_7x10.txt");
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

function closeAllDocs() {
    try {
        while (app.documents.length > 0) {
            app.activeDocument.close(SaveOptions.DONOTSAVECHANGES);
        }
    } catch (_) {}
}

// ================================================================
//  ОСНОВНОЙ ЗАПУСК
// ================================================================
try {
    app.bringToFront();
    app.displayDialogs = DialogModes.NO;
    app.preferences.rulerUnits = Units.CM;
    app.preferences.typeUnits  = TypeUnits.POINTS;

    log("SCRIPT VERSION: 7x10 v5 (листы в ту же папку)");
    log("FOLDER_7X10:   " + FOLDER_7X10);
    log("ROTATE_ANGLE:  " + ROTATE_ANGLE);

    var folder7x10 = new Folder(FOLDER_7X10);
    if (!folder7x10.exists) throw new Error("Нет папки 7x10: " + FOLDER_7X10);

    // Собираем фото ОДИН РАЗ в начале — работаем только с этим массивом
    // Новые файлы (листы), которые появятся в папке, не будут подхвачены
    var photos = folder7x10.getFiles(/\.(jpg|jpeg|png|tif|tiff|bmp)$/i);
    photos.sort(function (a, b) {
        var na = a.name.toLowerCase(), nb = b.name.toLowerCase();
        return na < nb ? -1 : (na > nb ? 1 : 0);
    });

    log("Найдено фото: " + photos.length);

    if (photos.length === 0) {
        log("Нет фото для обработки");
        finish("DONE", "ok=0 fail=0");
        alert("Нет фото в папке 7x10");
    } else {
        // ================= ЭТАП 1: ПОВОРОТ =================
        log("\n=== ЭТАП 1: ПОВОРОТ ===");
        var rotatedCount = 0;

        if (ROTATE_ANGLE !== 0) {
            log("Поворот всех фото на " + ROTATE_ANGLE + "...");
            for (var p = 0; p < photos.length; p++) {
                try {
                    log("  поворот [" + (p+1) + "/" + photos.length + "]: " + photos[p].name);
                    var d = app.open(photos[p]);
                    app.activeDocument = d;
                    d.rotateCanvas(ROTATE_ANGLE);
                    
                    var saveFile = new File(photos[p].fsName);
                    var jpgOpts = new JPEGSaveOptions();
                    jpgOpts.quality = 11;
                    jpgOpts.embedColorProfile = true;
                    jpgOpts.formatOptions = FormatOptions.STANDARDBASELINE;
                    d.saveAs(saveFile, jpgOpts, true, Extension.KEEP);
                    d.close(SaveOptions.DONOTSAVECHANGES);
                    
                    rotatedCount++;
                    log("  OK: " + photos[p].name);
                } catch (e) {
                    log("  ОШИБКА поворота " + photos[p].name + ": " + e.message);
                    closeAllDocs();
                }
            }
            log("Повернуто: " + rotatedCount + " из " + photos.length);
        } else {
            log("Поворот не требуется (угол = 0)");
        }

        closeAllDocs();

        // ================= ЭТАП 2: КОНТРОЛЬНЫЕ ЛИСТЫ =================
        log("\n=== ЭТАП 2: КОНТРОЛЬНЫЕ ЛИСТЫ ===");
        log("Сохранение листов в ту же папку: " + folder7x10.fsName);

        var COLS = 1;
        var ROWS = 2;
        var PER_SHEET = COLS * ROWS;
        var DPI = 300;
        var SHEET_W = 10;
        var SHEET_H = 15;
        var GAP_V = 0.035;
        var GAP_H = 0.035;

        var pxPerCm = DPI / 2.54;
        var sheetWpx = Math.round(SHEET_W * pxPerCm);
        var sheetHpx = Math.round(SHEET_H * pxPerCm);
        var gapVpx = Math.round(GAP_V * pxPerCm);
        var gapHpx = Math.round(GAP_H * pxPerCm);

        var cellW = Math.floor((sheetWpx - gapHpx * (COLS + 1)) / COLS);
        var cellH = Math.floor((sheetHpx - gapVpx * (ROWS + 1)) / ROWS);

        log("Параметры листа: " + SHEET_W + "x" + SHEET_H + " см, " + DPI + " dpi");
        log("Сетка: " + COLS + "x" + ROWS + " (по " + PER_SHEET + " фото на лист)");
        log("Ячейка: " + cellW + "x" + cellH + " px");
        log("Отступы: " + gapHpx + "x" + gapVpx + " px");

        var sheetsMade = 0;
        var batchList = [];

        for (var s = 0; s < photos.length; s += PER_SHEET) {
            batchList.length = 0;
            
            for (var b = 0; b < PER_SHEET && (s + b) < photos.length; b++) {
                batchList.push(photos[s + b]);
            }

            try {
                log("\n  лист [" + (sheetsMade+1) + "] из " + batchList.length + " фото...");

                var nameParts = [];
                for (var n = 0; n < batchList.length; n++) {
                    nameParts.push(batchList[n].name.replace(/\.[^.]+$/, ""));
                }
                var sheetName = nameParts.join("_");

                var sheetDoc = app.documents.add(
                    UnitValue(SHEET_W, "cm"),
                    UnitValue(SHEET_H, "cm"),
                    DPI,
                    sheetName,
                    NewDocumentMode.RGB,
                    DocumentFill.WHITE
                );
                app.activeDocument = sheetDoc;

                try {
                    sheetDoc.colorProfileName = "sRGB IEC61966-2.1";
                } catch (e) {
                    log("  Не удалось установить профиль sRGB: " + e.message);
                }

                for (var idx = 0; idx < batchList.length; idx++) {
                    var srcDoc = app.open(batchList[idx]);
                    app.activeDocument = srcDoc;
                    srcDoc.selection.selectAll();
                    srcDoc.selection.copy();
                    srcDoc.close(SaveOptions.DONOTSAVECHANGES);

                    app.activeDocument = sheetDoc;
                    var photoLayer = sheetDoc.paste();

                    var lb = photoLayer.bounds;
                    var lw = lb[2].as("px") - lb[0].as("px");
                    var lh = lb[3].as("px") - lb[1].as("px");
                    var scale = Math.min(cellW / lw, cellH / lh) * 100;
                    photoLayer.resize(scale, scale, AnchorPosition.MIDDLECENTER);

                    var col = idx % COLS;
                    var row = Math.floor(idx / COLS);
                    var cellCx = gapHpx + cellW / 2 + col * (cellW + gapHpx);
                    var cellCy = gapVpx + cellH / 2 + row * (cellH + gapVpx);

                    lb = photoLayer.bounds;
                    var curCx = (lb[0].as("px") + lb[2].as("px")) / 2;
                    var curCy = (lb[1].as("px") + lb[3].as("px")) / 2;
                    photoLayer.translate(
                        UnitValue(cellCx - curCx, "px"),
                        UnitValue(cellCy - curCy, "px")
                    );
                }

                sheetDoc.flatten();

                // Сохраняем лист В ТУ ЖЕ ПАПКУ 7x10
                var sheetFile = new File(folder7x10.fsName + "/" + sheetName + ".jpg");
                var jpgOpts = new JPEGSaveOptions();
                jpgOpts.quality = 11;
                jpgOpts.embedColorProfile = true;
                jpgOpts.formatOptions = FormatOptions.STANDARDBASELINE;
                sheetDoc.saveAs(sheetFile, jpgOpts, true, Extension.LOWERCASE);
                sheetDoc.close(SaveOptions.DONOTSAVECHANGES);

                if (!sheetFile.exists) throw new Error("лист не сохранён");

                // Удаляем использованные исходные фото
                for (var del = 0; del < batchList.length; del++) {
                    try {
                        batchList[del].remove();
                    } catch (e) {
                        log("  не удалён " + batchList[del].name + ": " + e.message);
                    }
                }

                sheetsMade++;
                ok++;
                log("  лист " + sheetName + ".jpg - OK (удалено исходников: " + batchList.length + ")");

            } catch (e) {
                fail++;
                log("  ОШИБКА листа: " + e.message);
                closeAllDocs();
            }
        }

        log("\nСделано контрольных листов: " + sheetsMade + " (в папке " + folder7x10.fsName + ")");
    }

    log("\n=== ИТОГО ===");
    log("Повернуто фото: " + rotatedCount);
    log("Сделано листов: " + ok);
    log("Ошибок: " + fail);

    finish("DONE", "rotated=" + rotatedCount + " sheets=" + ok + " fail=" + fail);

    alert(fail === 0
        ? "Готово!\nПовернуто: " + rotatedCount + "\nЛистов: " + ok + "\nЛог: " + logFile.fsName
        : "Завершено с ошибками!\nЛистов: " + ok + ", ошибок: " + fail + "\nЛог: " + logFile.fsName);

} catch (e) {
    log("FATAL: " + e.message);
    finish("ERROR", e.message);
    alert("Ошибка пакета:\n" + e.message + "\nЛог: " + logFile.fsName);
}