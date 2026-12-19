from pathlib import Path
p=Path('/mnt/data/gnm17/app/src/main/assets/gnm-life.html')
s=p.read_text()
# Extend wizard state default
s=s.replace('''        goalText: "",
        conclusionNote: ""
      }''','''        goalText: "",
        conclusionNote: "",
        labValues: [],
        labAttachments: [],
        labContext: ""
      }''',1)
# add IndexedDB helpers and lab analysis helpers after saveWizardStorage
needle='''    function saveWizardStorage() {
      try {
        localStorage.setItem(STORAGE_KEY_WIZARD, JSON.stringify(state.wizard));
      } catch (e) {}
    }

    // ==================== HELPERS ===================='' '
'''
insert='''    function saveWizardStorage() {
      try {
        localStorage.setItem(STORAGE_KEY_WIZARD, JSON.stringify(state.wizard));
      } catch (e) {}
    }

    // Медицинские вложения хранятся отдельно в IndexedDB, чтобы не переполнять localStorage.
    const LAB_DB_NAME = "gnm_life_lab_files_v1";
    function openLabDb() {
      return new Promise((resolve, reject) => {
        if (!window.indexedDB) return reject(new Error("Хранилище файлов недоступно"));
        const req = indexedDB.open(LAB_DB_NAME, 1);
        req.onupgradeneeded = () => {
          const db = req.result;
          if (!db.objectStoreNames.contains("files")) db.createObjectStore("files", { keyPath: "id" });
        };
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error || new Error("Не удалось открыть хранилище"));
      });
    }
    async function storeLabFile(file) {
      const db = await openLabDb();
      const id = "lab_" + Date.now() + "_" + Math.random().toString(36).slice(2,8);
      await new Promise((resolve, reject) => {
        const tx = db.transaction("files", "readwrite");
        tx.objectStore("files").put({ id, name: file.name || "Файл анализа", type: file.type || "application/octet-stream", size: file.size, createdAt: new Date().toISOString(), blob: file });
        tx.oncomplete = resolve; tx.onerror = () => reject(tx.error);
      });
      db.close();
      return { id, name: file.name || "Файл анализа", type: file.type || "application/octet-stream", size: file.size, createdAt: new Date().toISOString() };
    }
    async function getLabFile(id) {
      const db = await openLabDb();
      const item = await new Promise((resolve, reject) => {
        const req = db.transaction("files", "readonly").objectStore("files").get(id);
        req.onsuccess = () => resolve(req.result || null); req.onerror = () => reject(req.error);
      });
      db.close(); return item;
    }
    async function removeLabFile(id) {
      const db = await openLabDb();
      await new Promise((resolve, reject) => {
        const tx = db.transaction("files", "readwrite"); tx.objectStore("files").delete(id);
        tx.oncomplete = resolve; tx.onerror = () => reject(tx.error);
      });
      db.close();
    }
    function labValueStatus(value, reference) {
      const v = Number(String(value).replace(",", ".").replace(/[^0-9.+-]/g, ""));
      const m = String(reference || "").match(/(-?\\d+(?:[.,]\\d+)?)\\s*[-–—]\\s*(-?\\d+(?:[.,]\\d+)?)/);
      if (!Number.isFinite(v) || !m) return "Не удалось сравнить автоматически";
      const lo = Number(m[1].replace(",", ".")), hi = Number(m[2].replace(",", "."));
      if (v < lo) return "Ниже указанного интервала";
      if (v > hi) return "Выше указанного интервала";
      return "В пределах указанного интервала";
    }
    function buildLabAnalysis(w) {
      const rows = Array.isArray(w.labValues) ? w.labValues : [];
      if (!rows.length && !(w.labAttachments || []).length) return "Анализы не добавлены.";
      const out = ["СВОДКА ДОБАВЛЕННЫХ АНАЛИЗОВ (не диагноз)"];
      rows.forEach((r, i) => out.push(`${i+1}. ${r.name || "Показатель"}: ${r.value || "значение не указано"} ${r.unit || ""}; референс лаборатории: ${r.reference || "не указан"}. Оценка сравнения: ${labValueStatus(r.value, r.reference)}.`));
      if (w.labAttachments?.length) out.push("Прикреплённые файлы: " + w.labAttachments.map(f => `${f.name} (${Math.round((f.size||0)/1024)} КБ)`).join("; "));
      if (w.labContext) out.push("Дополнительный контекст: " + w.labContext);
      out.push("Ограничения: сравнение выполнено только с введёнными референсными интервалами. Оно не устанавливает диагноз и не учитывает возраст, пол, беременность, лекарства, симптомы, методику лаборатории и клинический контекст. Значения нужно сверить с оригиналом и обсудить с врачом.");
      return out.join("\\n");
    }

    // ==================== HELPERS ===================='' '
'''
if needle not in s:
    raise SystemExit('needle saveWizard not found')
