import os
import cv2
import time
import shutil
import tempfile


def sec_to_name(sec):
    # ЧЧ-ММ-СС для ИМЕНИ файла (двоеточие в Windows запрещено -> дефисы)
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:02d}-{m:02d}-{s:02d}"


def sec_to_hms(sec):
    # ЧЧ:ММ:СС для ПОДПИСИ на кадре (здесь двоеточие можно)
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def draw_timestamp(frame, sec):
    # рисуем время прямо на скриншоте (левый нижний угол)
    # интервал: с какой по какую секунду сделан снимок
    text = f"{sec_to_hms(sec)}-{sec_to_hms(sec + 1)}"
    height = frame.shape[0]
    org = (12, height - 15)
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale, thickness = 0.9, 2
    # чёрная обводка + белый текст, чтобы читалось на любом фоне
    cv2.putText(
        frame,
        text,
        org,
        font,
        scale,
        (0, 0, 0),
        thickness + 3,
        cv2.LINE_AA
    )
    cv2.putText(
        frame,
        text,
        org,
        font,
        scale,
        (255, 255, 255),
        thickness,
        cv2.LINE_AA
    )


def save_image_unicode(path, frame):
    # cv2.imwrite НЕ умеет писать по путям с кириллицей на Windows и молча
    # возвращает False. Поэтому кодируем кадр в память и пишем файл сами.
    ext = os.path.splitext(path)[1] or ".jpg"
    ok, buf = cv2.imencode(ext, frame)
    if not ok:
        return False
    try:
        buf.tofile(path)  # numpy.tofile корректно работает с Unicode-путём
        return True
    except Exception:
        return False


def get_duration(video_path):
    # Длительность видео в секундах (целое). 0 — если определить не удалось.
    # Та же обработка кириллических путей, что и в extract_frames.
    tmp_video = None

    def path_is_ascii(p):
        try:
            p.encode("ascii")
            return True
        except UnicodeEncodeError:
            return False

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened() and not path_is_ascii(video_path):
        try:
            ext = os.path.splitext(video_path)[1] or ".mp4"
            fd, tmp_video = tempfile.mkstemp(suffix=ext)
            os.close(fd)
            shutil.copyfile(video_path, tmp_video)
            cap = cv2.VideoCapture(tmp_video)
        except Exception:
            pass

    if not cap.isOpened():
        if tmp_video and os.path.exists(tmp_video):
            try:
                os.remove(tmp_video)
            except Exception:
                pass
        return 0

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    if not fps or fps <= 0:
        fps = 25
    if total_frames and total_frames > 0:
        duration = total_frames / fps
    else:
        try:
            cap.set(cv2.CAP_PROP_POS_AVI_RATIO, 1.0)
            duration = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            cap.set(cv2.CAP_PROP_POS_MSEC, 0)
        except Exception:
            duration = 0
    cap.release()
    if tmp_video and os.path.exists(tmp_video):
        try:
            os.remove(tmp_video)
        except Exception:
            pass
    return int(duration) if duration and duration > 0 else 0


