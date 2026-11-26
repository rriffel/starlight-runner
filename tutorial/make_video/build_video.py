"""
Builds the STARLIGHT Runner class tutorial video (PT-BR captions, no audio).

Drives the real GUI (offscreen Qt) inside a fresh copy of the class folder,
composes each frame (GUI + dialogs + cursor + highlights + caption band)
and pipes them to ffmpeg.

    python build_video.py <workdir (the extracted aula/)> <out.mp4> <logo.png>
"""
import os
import sys
import math
import time
import subprocess

from PyQt5.QtWidgets import (QApplication, QDialog, QLineEdit, QDialogButtonBox, QMessageBox,
                             QScrollArea, QGroupBox, QFileDialog, QAbstractButton)
from PyQt5.QtCore import QTimer, Qt, QPoint, QPointF, QRect, QRectF
from PyQt5.QtGui import (QFont, QPainter, QImage, QColor, QPen, QBrush, QPolygonF, QPixmap,
                         QLinearGradient, QFontMetrics, QPainterPath)
from PyQt5.QtTest import QTest

WORKDIR, OUT_MP4, LOGO = sys.argv[1], sys.argv[2], sys.argv[3]
os.chdir(WORKDIR)

FPS = 15
W, H = 1920, 1080
GUI_H = 930
CAP_H = H - GUI_H
S = float(os.environ.get("QT_SCALE_FACTOR", "1"))  # GUI rendered at S× (larger text)

ACCENT = QColor("#38BDF8")
AMBER = QColor("#F59E0B")
EMERALD = QColor("#10B981")
BG0, BG1 = QColor("#0B1220"), QColor("#111C33")
TXT = QColor("#E5E7EB")
MUTED = QColor("#94A3B8")

app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setFont(QFont("Inter", 10))

from starlight_runner.main_gui import MainWindow  # noqa: E402

win = MainWindow()
win.resize(int(round(W / S)), int(round(GUI_H / S)))
print("window", win.width(), win.height(), "scale", W / win.width(), GUI_H / win.height(), flush=True)
win.move(0, 0)

# ---------------------------------------------------------------- ffmpeg
ff = subprocess.Popen(
    ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra",
     "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
     "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
     "-movflags", "+faststart", OUT_MP4],
    stdin=subprocess.PIPE)
n_frames = 0


def emit(img, count=1):
    global n_frames
    data = img.constBits().asstring(img.byteCount())
    for _ in range(count):
        ff.stdin.write(data)
    n_frames += count


def font(px, weight=QFont.Normal, family="Inter"):
    f = QFont(family)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


MONO = "DejaVu Sans Mono"

# ---------------------------------------------------------------- state
state = {
    "chapter": "",          # pill text in the caption band
    "caption": "",
    "cursor": QPointF(W * 0.5, GUI_H * 0.6),
    "cursor_on": False,
    "ripple": None,         # (point, phase 0..1)
    "hl": [],               # list of QRect (canvas coords) to outline
    "hl_label": "",
    "badge": "",            # top-right badge (e.g. "acelerado 5×")
}


def set_caption(chapter, text):
    state["chapter"], state["caption"] = chapter, text


def draw_caption_band(p):
    p.fillRect(0, GUI_H, W, CAP_H, QColor("#060B16"))
    p.fillRect(0, GUI_H, W, 3, ACCENT)
    x = 40
    if state["chapter"]:
        p.setFont(font(22, QFont.Bold))
        fm = QFontMetrics(p.font())
        tw = fm.horizontalAdvance(state["chapter"]) + 36
        r = QRectF(x, GUI_H + 24, tw, 44)
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRoundedRect(r, 22, 22)
        p.setPen(QColor("#04111F"))
        p.drawText(r, Qt.AlignCenter, state["chapter"])
        x += tw + 28
    p.setPen(TXT)
    p.setFont(font(29, QFont.Medium))
    p.drawText(QRectF(x, GUI_H + 18, W - x - 40, CAP_H - 30),
               Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap, state["caption"])


def draw_cursor(p, pt):
    poly = QPolygonF([QPointF(0, 0), QPointF(0, 34), QPointF(9, 26), QPointF(15, 40),
                      QPointF(21, 37), QPointF(15, 24), QPointF(26, 24)])
    poly.translate(pt)
    p.setPen(QPen(QColor("#000000"), 2))
    p.setBrush(QColor("#FFFFFF"))
    p.drawPolygon(poly)


def draw_ripple(p, pt, ph):
    p.setBrush(Qt.NoBrush)
    c = QColor(AMBER)
    c.setAlphaF(max(0.0, 1 - ph))
    p.setPen(QPen(c, 5))
    r = 12 + 40 * ph
    p.drawEllipse(pt, r, r)