s=s.replace(needle,insert,1)
# Insert medical tests subpanel into step 4, after medical assessment text area
needle2='''              <div><label class="block text-xs font-bold text-slate-700 mb-1">Что уже проверено медицински?</label><textarea id="wiz-medical-text" rows="2" placeholder="Осмотр, анализы, обследования, заключения врача или пока ничего." class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs">${esc(w.medicalText || "")}</textarea></div>
              <div><label class="block text-xs font-bold text-slate-700 mb-1">Другие возможные факторы</label>'''
repl2='''              <div><label class="block text-xs font-bold text-slate-700 mb-1">Что уже проверено медицински?</label><textarea id="wiz-medical-text" rows="2" placeholder="Осмотр, анализы, обследования, заключения врача или пока ничего." class="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs">${esc(w.medicalText || "")}</textarea></div>

              <div class="rounded-xl border border-sky-200 bg-sky-50 p-3 space-y-3">
                <div>
                  <div class="font-bold text-sm text-sky-950">Анализы и обследования</div>
                  <p class="text-[11px] text-sky-900 mt-1">Добавь фото бланка, PDF или снимок с камеры. Файлы сохраняются на телефоне в отдельном хранилище приложения.</p>
                </div>
                <div class="grid grid-cols-2 gap-2">
                  <label class="text-center rounded-xl bg-white border border-sky-200 px-2 py-2.5 text-xs font-bold text-sky-900 cursor-pointer">📷 Сфотографировать
                    <input id="wiz-lab-camera" type="file" accept="image/*" capture="environment" class="hidden" />
                  </label>
                  <label class="text-center rounded-xl bg-white border border-sky-200 px-2 py-2.5 text-xs font-bold text-sky-900 cursor-pointer">📎 Загрузить файл
                    <input id="wiz-lab-files" type="file" accept="image/*,application/pdf,.pdf" multiple class="hidden" />
                  </label>
                </div>
                ${(w.labAttachments || []).length ? `<div class="space-y-1.5"><div class="text-xs font-bold text-sky-950">Прикреплено: ${w.labAttachments.length}</div>${w.labAttachments.map(f => `<div class="flex items-center gap-2 bg-white rounded-lg border border-sky-100 p-2"><span class="text-xs flex-1 min-w-0 break-all">${esc(f.name)}</span><button type="button" data-lab-open="${esc(f.id)}" class="text-[11px] font-bold text-sky-700">Открыть</button><button type="button" data-lab-delete="${esc(f.id)}" class="text-[11px] font-bold text-rose-600">Удалить</button></div>`).join("")}</div>` : `<p class="text-[11px] text-slate-500">Пока нет прикреплённых файлов.</p>`}
                <div class="border-t border-sky-200 pt-3 space-y-2">
                  <div class="text-xs font-bold text-sky-950">Добавить показатель вручную</div>
                  <input id="wiz-lab-name" type="text" placeholder="Название (например, гемоглобин)" class="w-full px-3 py-2 bg-white border border-sky-200 rounded-lg text-xs" />
                  <div class="grid grid-cols-2 gap-2"><input id="wiz-lab-value" type="text" placeholder="Результат" class="w-full min-w-0 px-3 py-2 bg-white border border-sky-200 rounded-lg text-xs" /><input id="wiz-lab-unit" type="text" placeholder="Единицы" class="w-full min-w-0 px-3 py-2 bg-white border border-sky-200 rounded-lg text-xs" /></div>
                  <input id="wiz-lab-reference" type="text" placeholder="Референс лаборатории, например 120–150" class="w-full px-3 py-2 bg-white border border-sky-200 rounded-lg text-xs" />
                  <button type="button" id="wiz-lab-add" class="w-full rounded-lg bg-sky-700 text-white py-2 text-xs font-bold">Добавить показатель</button>
                </div>
                ${(w.labValues || []).length ? `<div class="space-y-1.5"><div class="text-xs font-bold text-sky-950">Введённые показатели</div>${w.labValues.map((r,i) => `<div class="bg-white border border-sky-100 rounded-lg p-2 text-xs"><div class="flex gap-2"><b class="flex-1">${esc(r.name)}</b><button type="button" data-lab-value-delete="${i}" class="text-rose-600 font-bold">Удалить</button></div><div>${esc(r.value)} ${esc(r.unit)} · референс: ${esc(r.reference || "не указан")}</div><div class="text-[11px] text-slate-500">${esc(labValueStatus(r.value,r.reference))}</div></div>`).join("")}</div>` : ""}
                <textarea id="wiz-lab-context" rows="2" placeholder="Дополнительный контекст (необязательно): дата анализа, симптомы, лекарства, комментарий лаборатории..." class="w-full px-3 py-2 bg-white border border-sky-200 rounded-lg text-xs">${esc(w.labContext || "")}</textarea>
                <div class="rounded-lg bg-amber-50 border border-amber-200 p-2 text-[11px] text-amber-900">Важно: приложение сохраняет фото/PDF, но пока не распознаёт текст на снимках автоматически и не ставит диагноз. Перепроверь показатели по оригиналу. Референсы зависят от лаборатории и конкретного человека. Не откладывай обращение за медицинской помощью ради разбора в приложении.</div>
                <div class="bg-white rounded-lg border border-sky-100 p-2"><div class="font-bold text-xs mb-1">Сводка показателей</div><pre class="whitespace-pre-wrap text-[11px] text-slate-700">${esc(buildLabAnalysis(w))}</pre></div>
              </div>
              <div><label class="block text-xs font-bold text-slate-700 mb-1">Другие возможные факторы</label>'''