def extract_frames(
    video_path,
    start_sec,
    end_sec,
    output_dir,
    from_start=False,
    to_end=False,
    on_progress=None,
    on_log=None,
    pause_event=None,
    stop_event=None
):
    def log(msg):
        if on_log:
            on_log(msg)

    log(f"OpenCV версия: {cv2.__version__}")

    # cv2.VideoCapture на Windows не открывает файлы, если в пути есть кириллица
    # (не-ASCII символы). В этом случае копируем видео во временный файл с
    # латинским путём и открываем уже его.
    tmp_video = None

    def path_is_ascii(p):
        try:
            p.encode("ascii")
            return True
        except UnicodeEncodeError:
            return False

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened() and not path_is_ascii(video_path):
        log("Путь к видео содержит русские буквы — копирую во временный файл с латинским путём")
        try:
            ext = os.path.splitext(video_path)[1] or ".mp4"
            fd, tmp_video = tempfile.mkstemp(suffix=ext)
            os.close(fd)
            shutil.copyfile(video_path, tmp_video)
            cap = cv2.VideoCapture(tmp_video)
        except Exception as e:
            log(f"Не удалось скопировать видео во временный файл: {e}")

    if not cap.isOpened():
        if tmp_video and os.path.exists(tmp_video):
            try:
                os.remove(tmp_video)
            except Exception:
                pass
        raise ValueError(
            "Не удалось открыть видео. Возможно, на этом ПК нет кодеков/FFmpeg "
            "для OpenCV, либо путь к файлу недоступен."
        )

    # метаданные видео (для журнала и расчёта длительности)
    backend = cap.getBackendName() if hasattr(cap, "getBackendName") else "?"
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    log(f"Бэкенд: {backend}, fps={fps}, кадров={total_frames}, размер={width}x{height}")

    # битые метаданные (fps/кол-во кадров = 0) — считаем длительность запасным способом
    if not fps or fps <= 0:
        fps = 25
        log("fps не определён — беру 25 по умолчанию")
    if total_frames and total_frames > 0:
        duration = total_frames / fps
    else:
        try:
            cap.set(cv2.CAP_PROP_POS_AVI_RATIO, 1.0)
            duration = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
            cap.set(cv2.CAP_PROP_POS_MSEC, 0)
        except Exception:
            duration = 0
        log(f"Кол-во кадров неизвестно — длительность по времени: {duration:.1f} c")
    last_sec = int(duration) if duration and duration > 0 else 0

    if from_start:
        start_sec = 0
    if to_end and last_sec > 0:
        end_sec = last_sec

    start_sec = max(0, start_sec)
    if last_sec > 0:
        end_sec = min(end_sec, last_sec)
    log(f"Диапазон: {start_sec}..{end_sec} c (последняя секунда ~{last_sec})")

    os.makedirs(output_dir, exist_ok=True)

    # проверяем, что в папку реально можно писать
    test_path = os.path.join(output_dir, "_frame_extract_test.tmp")
    try:
        with open(test_path, "wb") as f:
            f.write(b"ok")
        os.remove(test_path)
    except Exception as e:
        raise ValueError(f"Нет доступа на запись в папку: {output_dir} ({e})")

    saved = 0
    read_fail = 0
    write_fail = 0
    stopped = False
    total = max(end_sec - start_sec + 1, 1)
    # +1 => конечная секунда тоже попадает в диапазон
    for i, sec in enumerate(range(start_sec, end_sec + 1)):
        # СТОП: пользователь прервал работу
        if stop_event is not None and stop_event.is_set():
            stopped = True
            log("Остановлено пользователем")
            break
        # ПАУЗА: ждём, пока снимут паузу (или нажмут Стоп)
        while pause_event is not None and pause_event.is_set():
            if stop_event is not None and stop_event.is_set():
                break
            time.sleep(0.1)
        if stop_event is not None and stop_event.is_set():
            stopped = True
            log("Остановлено пользователем")
            break
        cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000)
        ok, frame = cap.read()
        if not ok or frame is None:
            read_fail += 1
            log(f"[{sec_to_hms(sec)}] кадр не прочитан (декодер не отдал картинку)")
        else:
            draw_timestamp(frame, sec)  # подпись времени на самом кадре
            filename = os.path.join(output_dir, f"{sec_to_name(sec)}.jpg")
            if save_image_unicode(filename, frame):
                saved += 1
            else:
                write_fail += 1
                log(f"[{sec_to_hms(sec)}] не удалось записать файл: {filename}")
        if on_progress:
            on_progress(i + 1, total)

    cap.release()
    if tmp_video and os.path.exists(tmp_video):
        try:
            os.remove(tmp_video)  # убираем временную копию видео
        except Exception:
            pass
    status_note = " (остановлено)" if stopped else ""
    log(f"ИТОГ: сохранено={saved}, не прочитано={read_fail}, не записано={write_fail}{status_note}")
    if saved == 0 and read_fail > 0 and write_fail == 0:
        log("Диагноз: видео не декодируется на этом ПК (нет FFmpeg/кодеков в сборке).")
    elif saved == 0 and write_fail > 0:
        log("Диагноз: не получается записать файлы (путь/права/кириллица).")
    return saved