def draw_highlights(p):
    if not state["hl"]:
        return
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(AMBER, 4))
    for r in state["hl"]:
        p.drawRoundedRect(QRectF(r).adjusted(-6, -6, 6, 6), 10, 10)
    if state["hl_label"]:
        r0 = state["hl"][0]
        p.setFont(font(22, QFont.Bold))
        fm = QFontMetrics(p.font())
        tw = fm.horizontalAdvance(state["hl_label"]) + 28
        x = min(r0.left() - 6, W - tw - 10)
        y = r0.top() - 50 if r0.top() > 60 else r0.bottom() + 12
        lr = QRectF(x, y, tw, 38)
        p.setPen(Qt.NoPen)
        p.setBrush(AMBER)
        p.drawRoundedRect(lr, 8, 8)
        p.setPen(QColor("#1F1300"))
        p.drawText(lr, Qt.AlignCenter, state["hl_label"])


def draw_badge(p):
    if not state["badge"]:
        return
    p.setFont(font(24, QFont.Bold))
    fm = QFontMetrics(p.font())
    tw = fm.horizontalAdvance(state["badge"]) + 40
    r = QRectF(W - tw - 30, 20, tw, 48)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(239, 68, 68, 230))
    p.drawRoundedRect(r, 24, 24)
    p.setPen(QColor("white"))
    p.drawText(r, Qt.AlignCenter, state["badge"])


# ---------------------------------------------------------------- GUI frames
def visible_dialogs():
    out = []
    # detached windows (Batch Files) first, then dialogs on top of them
    tops = [t for t in app.topLevelWidgets() if t is not win and t.isVisible()
            and (isinstance(t, QDialog) or type(t).__name__ == "BatchResultsWindow")]
    tops.sort(key=lambda t: isinstance(t, QDialog))
    for t in tops:
        if True:
            if not t.property("_centered"):
                if isinstance(t, QFileDialog):
                    t.resize(int(1000 / S), int(620 / S))
                if type(t).__name__ == "BatchResultsWindow":
                    t.resize(int(1400 / S), int(780 / S))
                t.adjustSize() if isinstance(t, QMessageBox) else None
                t.move(win.pos() + QPoint(int((win.width() - t.width()) / 2), int((win.height() - t.height()) / 2 - 30)))
                t.setProperty("_centered", True)
            out.append(t)
    return out


def scale_xy():
    """canvas pixels per logical pixel (the window may be larger than asked: minimum size)."""
    return W / win.width(), GUI_H / win.height()