if needle2 not in s: raise SystemExit('needle2 not found')
s=s.replace(needle2,repl2,1)
# Add lab summary to saved note body
s=s.replace('''          w.goalText ? `Цель разбора: ${w.goalText}` : "",
          buildDeepAnalysis(w, org)''','''          w.goalText ? `Цель разбора: ${w.goalText}` : "",
          buildLabAnalysis(w),
          buildDeepAnalysis(w, org)''',1)
# Add delegated click actions before layerFilter block
needle3='''      const layerFilter = e.target.closest("[data-layer-filter]");'''
repl3='''      const labDelete = e.target.closest("[data-lab-delete]");
      if (labDelete) {
        const id = labDelete.dataset.labDelete;
        removeLabFile(id).then(() => {
          state.wizard.labAttachments = (state.wizard.labAttachments || []).filter(f => f.id !== id);
          saveWizardStorage(); render(); showToast("Файл удалён");
        }).catch(() => showToast("Не удалось удалить файл"));
        return;
      }
      const labOpen = e.target.closest("[data-lab-open]");
      if (labOpen) {
        getLabFile(labOpen.dataset.labOpen).then(item => {
          if (!item) return showToast("Файл не найден");
          const url = URL.createObjectURL(item.blob);
          const a = document.createElement("a"); a.href = url; a.target = "_blank"; a.rel = "noopener"; a.click();
          setTimeout(() => URL.revokeObjectURL(url), 60000);
        }).catch(() => showToast("Не удалось открыть файл"));
        return;
      }
      const labValueDelete = e.target.closest("[data-lab-value-delete]");
      if (labValueDelete) {
        state.wizard.labValues.splice(Number(labValueDelete.dataset.labValueDelete), 1);
        saveWizardStorage(); render(); return;
      }
      if (e.target.closest("#wiz-lab-add")) {
        const name = document.getElementById("wiz-lab-name")?.value.trim();
        const value = document.getElementById("wiz-lab-value")?.value.trim();
        const unit = document.getElementById("wiz-lab-unit")?.value.trim();
        const reference = document.getElementById("wiz-lab-reference")?.value.trim();
        if (!name || !value) { showToast("Укажи название показателя и результат"); return; }
        state.wizard.labValues = state.wizard.labValues || [];
        state.wizard.labValues.push({ name, value, unit, reference });
        saveWizardStorage(); render(); return;
      }

      const layerFilter = e.target.closest("[data-layer-filter]");'''
if needle3 not in s: raise SystemExit('needle3 not found')
s=s.replace(needle3,repl3,1)
# Add file and lab context handlers at start of change listener
needle4='''    document.addEventListener("change", (e) => {
      if (e.target.id === "images-system-select") {'''
repl4='''    document.addEventListener("change", (e) => {
      if (e.target.id === "wiz-lab-camera" || e.target.id === "wiz-lab-files") {
        const files = Array.from(e.target.files || []);
        if (!files.length) return;
        (async () => {
          for (const file of files) {
            if (!(file.type.startsWith("image/") || file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf"))) {
              showToast("Поддерживаются фотографии и PDF"); continue;
            }
            if (file.size > 15 * 1024 * 1024) { showToast("Файл больше 15 МБ — выбери файл поменьше"); continue; }
            try {
              const meta = await storeLabFile(file);
              state.wizard.labAttachments = state.wizard.labAttachments || [];
              state.wizard.labAttachments.push(meta);
              saveWizardStorage();
            } catch (err) { showToast("Не удалось сохранить файл. Проверь свободное место."); }
          }
          e.target.value = ""; render();
          showToast("Файлы добавлены в разбор");
        })();
      } else if (e.target.id === "wiz-lab-context") {
        state.wizard.labContext = e.target.value; saveWizardStorage();
      } else if (e.target.id === "images-system-select") {'''
if needle4 not in s: raise SystemExit('needle4 not found')
s=s.replace(needle4,repl4,1)
# Input event needs lab context live save (change enough on blur)
# Reset should clear lab state, but not delete files automatically? remove references only; leave orphan blobs. set arrays empty
s=s.replace('''          conflictText: "", tracksText: "", timelineText: "", patternText: "", medicalText: "", alternativesText: "", goalText: "", conclusionNote: ""
        };''','''          conflictText: "", tracksText: "", timelineText: "", patternText: "", medicalText: "", alternativesText: "", goalText: "", conclusionNote: "", labValues: [], labAttachments: [], labContext: ""
        };''',1)
# version bump
p.write_text(s)
b=Path('/mnt/data/gnm17/app/build.gradle.kts')
t=b.read_text().replace('versionCode = 7','versionCode = 8').replace('versionName = "1.6"','versionName = "1.7"')
b.write_text(t)
