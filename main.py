import json
import os
import subprocess
import sys
import threading
import time

import webview

from extractor import extract_frames, get_duration, sec_to_hms

# ============================================================
#  СекКадр (SecShot) — интерфейс на PyWebView
#  Логика извлечения кадров: extractor.py
#  Разработчик: Саро Багманян (CyberSaroel)
# ============================================================

HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>СекКадр — SecShot</title>
<style>
  :root{
    --bg:#0B0E11; --panel:#12161C; --panel-alt:#0E1319; --field:#0E1216;
    --yellow:#FCEE0A; --yellow-hv:#C7BD00; --cyan:#00E5FF; --cyan-hv:#1A2630;
    --magenta:#FF2A6D; --magenta-hv:#2A0E16;
    --text:#D6F7FF; --muted:#5C6B73; --border:#1F2A33; --ink:#0B0E11;
    --disabled:#33414A; --log:#9BE7FF;
    --pad:16px;      /* внешний отступ контейнера    */
    --card-pad:16px; /* внутренний отступ карточки     */
    /* Размер «холста» проекта: всё содержимое рисуется в этих координатах,
       а затем масштабируется под реальное окно (см. scaleStage() в JS). */
    --design-w:1060px;
    --design-h:700px;
  }
  *{box-sizing:border-box; margin:0; padding:0;}
  html,body{height:100%; width:100%; overflow:hidden;}
  body{
    background:var(--bg); color:var(--text);
    font-family:Consolas,"Cascadia Mono","Courier New",monospace;
    -webkit-user-select:none; user-select:none;
  }
  /* Сцена: обрезает всё, что не влезло — полосок прокрутки не будет */
  .stage{position:fixed; inset:0; overflow:hidden; background:var(--bg);}
  .app{
    position:absolute; top:0; left:0;
    width:var(--design-w); height:var(--design-h);
    transform-origin:0 0;
    display:flex; flex-direction:column;
  }

  /* ---------- Шапка ---------- */
  .header{background:var(--panel); padding:14px 22px 0; text-align:center;}
  .title{color:var(--yellow); font-weight:bold; letter-spacing:1px;
         font-size:clamp(21px,3vw,28px);}
  .subtitle{color:var(--cyan); margin-top:2px; font-size:clamp(11px,1.4vw,13px);}
  .hline{height:3px; background:var(--magenta); margin-top:10px;}

  /* ---------- Тело: две адаптивные колонки ---------- */
  .body{
    flex:1 1 auto; min-height:0; display:grid;
    grid-template-columns:11fr 12fr; gap:var(--pad);
    padding:12px var(--pad);
  }
  /* Медиазапросы не нужны: размер холста фиксирован, а масштаб считает JS. */
  .card{
    background:var(--panel-alt); border:1px solid var(--border);
    border-radius:10px; padding:var(--card-pad);
    display:flex; flex-direction:column; min-height:0; overflow:hidden;
  }
  .card-title{color:var(--cyan); font-weight:bold; font-size:13px;}
  .card-line{height:2px; background:var(--yellow); margin:6px 0 12px;}

  /* ---------- Элементы управления ---------- */
  label.field-label{display:block; color:var(--text); font-size:13px; margin:12px 0 4px;}
  .path{color:var(--muted); font-size:12px; margin-top:8px; word-break:break-all;}
  .path.set{color:var(--text);}

  .row{display:flex; align-items:center; gap:10px; margin-top:8px;}
  .row .grow{flex:1 1 auto;}
  .controls-vertical{display:flex; flex-direction:column; align-items:center; gap:12px; width:100%;}
  .controls-vertical button{width:100%; padding:12px 16px; font-size:14px;}
  .time-row{display:flex; align-items:center; justify-content:space-between; gap:10px; margin-top:8px;}
  .time-row span{font-size:13px;}

  input[type=text]{
    background:var(--field); color:var(--yellow); border:2px solid var(--cyan);
    border-radius:6px; padding:7px 10px; font-family:inherit; font-size:15px;
    font-weight:bold; text-align:center; width:118px;
  }
  input[type=text]:disabled{color:var(--disabled); border-color:var(--border);}

  .check{display:flex; align-items:center; gap:8px; margin-top:10px; font-size:13px; cursor:pointer;}
  .check input{width:16px; height:16px; accent-color:var(--cyan);}

  button{
    font-family:inherit; font-weight:bold; border-radius:6px; cursor:pointer;
    border:2px solid transparent; padding:10px 14px; font-size:13px;
    transition:background .12s, color .12s;
  }
  button:disabled{cursor:default; opacity:.6;}
  .btn-accent{background:var(--yellow); color:var(--ink); border-color:var(--yellow); width:100%;}
  .btn-accent:hover:not(:disabled){background:var(--yellow-hv);}
  .btn-ghost-cyan{background:transparent; color:var(--cyan); border-color:var(--cyan);}
  .btn-ghost-cyan:hover:not(:disabled){background:var(--cyan-hv);}
  .btn-ghost-magenta{background:transparent; color:var(--magenta); border-color:var(--magenta);}
  .btn-ghost-magenta:hover:not(:disabled){background:var(--magenta-hv);}
  .btn-ghost-muted{background:transparent; color:var(--muted); border-color:var(--border);}
  .btn-ghost-muted:hover:not(:disabled){background:var(--cyan-hv); color:var(--cyan);}

  /* правая карточка */
  .summary{font-size:13px; white-space:pre-line; line-height:1.5;}
  .summary-line{height:2px; background:var(--yellow); margin:10px 0 12px;}
  .sub-title{color:var(--cyan); font-weight:bold; font-size:13px; margin-bottom:8px;}
  .progress{height:16px; background:var(--field); border-radius:6px; overflow:hidden;}
  .progress > div{height:100%; width:0%; background:var(--yellow); transition:width .2s;}
  .status{font-size:13px; margin:10px 0 12px; color:var(--cyan);}
  .status.magenta{color:var(--magenta);} .status.muted{color:var(--muted);} .status.yellow{color:var(--yellow);}
  .log-wrap{display:flex; flex-direction:column; flex:1 1 auto; min-height:120px;}
  .log{
    flex:1 1 auto; min-height:80px; background:var(--field); color:var(--log);
    border:1px solid var(--border); border-radius:6px; padding:8px 10px;
    font-size:12px; line-height:1.45; overflow:auto; white-space:pre-wrap; word-break:break-word;
    /* полосу прокрутки не показываем — прокрутка колесом остаётся */
    scrollbar-width:none; -ms-overflow-style:none;
  }
  .log::-webkit-scrollbar{width:0; height:0; display:none;}

  /* ---------- Панель управления (группа X-выровнена под «Параметры») ---------- */
  .controls{
    display:flex; align-items:center; gap:14px;
    padding:0 var(--pad) 10px;
  }
  /* Сдвиг всей группы вправо строго по оси X: margin-left = внутренний отступ
     карточки, поэтому «Старт» встаёт точно под заголовком «Параметры». */
  .controls-buttons{
    margin-left:var(--card-pad);
    display:flex; gap:12px; flex:0 0 auto;
  }
  .controls-buttons button{min-width:120px; padding:12px 16px; font-size:14px;}
  .controls-hint{
    margin-left:var(--card-pad);
    color:var(--muted); font-size:11px; line-height:1.4; flex:1 1 auto;
  }

  /* ---------- Подвал ---------- */
  .footer{background:var(--panel); text-align:center; padding:0 0 12px;}
  .footer .hline{margin-bottom:12px;}
  .footer .dev{color:var(--cyan); font-size:11px; font-weight:bold;}