def gui_frame():
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRect(0, 0, W, GUI_H), win.grab())
    dlgs = visible_dialogs()
    if dlgs:
        p.fillRect(0, 0, W, GUI_H, QColor(0, 0, 0, 120))
        for d in dlgs:
            sx, sy = scale_xy()
            off = d.pos() - win.pos()
            dr = QRect(int(off.x() * sx), int(off.y() * sy), int(d.width() * sx), int(d.height() * sy))
            p.fillRect(QRectF(dr).translated(8, 10), QColor(0, 0, 0, 120))
            p.drawPixmap(dr, d.grab())
            p.setPen(QPen(ACCENT, 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(dr))
    draw_highlights(p)
    draw_badge(p)
    if state["ripple"]:
        draw_ripple(p, *state["ripple"])
    if state["cursor_on"]:
        draw_cursor(p, state["cursor"])
    draw_caption_band(p)
    p.end()
    return img


def hold(sec):
    app.processEvents()
    emit(gui_frame(), max(1, int(round(sec * FPS))))


def read_time(text, base=2.5):
    return max(base, len(text) / 15.0)


def widget_rect(wdg):
    """Rect of a widget in canvas coordinates (main window or a dialog)."""
    top = wdg.window()
    tl = wdg.mapTo(top, QPoint(0, 0))
    if top is not win:
        tl += top.pos() - win.pos()
    sx, sy = scale_xy()
    return QRect(int(tl.x() * sx), int(tl.y() * sy), int(wdg.width() * sx), int(wdg.height() * sy))


def move_to(target, dur=0.7):
    if isinstance(target, QRect):
        dst = QPointF(target.center())
    elif isinstance(target, (QPointF, QPoint)):
        dst = QPointF(target)
    else:
        dst = QPointF(widget_rect(target).center())
    state["cursor_on"] = True
    src = QPointF(state["cursor"])
    n = max(2, int(dur * FPS))
    app.processEvents()
    for i in range(1, n + 1):
        t = i / n
        e = t * t * (3 - 2 * t)
        state["cursor"] = src + (dst - src) * e
        emit(gui_frame())


def ripple():
    for i in range(6):
        state["ripple"] = (QPointF(state["cursor"]), i / 6)
        emit(gui_frame())
    state["ripple"] = None


def highlight(widgets, label="", text=None, sec=None, chapter=None):
    state["hl"] = [widget_rect(w_) if not isinstance(w_, QRect) else w_ for w_ in widgets]
    state["hl_label"] = label
    if text is not None:
        set_caption(chapter if chapter is not None else state["chapter"], text)
    hold(sec if sec is not None else read_time(state["caption"]))
    state["hl"], state["hl_label"] = [], ""


def wait_until(cond, timeout=30.0):
    t0 = time.time()
    while not cond():
        if time.time() - t0 > timeout:
            raise TimeoutError("wait_until timed out")
        yield


def modal(kind=None, title=None):
    m = app.activeModalWidget()
    if m is None or not m.isVisible():
        return None
    if kind and not isinstance(m, kind):
        return None
    if title and title not in m.windowTitle():
        return None
    return m


def click(wdg, dur=0.7):
    """Move the cursor to the widget, show the click, schedule the real click."""
    move_to(wdg, dur)
    ripple()
    QTimer.singleShot(0, wdg.click)


def find_groupbox(prefix):
    for g in win.findChildren(QGroupBox):
        if g.title().replace("&", "").startswith(prefix):
            return g
    raise KeyError(prefix)


def msgbox_button(mb, std):
    return mb.button(std)


def file_dialog_fill(dlg, name):
    le = dlg.findChild(QLineEdit, "fileNameEdit")
    move_to(le, 0.6)
    ripple()
    for i in range(1, len(name) + 1):
        le.setText(name[:i])
        if i % 2 == 0 or i == len(name):
            emit(gui_frame())
    hold(0.6)
    box = dlg.findChild(QDialogButtonBox)
    btn = box.button(QDialogButtonBox.Save) or box.button(QDialogButtonBox.Open)
    if btn is None:
        btn = [b for b in box.findChildren(QAbstractButton)][0]
    move_to(btn, 0.5)
    ripple()
    QTimer.singleShot(0, lambda: QTest.keyClick(le, Qt.Key_Return))


# ---------------------------------------------------------------- cards
def card_base():
    img = QImage(W, H, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    g = QLinearGradient(0, 0, W, H)
    g.setColorAt(0, BG0)
    g.setColorAt(1, BG1)
    p.fillRect(0, 0, W, H, g)
    return img, p


def title_card(sec):
    img, p = card_base()
    pix = QPixmap(LOGO).scaledToHeight(520, Qt.SmoothTransformation)
    p.drawPixmap(160, (H - pix.height()) // 2, pix)
    x = 160 + pix.width() + 110
    p.setPen(ACCENT)
    p.setFont(font(96, QFont.Black))
    p.drawText(x, 380, "STARLIGHT Runner")
    p.setPen(TXT)
    p.setFont(font(44, QFont.Medium))
    p.drawText(QRectF(x, 420, W - x - 120, 160), Qt.TextWordWrap,
               "Tutorial: síntese de populações estelares com a interface gráfica")
    p.setPen(MUTED)
    p.setFont(font(30))
    p.drawText(x, 660, "Material da aula · pasta aula/ · 8 espectros, base BC03 com 45 SSPs")
    p.fillRect(x, 700, 140, 6, EMERALD)
    p.end()
    emit(img, int(sec * FPS))


def bullet_card(title, bullets, sec, subtitle=None, mono_lines=()):
    img, p = card_base()
    p.setPen(ACCENT)
    p.setFont(font(64, QFont.Black))
    p.drawText(140, 190, title)
    p.fillRect(140, 220, 120, 6, EMERALD)
    y = 300
    if subtitle:
        p.setPen(MUTED)
        p.setFont(font(30))
        p.drawText(QRectF(140, y - 10, W - 280, 80), Qt.TextWordWrap, subtitle)
        y += 80
    for b in bullets:
        is_code = b.startswith("$ ") or b.startswith("`")
        if is_code:
            code = b.strip("`")
            p.setFont(font(30, family=MONO))
            fm = QFontMetrics(p.font())
            r = QRectF(200, y - 6, fm.horizontalAdvance(code) + 48, 62)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#020617"))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QColor("#A5F3FC"))
            p.drawText(r, Qt.AlignCenter, code)
            y += 86
            continue
        p.setBrush(EMERALD)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(160, y + 22), 8, 8)
        p.setPen(TXT)
        p.setFont(font(36))
        r = QRectF(190, y, W - 330, 200)
        br = p.boundingRect(r, Qt.TextWordWrap, b)
        p.drawText(r, Qt.TextWordWrap, b)
        y += br.height() + 30
    p.end()
    emit(img, int(sec * FPS))


def table_card(title, rows, sec, note=None):
    img, p = card_base()
    p.setPen(ACCENT)
    p.setFont(font(60, QFont.Black))
    p.drawText(140, 160, title)
    p.fillRect(140, 188, 120, 6, EMERALD)
    y = 250
    for i, (a, b) in enumerate(rows):
        if i % 2 == 0:
            p.fillRect(QRectF(130, y - 8, W - 260, 64), QColor(255, 255, 255, 12))
        p.setPen(QColor("#A5F3FC"))
        p.setFont(font(27, family=MONO))
        p.drawText(QRectF(150, y - 8, 720, 64), Qt.AlignVCenter, a)
        p.setPen(TXT)
        p.setFont(font(29))
        p.drawText(QRectF(900, y - 8, W - 1040, 64), Qt.AlignVCenter | Qt.TextWordWrap, b)
        y += 66
    if note:
        p.setPen(MUTED)
        p.setFont(font(28))
        p.drawText(QRectF(140, y + 20, W - 280, 100), Qt.TextWordWrap, note)
    p.end()
    emit(img, int(sec * FPS))


class Terminal:
    """Fake terminal window; commands are typed, outputs are real (captured)."""
    def __init__(self, cwd="~"):
        self.lines = []      # (kind, text): kind in prompt/out
        self.cwd = cwd
        self.chapter = ""
        self.caption = ""

    def frame(self, partial=None, cursor=True):
        img, p = card_base()
        r = QRectF(110, 60, W - 220, GUI_H - 110)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#020617"))
        p.drawRoundedRect(r, 16, 16)
        p.setBrush(QColor("#1E293B"))
        path = QPainterPath()
        path.addRoundedRect(QRectF(r.left(), r.top(), r.width(), 52), 16, 16)
        p.drawPath(path)
        p.fillRect(QRectF(r.left(), r.top() + 36, r.width(), 16), QColor("#1E293B"))
        for i, c in enumerate(("#EF4444", "#F59E0B", "#10B981")):
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(r.left() + 34 + 30 * i, r.top() + 26), 9, 9)
        p.setPen(MUTED)
        p.setFont(font(22))
        p.drawText(QRectF(r.left(), r.top(), r.width(), 52), Qt.AlignCenter, "Terminal")
        p.setFont(font(27, family=MONO))
        fm = QFontMetrics(p.font())
        lh = fm.height() + 6
        lines = list(self.lines)
        if partial is not None:
            lines.append(("prompt", partial))
        max_lines = int((r.height() - 90) // lh)
        lines = lines[-max_lines:]
        y = r.top() + 80 + fm.ascent()
        last_x = None
        for kind, (cwd, text) in [(k, t if isinstance(t, tuple) else ("", t)) for k, t in lines]:
            x = r.left() + 34
            if kind == "prompt":
                pr = f"aluno@linux:{cwd}$ "
                p.setPen(EMERALD)
                p.drawText(QPointF(x, y), pr)
                x += fm.horizontalAdvance(pr)
                p.setPen(QColor("#F8FAFC"))
            else:
                p.setPen(QColor("#CBD5E1"))
            p.drawText(QPointF(x, y), text)
            last_x = x + fm.horizontalAdvance(text)
            y += lh
        if cursor and partial is not None and last_x is not None:
            p.fillRect(QRectF(last_x + 2, y - lh - fm.ascent() + 2, 14, fm.ascent() + 4), QColor("#F8FAFC"))
        p.end()
        # caption band on top of the card
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        q.setRenderHint(QPainter.TextAntialiasing)
        state["chapter"], state["caption"] = self.chapter, self.caption
        draw_caption_band(q)
        q.end()
        return img

    def say(self, chapter, caption, sec=None):
        self.chapter, self.caption = chapter, caption
        emit(self.frame(partial=(self.cwd, "")), int((sec if sec is not None else read_time(caption)) * FPS))

    def type(self, cmd, pause=0.5):
        step = 1 if len(cmd) < 30 else 2
        for i in list(range(0, len(cmd), step)) + [len(cmd)]:
            emit(self.frame(partial=(self.cwd, cmd[:i])))
        emit(self.frame(partial=(self.cwd, cmd)), int(pause * FPS))
        self.lines.append(("prompt", (self.cwd, cmd)))

    def out(self, text, sec=0.4, per_line=0.0):
        for ln in text.rstrip("\n").split("\n"):
            self.lines.append(("out", ln))
            if per_line:
                emit(self.frame(partial=(self.cwd, "")), max(1, int(per_line * FPS)))
        emit(self.frame(partial=(self.cwd, "")), max(1, int(sec * FPS)))


def csv_preview_card(path, sec):
    """First columns of the real batch table."""
    import pandas as pd
    df = pd.read_csv(path)
    cols = [c for c in df.columns][:8]
    img, p = card_base()
    p.setPen(ACCENT)
    p.setFont(font(56, QFont.Black))
    p.drawText(140, 150, "out/pylight_props.csv")
    p.fillRect(140, 178, 120, 6, EMERALD)
    p.setPen(MUTED)
    p.setFont(font(28))
    p.drawText(140, 240, f"{len(df)} espectros × {len(df.columns)} colunas (as primeiras abaixo; "
                         "frações de luz xy…xo e de massa my…mo em %)")
    x0, y = 140, 300
    widths = [520] + [150] * (len(cols) - 1)
    p.setFont(font(26, QFont.Bold, MONO))
    x = x0
    p.setPen(QColor("#A5F3FC"))
    for c, w_ in zip(cols, widths):
        p.drawText(QRectF(x, y, w_, 50), Qt.AlignVCenter, str(c))
        x += w_
    y += 56
    p.setFont(font(26, family=MONO))
    for i, (_, row) in enumerate(df.iterrows()):
        if i % 2 == 0:
            p.fillRect(QRectF(x0 - 12, y, sum(widths) + 24, 54), QColor(255, 255, 255, 12))
        x = x0
        p.setPen(TXT)
        for c, w_ in zip(cols, widths):
            v = row[c]
            txt = f"{v:.2f}" if isinstance(v, float) else str(v)
            p.drawText(QRectF(x, y, w_, 54), Qt.AlignVCenter, txt)
            x += w_
        y += 56
    p.end()
    state["chapter"], state["caption"] = "6 · Todos de uma vez", \
        "O CSV tem um espectro por linha, com as mesmas colunas do Export Table: pronto para comparar."
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    draw_caption_band(q)
    q.end()
    # the card is taller than the band area: keep the band visible on top
    emit(img, int(sec * FPS))


def figures_card(fig_dir, sec):
    """Thumbnails of the real batch figures."""
    names = sorted(f for f in os.listdir(fig_dir) if f.endswith(".png"))[:6]
    img, p = card_base()
    cols, pad = 3, 30
    tw = (W - 2 * 80 - (cols - 1) * pad) // cols
    th = int(tw * 0.66)
    for i, n in enumerate(names):
        pix = QPixmap(os.path.join(fig_dir, n)).scaled(tw, th, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        r, c = divmod(i, cols)
        x = 80 + c * (tw + pad) + (tw - pix.width()) // 2
        y = 40 + r * (th + 60)
        p.fillRect(QRectF(x - 6, y - 6, pix.width() + 12, pix.height() + 12), QColor("white"))
        p.drawPixmap(x, y, pix)
        p.setPen(MUTED)
        p.setFont(font(22, family=MONO))
        p.drawText(QRectF(80 + c * (tw + pad), y + pix.height() + 8, tw, 34), Qt.AlignCenter, n)
    p.end()
    state["chapter"], state["caption"] = "6 · Todos de uma vez", \
        f"E as figuras em out/figures: uma por espectro ({len(os.listdir(fig_dir))} no total), iguais às do Step 4."
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    draw_caption_band(q)
    q.end()
    emit(img, int(sec * FPS))


def ls_output():
    return subprocess.run(["ls", "-C"], capture_output=True, text=True,
                          env=dict(os.environ, COLUMNS="96")).stdout


# ---------------------------------------------------------------- the script
def script():
    # ---- opening cards
    title_card(6)
    bullet_card("Antes de começar", [
        "Linux 64 bits (o executável do STARLIGHT que vem na pasta da aula é para Linux).",
        "Python 3.10, de preferência num ambiente conda.",
        "Instale o STARLIGHT Runner com o pip:",
        "$ pip install git+https://github.com/rriffel/starlight-runner.git",
    ], 13)

    term = Terminal("~")
    term.say("1 · Baixar", "Baixe a pasta da aula (aula.tgz) do GitHub do STARLIGHT Runner e descompacte.", 4)
    term.type("wget -q https://github.com/rriffel/starlight-runner/raw/main/aula.tgz")
    term.type("tar xzf aula.tgz")
    term.type("cd aula")
    term.cwd = "~/aula"
    term.type("ls")
    term.out(LS_TXT, 1.0)
    term.say("1 · Baixar", "Tudo o que o ajuste precisa já está aqui: o executável, o .config, a base, os espectros e as máscaras.", 5)

    table_card("O que tem na pasta aula/", [
        ("StarlightChains_v04RR_…exe", "o STARLIGHT (Linux, 64 bits)"),
        ("StCv04.C99.config", "parâmetros técnicos; normalização em 4010–4060 Å, l_norm = 4035 Å"),
        ("Base.BC03.N  +  BasesDir/", "45 SSPs de Bruzual & Charlot (2003), Chabrier, Z = 0.004, 0.02, 0.05"),
        ("spectra/", "8 espectros observados (.csv: wavelength, flux_mean; 3700–6930 Å)"),
        ("mask/", "uma máscara por espectro, com as linhas de emissão ópticas"),
        ("Masks.EmLines.SDSS.gm", "a mesma máscara, para usar como máscara padrão"),
        ("starlight_gui_config_aula.json", "configuração pronta da interface"),
        ("run_starlight_aula.py", "a mesma configuração como script Python (sem interface)"),
    ], 16, note="Os CSVs não têm coluna de erro: por isso o espectro de erro fica desligado no ajuste.")

    term.say("2 · Abrir", "Abra a interface DE DENTRO da pasta aula: o STARLIGHT lê o .config e a lista da base "
                          "a partir da pasta onde foi aberto.", 6)
    term.type("starlight-runner-gui", 1.0)

    # ---- GUI
    win.show()
    yield
    win.set_active_page(0)
    yield
    set_caption("2 · Abrir", "A interface tem quatro passos, na barra lateral. Nesta aula usamos o Step 3 "
                             "(rodar o STARLIGHT) e o Step 4 (analisar os resultados).")
    state["cursor"] = QPointF(900, 600)
    hold(1.0)
    highlight(win.nav_buttons, "4 passos")

    # Load Config State
    btn_load = [b for b in win.findChildren(QAbstractButton) if b.text() == "Load Config State"][0]
    set_caption("3 · Configurar", "Clique em Load Config State e escolha starlight_gui_config_aula.json: "
                                  "ele preenche todos os campos para a aula.")
    hold(1.5)
    click(btn_load)
    yield from wait_until(lambda: modal(QFileDialog))
    hold(2.5)
    file_dialog_fill(modal(QFileDialog), "starlight_gui_config_aula.json")
    yield from wait_until(lambda: modal() is None)
    yield
    hold(0.8)

    # Step 3
    set_caption("3 · Configurar", "Agora vá ao Step 3 (STARLIGHT Grid).")
    click(win.nav_buttons[2])
    yield
    yield
    hold(2.0)
    ch = "3 · Configurar"
    highlight([win.txt_obs_dir, win.combo_spec_ext], "spectra / *.csv",
              "Espectros observados: todos os *.csv da pasta spectra. Os CSVs são convertidos "
              "sozinhos para o formato do STARLIGHT.", chapter=ch)
    highlight([win.txt_mask_dir_step3, win.txt_mask_ext], "mask / .mask",
              "Máscaras: para cada espectro, mask/<espectro>.mask, com as linhas de emissão que "
              "ficam fora do ajuste.")
    highlight([win.txt_config_file], "StCv04.C99.config",
              "O arquivo .config tem os parâmetros técnicos do ajuste (limites, número de cadeias, etc.).")
    highlight([win.txt_base_dir, win.txt_base_file], "45 SSPs BC03",
              "A base: Base.BC03.N lista os 45 espectros de populações estelares simples (SSPs) "
              "guardados em BasesDir.")
    highlight([win.txt_out_dir], "out",
              "Os resultados (um arquivo .out por espectro) saem na pasta out.")
    highlight([win.spin_fit_ini, win.spin_fit_fin], "3700–6900 Å",
              "Faixa de comprimento de onda ajustada: 3700 a 6900 Å.")
    highlight([win.spin_l_norm, win.spin_llow_norm, win.spin_lupp_norm], "normalização",
              "Janela de normalização (também usada para a S/N): 4010–4060 Å. As bases são "
              "normalizadas na média, 4035 Å, igual ao .config.")

    scroll = win.btn_run_starlight
    while scroll is not None and not isinstance(scroll, QScrollArea):
        scroll = scroll.parentWidget()
    sa = scroll
    bar = sa.verticalScrollBar()
    start, end = bar.value(), bar.maximum()
    for i in range(1, 13):
        bar.setValue(int(start + (end - start) * i / 12))
        app.processEvents()
        emit(gui_frame())
    highlight([win.chk_err_spec, win.chk_flag_spec], "desligados",
              "Espectro de erro e de flags desligados: os CSVs da aula não têm coluna de erro.")

    # Run
    set_caption("4 · Rodar", "Tudo pronto: clique em Run STARLIGHT.")
    hold(2.0)
    click(win.btn_run_starlight)
    yield from wait_until(lambda: modal(QMessageBox))
    set_caption("4 · Rodar", "Responda Yes: a interface gera os arquivos de grid (grid_*.inp) e salva a "
                             "configuração antes de rodar.")
    hold(read_time(state["caption"]))
    mb = modal(QMessageBox)
    click(mb.button(QMessageBox.Yes))
    yield from wait_until(lambda: modal(QMessageBox, "Grids Generated"))
    set_caption("4 · Rodar", "Grids gerados para os 8 espectros. Os CSVs foram convertidos para "
                             "starlight_input/*.spec (veja o console à direita).")
    hold(read_time(state["caption"]))
    click(modal(QMessageBox).button(QMessageBox.Ok))
    yield from wait_until(lambda: modal(QFileDialog))
    set_caption("4 · Rodar", "Salve a configuração. Pode manter o nome sugerido (starlight_gui_config.json); "
                             "assim o arquivo original da aula não é sobrescrito.")
    hold(read_time(state["caption"]))
    file_dialog_fill(modal(QFileDialog), "starlight_gui_config.json")
    yield from wait_until(lambda: modal(QMessageBox, "Config Saved"))
    hold(1.5)
    click(modal(QMessageBox).button(QMessageBox.Ok))
    yield from wait_until(lambda: modal() is None)

    # running: time-lapse (1 video frame every 1/3 s of wall time → 5×)
    set_caption("4 · Rodar", "O STARLIGHT está rodando: o console mostra o andamento. "
                             "Os 8 ajustes levam menos de 1 minuto.")
    state["cursor_on"] = False
    state["badge"] = "acelerado 5×"
    t_last = 0.0
    t0 = time.time()
    while not modal(QMessageBox, "Finished"):
        now = time.time()
        if now - t_last >= 1 / 3:
            t_last = now
            app.processEvents()
            emit(gui_frame())
        if now - t0 > 600:
            raise TimeoutError("STARLIGHT run too long")
        yield
    state["badge"] = ""
    state["cursor_on"] = True
    print(f"STARLIGHT run: {time.time() - t0:.1f} s", flush=True)
    set_caption("4 · Rodar", "Pronto! Os 8 ajustes terminaram e estão na pasta out.")
    hold(3.0)
    click(modal(QMessageBox).button(QMessageBox.Ok))
    yield from wait_until(lambda: modal() is None)
    hold(0.5)

    # Step 4
    ch = "5 · Resultados"
    set_caption(ch, "Vá ao Step 4 (Results & Analysis) e clique em Open Result(s) (.out).")
    click(win.nav_buttons[3])
    yield
    yield
    hold(1.5)
    btn_open = [b for b in win.findChildren(QAbstractButton) if b.text() == "Open Result(s) (.out)"][0]
    click(btn_open)
    yield from wait_until(lambda: modal(QFileDialog))
    set_caption(ch, "Escolha um ajuste na pasta out, por exemplo out/IntegratedSpec_r_2.0_0.out.")
    hold(2.5)
    file_dialog_fill(modal(QFileDialog), "out/IntegratedSpec_r_2.0_0.out")
    yield from wait_until(lambda: modal() is None)
    yield
    hold(1.0)
    state["cursor_on"] = False
    spec_rect = widget_rect(win.canvas_results)
    top = QRect(spec_rect.left(), spec_rect.top(), spec_rect.width(), int(spec_rect.height() * 0.62))
    bot = QRect(spec_rect.left(), spec_rect.top() + int(spec_rect.height() * 0.66),
                spec_rect.width(), int(spec_rect.height() * 0.34))
    highlight([top], "observado × sintético",
              "Em cima: o espectro observado (preto) e o espectro sintético do STARLIGHT (vermelho). "
              "Embaixo, o resíduo: os picos são as linhas de emissão mascaradas.", chapter=ch)
    highlight([bot], "populações",
              "As frações de luz (barras cheias) e de massa (pontilhado) por idade, por metalicidade "
              "e em quatro faixas de idade.")
    highlight([find_groupbox("2. Fit Metrics")], "métricas",
              "À esquerda, a qualidade do ajuste (χ², adev, S/N) e as propriedades físicas: extinção A_V, "
              "cinemática (v₀, σ) e idades e metalicidades médias.")
    highlight([b for b in win.findChildren(QAbstractButton) if b.text().startswith(("Export Plots", "Export Table"))], "exportar",
              "Os gráficos e a tabela de propriedades podem ser exportados (PNG/PDF e CSV).")

    state["cursor_on"] = True
    set_caption(ch, "Compare com outro espectro: abra out/IntegratedSpec_r_2.0_7.out.")
    click(btn_open)
    yield from wait_until(lambda: modal(QFileDialog))
    file_dialog_fill(modal(QFileDialog), "out/IntegratedSpec_r_2.0_7.out")
    yield from wait_until(lambda: modal() is None)
    yield
    state["cursor_on"] = False
    set_caption(ch, "Cada .out é um ajuste. Dá para abrir um por um, mas há um jeito mais rápido...")
    hold(4.0)

    # ---- Batch Files: all .out at once
    ch = "6 · Todos de uma vez"
    state["cursor_on"] = True
    btn_batch = [b for b in win.findChildren(QAbstractButton) if b.text().startswith("Batch Files")][0]
    sa = btn_batch.parentWidget()
    while sa is not None and not isinstance(sa, QScrollArea):
        sa = sa.parentWidget()
    if sa is not None:                       # the button may be below the visible part of the panel
        bar = sa.verticalScrollBar()
        start = bar.value()
        sa.ensureWidgetVisible(btn_batch, 0, 40)
        end = bar.value()
        for i in range(1, 11):
            bar.setValue(int(start + (end - start) * i / 10))
            app.processEvents()
            emit(gui_frame())
    highlight([btn_batch], "Batch Files",
              "Batch Files (all .out), abaixo do Export Table, processa todos os ajustes de uma pasta "
              "de uma vez, como o laço do PyLight.", chapter=ch)
    click(btn_batch)
    yield
    yield from wait_until(lambda: getattr(win, "_batch_window", None) is not None
                          and win._batch_window.isVisible())
    yield
    bw = win._batch_window
    hold(2.0)
    highlight([bw.txt_dir, bw.txt_pattern], "out / *.out",
              "Ela abre numa janela separada. Escolha a pasta e o padrão dos arquivos: aqui, todos os "
              "*.out da pasta out (padrões como NGC*_r_*.out também funcionam).")
    highlight([bw.tbl_files], "8 arquivos",
              "A tabela mostra os arquivos encontrados: os 8 ajustes da aula.")
    btn_cfg = [b for b in bw.findChildren(QAbstractButton) if b.text().startswith("Open Configuration")][0]
    highlight([btn_cfg], "PyLight",
              "A configuração do PyLight é a mesma do Step 4 (Open Configuration Editor).")
    highlight([bw.sb_dist, bw.btn_load_info, bw.btn_save_info], "distâncias",
              "A distância D (Mpc) entra nas massas e SFRs. Galáxias diferentes? Digite o D de cada uma "
              "na tabela, ou carregue um CSV com o nome do .out e D (Load CSV); células vazias usam o D padrão.")
    highlight([bw.tbl_files], "colunas extras",
              "As outras colunas desse CSV (nome da galáxia, z, tipo...) aparecem na tabela, podem ser "
              "editadas e vão para o CSV de saída. Save CSV guarda a tabela editada.")
    highlight([bw.txt_csv], "um só CSV",
              "Tabela: um único CSV com todos os espectros, um embaixo do outro.")
    highlight([bw.chk_figs, bw.txt_fig_dir, bw.combo_fmt, bw.spin_dpi], "figuras",
              "Figuras: uma por espectro, iguais às do Step 4, na pasta que você escolher (PNG, PDF ou SVG).")
    set_caption(ch, "Clique em Process All.")
    hold(1.5)
    click(bw.btn_run)
    while True:
        m = modal(QMessageBox)
        if m is not None and m.button(QMessageBox.Yes) is not None:   # table already exists
            click(m.button(QMessageBox.Yes))
        elif m is not None and "Batch Files" in m.windowTitle():
            break
        yield
    set_caption(ch, "Pronto: 8 linhas no CSV e 8 figuras, em poucos segundos. O log mostra cada arquivo.")
    hold(read_time(state["caption"]))
    click(modal(QMessageBox).button(QMessageBox.Ok))
    yield from wait_until(lambda: modal() is None)
    state["cursor_on"] = False
    hold(2.0)
    bw.close()
    yield
    csv_preview_card(os.path.join("out", "pylight_props.csv"), 9)
    figures_card(os.path.join("out", "figures"), 8)

    # ---- small monitors
    ch = "Dica"
    state["cursor_on"] = True
    set_caption(ch, "Monitor pequeno? A janela pode ser reduzida, e o botão ☰ Side panel (ou a tecla F9) "
                    "esconde a barra lateral, deixando mais espaço para os gráficos.")
    hold(3.0)
    click(win.btn_toggle_sidebar)
    yield
    yield
    hold(4.0)
    set_caption(ch, "Clique de novo (ou F9) para a barra lateral voltar.")
    click(win.btn_toggle_sidebar)
    yield
    yield
    state["cursor_on"] = False
    hold(3.0)

    # ---- script alternative
    term2 = Terminal("~/aula")
    term2.say("Sem interface", "O mesmo ajuste também roda por script: run_starlight_aula.py faz o que o "
                               "Step 3 faz e grava a tabela do PyLight em out/pylight_props.csv.", 7)
    term2.type("python run_starlight_aula.py", 0.6)
    t0 = time.time()
    res = subprocess.run([sys.executable, "run_starlight_aula.py"], capture_output=True, text=True)
    print(f"script run: {time.time() - t0:.1f} s, rc={res.returncode}", flush=True)
    term2.out(res.stdout.replace(os.path.expanduser("~"), "~"), 2.0, per_line=0.5)
    term2.say("Sem interface", "Os parâmetros ficam no começo do script (paths, synthesis, monte_carlo, pylight). "
                               "Edite e rode de novo; para massas e SFRs, coloque a distância em galaxy_distance.", 9)
    term2.say("Sem interface", "Na interface, Export Script (.py) salva a configuração atual como um script assim, "
                               "e Load Script (.py) faz o caminho inverso.", 7)

    bullet_card("Para explorar", [
        "Step 1: carregue um CSV, aplique correções (A_V, redshift, rebin, cortes), clique em "
        "Run Preprocessing e salve o .spec.",
        "Step 2: carregue o espectro, use Load Optical Preset ou marque regiões com o mouse e salve a máscara.",
        "Step 3: marque Use standard mask e escolha Masks.EmLines.SDSS.gm para usar a mesma máscara "
        "em todos os espectros.",
        "Mudou a janela de normalização? Ao gerar os grids, a interface pergunta se deve atualizar o "
        ".config (o original fica guardado como .bak).",
    ], 22)
    bullet_card("Bom trabalho!", [
        "Instruções completas: aula/README.md",
        "Código e documentação: github.com/rriffel/starlight-runner",
    ], 7)

    ff.stdin.close()
    ff.wait()
    print(f"done: {n_frames} frames = {n_frames / FPS:.1f} s → {OUT_MP4}", flush=True)
    app.quit()


# ---------------------------------------------------------------- real outputs used in the terminal scenes
LS_TXT = ls_output()

gen = script()


def tick():
    try:
        next(gen)
    except StopIteration:
        timer.stop()
    except Exception:
        import traceback
        traceback.print_exc()
        timer.stop()
        try:
            ff.stdin.close()
        except Exception:
            pass
        app.exit(1)


timer = QTimer()
timer.timeout.connect(tick)
timer.start(5)
sys.exit(app.exec_())