</style>
</head>
<body>
<div class="stage">
<div class="app">
  <div class="header">
    <div class="title">СекКадр</div>
    <div class="subtitle">SecShot — делает кадры из видео каждую секунду</div>
    <div class="hline"></div>
  </div>

  <div class="body">
    <!-- Левая карточка: Параметры -->
    <div class="card">
      <div class="card-title">Параметры</div>
      <div class="card-line"></div>

      <button class="btn-accent" id="pickVideo">Выбрать видео</button>
      <div class="path" id="videoLabel">Видео не выбрано</div>

      <div class="time-row">
        <span>Начало (Ч:М:С):</span>
        <input type="text" id="startTime" value="00:00:00">
      </div>
      <div class="time-row">
        <span>Конец (Ч:М:С):</span>
        <input type="text" id="endTime" value="00:00:00">
      </div>

      <label class="check"><input type="checkbox" id="fromStart"> С начала видео (0-я секунда)</label>
      <label class="check"><input type="checkbox" id="toEnd"> До конца видео (последняя секунда)</label>

      <div class="row" style="margin-top:14px;">
        <button class="btn-accent grow" id="pickFolder">Выбрать папку</button>
        <button class="btn-ghost-cyan" id="openFolder" style="width:112px;" disabled>Открыть</button>
      </div>
      <div class="path" id="folderLabel">Папка не выбрана</div>

      <div class="controls-vertical" style="margin-top:14px;">
        <button class="btn-accent" id="startBtn" disabled>Старт</button>
        <button class="btn-ghost-cyan" id="pauseBtn" disabled>Пауза</button>
        <button class="btn-ghost-magenta" id="stopBtn" disabled>Стоп</button>
      </div>
    </div>

    <!-- Правая карточка: Сессия -->
    <div class="card">
      <div class="card-title">Сессия</div>
      <div class="card-line"></div>

      <div class="summary" id="summary">Выберите видео и папку. Интерфейс подстроится под размер окна автоматически.</div>
      <div class="summary-line"></div>

      <div class="sub-title">Прогресс</div>
      <div class="progress"><div id="progFill"></div></div>
      <div class="status muted" id="status">Выберите видео и папку сохранения</div>

      <div class="sub-title">Журнал работы</div>
      <div class="log-wrap">
        <div class="log" id="log"></div>
        <button class="btn-ghost-muted" id="clearLog" style="margin-top:10px;">Очистить журнал</button>
      </div>
    </div>
  </div>

  <div class="footer">
    <div class="hline"></div>
    <div class="dev">Разработчик: Саро Багманян (CyberSaroel)</div>
  </div>
</div>
</div>

<script>
  var state = { video:"", folder:"", duration:0, running:false };

  function $(id){ return document.getElementById(id); }
  function pad(n){ return String(n).padStart(2,"0"); }
  function secToHms(s){ s=Math.max(0,Math.floor(s)); var h=Math.floor(s/3600),m=Math.floor((s%3600)/60),x=s%60; return pad(h)+":"+pad(m)+":"+pad(x); }
  function hmsToSec(str){ var p=(str||"").trim().split(":").map(function(v){return parseInt(v||"0",10)||0;}); while(p.length<3)p.unshift(0); var h=p[p.length-3],m=p[p.length-2],s=p[p.length-1]; return h*3600+m*60+s; }
  function fmt(t){ t=Math.max(0,Math.floor(t)); var m=Math.floor(t/60),s=t%60,h=Math.floor(m/60); m=m%60; return h?(h+":"+pad(m)+":"+pad(s)):(pad(m)+":"+pad(s)); }

  function setStatus(text, cls){ var el=$("status"); el.textContent=text; el.className="status "+(cls||""); }
  function appendLog(msg){ var el=$("log"); el.textContent += msg+"\n"; el.scrollTop=el.scrollHeight; }

  function updateSummary(){
    var v = state.video ? state.video.split(/[\\/]/).pop() : "не выбрано";
    var f = state.folder ? state.folder.split(/[\\/]/).pop() : "не выбрано";
    var st = $("fromStart").checked ? "с начала видео" : $("startTime").value;
    var en = $("toEnd").checked ? "до конца видео" : $("endTime").value;
    var dur = state.duration>0 ? secToHms(state.duration) : "неизвестно";
    $("summary").textContent =
      "Видео: "+v+"\nПапка: "+f+"\nДиапазон: "+st+" -> "+en+"\nДлительность: "+dur;
  }

  function refreshReady(){
    if(state.running) return;
    var ready = !!(state.video && state.folder);
    $("startBtn").disabled = !ready;
    $("openFolder").disabled = !state.folder;
    if(!state.video && !state.folder) setStatus("Выберите видео и папку сохранения","muted");
    else if(!state.video) setStatus("Выберите видеофайл","muted");
    else if(!state.folder) setStatus("Выберите папку сохранения","muted");
    else setStatus("Готов к работе","");
    updateSummary();
  }

  function syncTimeFields(){
    $("startTime").disabled = $("fromStart").checked;
    $("endTime").disabled   = $("toEnd").checked;
    updateSummary();
  }

  function setRunning(run){
    state.running = run;
    $("startBtn").disabled  = run || !(state.video && state.folder);
    $("pauseBtn").disabled  = !run;
    $("stopBtn").disabled   = !run;
    $("pickVideo").disabled = run;
    $("pickFolder").disabled= run;
    $("fromStart").disabled = run;
    $("toEnd").disabled     = run;
    if(!run){ $("pauseBtn").textContent="Пауза"; syncTimeFields(); }
    else { $("startTime").disabled=true; $("endTime").disabled=true; }
  }

  // ----- обратные вызовы из Python -----
  window.onStart    = function(){ setRunning(true); $("progFill").style.width="0%"; setStatus("Запуск...",""); };
  window.onProgress = function(d){
    var frac = d.total ? d.done/d.total : 0;
    $("progFill").style.width = (frac*100)+"%";
    setStatus("Кадр "+d.done+"/"+d.total+" · "+Math.floor(frac*100)+"% · прошло "+fmt(d.elapsed)+" · осталось ~"+fmt(d.eta), "");
  };
  window.onLog      = function(msg){ appendLog(msg); };
  window.onFinish   = function(d){
    setRunning(false);
    if(d.stopped){ setStatus("Остановлено · сохранено "+d.saved+" · время "+fmt(d.elapsed), "magenta"); }
    else { $("progFill").style.width="100%"; setStatus("Готово · сохранено "+d.saved+" · время "+fmt(d.elapsed), ""); }
  };

  // ----- действия -----
  async function pickVideo(){
    var r = await window.pywebview.api.pick_video();
    if(!r) return;
    state.video = r.path; state.duration = r.duration;
    var el=$("videoLabel"); el.textContent=r.path; el.classList.add("set");
    if(r.duration>0) $("endTime").value = r.duration_hms;
    refreshReady();
  }
  async function pickFolder(){
    var r = await window.pywebview.api.pick_folder();
    if(!r) return;
    state.folder = r.path;
    var el=$("folderLabel"); el.textContent=r.path; el.classList.add("set");
    refreshReady();
  }
  async function openFolder(){ await window.pywebview.api.open_output(); }
  async function startExtract(){
    var params = {
      from_start: $("fromStart").checked,
      to_end:     $("toEnd").checked,
      start_sec:  hmsToSec($("startTime").value),
      end_sec:    hmsToSec($("endTime").value)
    };
    var r = await window.pywebview.api.start(params);
    if(!r || !r.ok){ setStatus((r && r.error) ? r.error : "Ошибка запуска", "magenta"); }
  }
  async function togglePause(){
    var r = await window.pywebview.api.pause();
    if(r && r.paused){ $("pauseBtn").textContent="Продолжить"; setStatus("Пауза","yellow"); }
    else { $("pauseBtn").textContent="Пауза"; setStatus("Продолжаем...",""); }
  }
  async function stopExtract(){ await window.pywebview.api.stop(); setStatus("Останавливаю...","magenta"); }

  // ----- масштабирование под любой размер окна (без полос прокрутки) -----
  var DESIGN_W = 1060, DESIGN_H = 700;
  function scaleStage(){
    var app = document.querySelector(".app");
    var w = window.innerWidth  || document.documentElement.clientWidth  || DESIGN_W;
    var h = window.innerHeight || document.documentElement.clientHeight || DESIGN_H;
    var scale = Math.min(w / DESIGN_W, h / DESIGN_H);
    if(!isFinite(scale) || scale <= 0) scale = 1;
    // центрируем масштабированный холст
    var offX = Math.max(0, (w - DESIGN_W * scale) / 2);
    var offY = Math.max(0, (h - DESIGN_H * scale) / 2);
    app.style.transform = "translate(" + offX + "px," + offY + "px) scale(" + scale + ")";
  }
  window.addEventListener("resize", scaleStage);
  window.addEventListener("DOMContentLoaded", scaleStage);

  function bind(){
    $("pickVideo").addEventListener("click", pickVideo);
    $("pickFolder").addEventListener("click", pickFolder);
    $("openFolder").addEventListener("click", openFolder);
    $("startBtn").addEventListener("click", startExtract);
    $("pauseBtn").addEventListener("click", togglePause);
    $("stopBtn").addEventListener("click", stopExtract);
    $("clearLog").addEventListener("click", function(){ $("log").textContent=""; });
    $("fromStart").addEventListener("change", syncTimeFields);
    $("toEnd").addEventListener("change", syncTimeFields);
    $("startTime").addEventListener("input", updateSummary);
    $("endTime").addEventListener("input", updateSummary);
    document.addEventListener("keydown", function(e){ if(e.key==="Enter" && !state.running && !$("startBtn").disabled) startExtract(); });
    syncTimeFields(); refreshReady();
    scaleStage();
  }

  if(window.pywebview){ bind(); }
  else { window.addEventListener("pywebviewready", bind); }
</script>
</body>
</html>
"""


class Api:
    """Мост между интерфейсом (JS) и логикой извлечения кадров (Python)."""

    def __init__(self):
        self.video_path = ""
        self.output_dir = ""
        self.video_duration = 0
        self.running = False
        self.start_ts = 0.0
        self.pause_event = threading.Event()
        self.stop_event = threading.Event()

    # ---------- вспомогательные ----------
    def _push(self, fn, payload=None):
        if window is None:
            return
        try:
            data = json.dumps(payload if payload is not None else {}, ensure_ascii=False)
            window.evaluate_js("window.%s(%s)" % (fn, data))
        except Exception:
            pass

    def _log(self, message):
        self._push("onLog", message)
        try:
            with open("app.log", "a", encoding="utf-8") as file:
                file.write(str(message) + "\n")
        except Exception:
            pass

    # ---------- выбор файлов ----------
    def pick_video(self):
        result = window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Видео (*.mp4;*.avi;*.mov;*.mkv)", "Все файлы (*.*)"),
        )
        if not result:
            return None
        path = result[0] if isinstance(result, (list, tuple)) else result
        self.video_path = path
        try:
            self.video_duration = get_duration(path)
            if self.video_duration > 0:
                self._log(
                    "Длительность видео: %s (%d c)"
                    % (sec_to_hms(self.video_duration), self.video_duration)
                )
            else:
                self._log("Не удалось определить длительность видео")
        except Exception as error:
            self.video_duration = 0
            self._log("Ошибка при определении длительности: %s" % error)
        return {
            "path": path,
            "duration": self.video_duration,
            "duration_hms": sec_to_hms(self.video_duration) if self.video_duration > 0 else "",
        }

    def pick_folder(self):
        result = window.create_file_dialog(webview.FOLDER_DIALOG)
        if not result:
            return None
        path = result[0] if isinstance(result, (list, tuple)) else result
        self.output_dir = path
        return {"path": path}

    def open_output(self):
        if not self.output_dir:
            return None
        try:
            os.startfile(self.output_dir)  # noqa: S606 (Windows)
        except AttributeError:
            opener = "open" if sys.platform == "darwin" else "xdg-open"
            try:
                subprocess.Popen([opener, self.output_dir])
            except Exception as error:
                self._log("Не удалось открыть папку: %s" % error)
        except Exception as error:
            self._log("Не удалось открыть папку: %s" % error)
        return None

    # ---------- запуск / пауза / стоп ----------
    def start(self, params):
        if self.running:
            return {"ok": False, "error": "Уже выполняется"}
        if not self.video_path or not self.output_dir:
            return {"ok": False, "error": "Выберите видео и папку сохранения"}

        params = params or {}
        from_start = bool(params.get("from_start"))
        to_end = bool(params.get("to_end"))
        try:
            start_sec = 0 if from_start else int(params.get("start_sec", 0))
            end_sec = 0 if to_end else int(params.get("end_sec", 0))
        except (TypeError, ValueError):
            return {"ok": False, "error": "Время должно быть в формате ЧЧ:ММ:СС"}

        if not to_end and end_sec <= start_sec:
            return {"ok": False, "error": "«Конец» должно быть больше «Начала»"}

        self.running = True
        self.pause_event.clear()
        self.stop_event.clear()
        self.start_ts = time.time()
        threading.Thread(
            target=self._run,
            args=(start_sec, end_sec, from_start, to_end),
            daemon=True,
        ).start()
        return {"ok": True}

    def pause(self):
        if self.pause_event.is_set():
            self.pause_event.clear()
            self._log("▶ Продолжено")
            return {"paused": False}
        self.pause_event.set()
        self._log("⏸ Пауза")
        return {"paused": True}

    def stop(self):
        self.stop_event.set()
        self.pause_event.clear()
        self._log("⏹ Запрошена остановка")
        return {"ok": True}

    # ---------- рабочий поток ----------
    def _run(self, start_sec, end_sec, from_start, to_end):
        self._push("onStart")
        self._log("=== Старт ===")
        self._log("Видео: %s" % self.video_path)
        self._log("Папка: %s" % self.output_dir)
        saved = 0
        try:
            def on_progress(done, total):
                elapsed = time.time() - self.start_ts
                eta = (elapsed / done * (total - done)) if done else 0
                self._push("onProgress", {
                    "done": done, "total": total,
                    "elapsed": elapsed, "eta": eta,
                })

            saved = extract_frames(
                self.video_path,
                start_sec,
                end_sec,
                self.output_dir,
                from_start=from_start,
                to_end=to_end,
                on_progress=on_progress,
                on_log=self._log,
                pause_event=self.pause_event,
                stop_event=self.stop_event,
            )
            stopped = self.stop_event.is_set()
            if saved == 0 and not stopped:
                self._log("ВНИМАНИЕ: не сохранено ни одного кадра — смотри журнал выше.")
            self._push("onFinish", {
                "saved": saved, "stopped": stopped,
                "elapsed": time.time() - self.start_ts,
            })
        except Exception as error:
            self._log("ОШИБКА: %s" % error)
            self._push("onFinish", {
                "saved": saved, "stopped": True,
                "elapsed": time.time() - self.start_ts,
                "error": str(error),
            })
        finally:
            self.running = False


window = None


def main():
    global window
    api = Api()
    window = webview.create_window(
        "СекКадр — SecShot",
        html=HTML,
        js_api=api,
        width=1080,
        height=720,
        min_size=(480, 400),
        background_color="#0B0E11",
        resizable=True,
    )
    webview.start()


if __name__ == "__main__":
    main()
