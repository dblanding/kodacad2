"""Minimalist dialog theme (Session 179, Doug: take the Creo E/D
dialog as the model -- small, landing in the upper-left corner of the
viewport so the geometry of interest stays visible).

Three shared pieces, so every dialog can be converted the same way:

  * apply_minimal(dlg)       -- compact stylesheet + a small tool-window
                                frame (no taskbar entry, stays above
                                the main window).
  * place_top_left(dlg, win) -- park the dialog in the viewport's
                                upper-left corner.
  * icon_bar(...)            -- the green check / red cross / ? row
                                (accept, cancel, help).
  * InfoWindow               -- an auxiliary floating window for the
                                detail text that used to crowd the
                                dialog itself (the '?' button toggles
                                it). It sits OUTSIDE the main window
                                when the screen has room (Doug works on
                                an external monitor), otherwise over
                                the lower-right of the viewport.
  * set_awaiting(widget, on) -- the Creo 'yellow field = pick something
                                now' cue.
  * accept_calc_value(win, edit) -- let the RPN calculator's X/Y/Z/T
                                buttons fill a numeric field (the
                                main window's valueFromCalc).

Pure Qt layout and styling; no CAD logic lives here.
"""

import os
import weakref

import help_topics

from PySide6.QtCore import Qt, QPoint, QObject, QEvent, QUrl
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout,
                               QToolButton, QTextBrowser, QLabel,
                               QPushButton)

MINIMAL_QSS = """
QDialog, QWidget#KcInfo { background: #f0f0f0; font-size: 9pt; }
QLabel { color: #202020; }
QLabel[kc="rowlabel"] { background: #e2e2e2; padding: 2px 6px; }
QLineEdit { background: white; border: 1px solid #9a9a9a;
            padding: 1px 4px; }
QLineEdit[awaiting="true"] { background: #fff59d;
                             border: 1px solid #3b8eea; }
QComboBox { padding: 0px 4px; min-height: 18px; }
QPushButton { border: 1px solid #9a9a9a; border-radius: 3px;
              padding: 1px 8px; background: #fafafa; }
QPushButton:hover { background: #ffffff; border: 1px solid #3b8eea; }
QPushButton:disabled { color: #b0b0b0; }
QCheckBox { spacing: 4px; }
QToolButton { border: 1px solid transparent; border-radius: 3px;
              font-size: 14pt; font-weight: bold; padding: 0px 14px; }
QToolButton:hover { border: 1px solid #9a9a9a; background: #fafafa; }
QToolButton:disabled { color: #b0b0b0; }
QToolButton#KcOk { color: #2e9d3a; }
QToolButton#KcCancel { color: #d03030; }
QToolButton#KcHelp { color: #555555; }
QLabel#KcStatus { color: #7a2a00; }
"""


def apply_minimal(dlg):
    """Compact look + small tool-window frame. Call once, after the
    dialog's widgets are built."""
    dlg.setWindowFlag(Qt.WindowType.Tool, True)
    dlg.setStyleSheet(MINIMAL_QSS)
    lay = dlg.layout()
    if lay is not None:
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)


def place_top_left(dlg, main_win, margin=8):
    """Move dlg to the upper-left corner of the 3D viewport."""
    try:
        view = main_win.canvas
        dlg.move(view.mapToGlobal(QPoint(margin, margin)))
    except Exception as e:
        print(f"[dialog_style] place_top_left failed: {e}")


def icon_bar(on_ok, on_cancel, on_help=None):
    """Returns (layout, ok_button, cancel_button, help_button)."""
    row = QHBoxLayout()
    ok = QToolButton()
    ok.setObjectName("KcOk")
    ok.setText("✔")
    ok.setToolTip("Done")
    ok.clicked.connect(on_ok)
    cancel = QToolButton()
    cancel.setObjectName("KcCancel")
    cancel.setText("✖")
    cancel.setToolTip("Cancel")
    cancel.clicked.connect(on_cancel)
    row.addWidget(ok)
    row.addWidget(cancel)
    help_btn = None
    if on_help is not None:
        help_btn = QToolButton()
        help_btn.setObjectName("KcHelp")
        help_btn.setText("?")
        help_btn.setToolTip("Show / hide details")
        help_btn.clicked.connect(on_help)
        row.addWidget(help_btn)
    return row, ok, cancel, help_btn


def row_label(text):
    lab = QLabel(text)
    lab.setProperty("kc", "rowlabel")
    return lab


def set_awaiting(widget, on):
    """Yellow 'waiting for a pick' state (re-polish so QSS re-reads
    the dynamic property)."""
    widget.setProperty("awaiting", "true" if on else "false")
    st = widget.style()
    st.unpolish(widget)
    st.polish(widget)


class _CalcTargetWatcher(QObject):
    """Remembers which numeric field the calculator should fill.
    claim=True: this field becomes the target when it gets keyboard
    focus. claim=False (used on the status-bar line edit): focusing it
    CLEARS the target, so the 2D tools' own line edit keeps working
    exactly as before -- whichever input was focused last wins."""

    def __init__(self, win, edit, claim):
        super().__init__(edit)   # lifetime tied to the field
        self._win = win
        self._claim = claim
        # Keep the Python wrapper of the field ALIVE. A weakref to a
        # wrapper nobody else holds (e.g. a spin box's internal
        # lineEdit(), which no attribute owns) dies the moment the
        # focus handler returns -- the calculator then found no target
        # (Move Face's Distance, Session 179).
        self._edit = edit

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.FocusIn:
            self._win._calc_target = (weakref.ref(self._edit)
                                      if self._claim else None)
        return False   # never swallow the event


def accept_calc_value(win, edit, claim=True):
    """Session 179 (Doug): make `edit` a calculator target. Call once
    per numeric QLineEdit when the dialog is built (a plain QLineEdit:
    a spin box's internal line edit did not work as a target)."""
    edit.installEventFilter(_CalcTargetWatcher(win, edit, claim))


def add_zoom_shortcuts(owner, browser):
    """Ctrl++ (or Ctrl+=), Ctrl+- and Ctrl+0 zoom a QTextBrowser, like a
    web browser. The shortcuts work anywhere in the owner window."""
    from PySide6.QtGui import QKeySequence, QShortcut
    steps = [0]

    def zoom(d):
        if d == 0:
            d = -steps[0]
        elif not -6 <= steps[0] + d <= 14:
            return
        if d > 0:
            browser.zoomIn(d)
        elif d < 0:
            browser.zoomOut(-d)
        steps[0] += d

    for keys, d in (("Ctrl++", 1), ("Ctrl+=", 1), ("Ctrl+-", -1),
                    ("Ctrl+0", 0)):
        sc = QShortcut(QKeySequence(keys), owner)
        sc.setContext(Qt.ShortcutContext.WindowShortcut)
        sc.activated.connect(lambda d=d: zoom(d))


class InfoWindow(QWidget):
    """Floating details window. Owner calls set_html(); the '?' button
    calls toggle(main_win)."""

    def __init__(self, main_win, title="Details"):
        super().__init__(main_win, Qt.WindowType.Tool)
        self.setObjectName("KcInfo")
        self.setWindowTitle(title)
        self.setStyleSheet(MINIMAL_QSS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setOpenLinks(False)
        self.browser.anchorClicked.connect(self._on_link)
        self._topic = None        # (markdown, base dir) of the topic
        self._stack = []          # pages behind a followed link
        self._base = None
        self._cur = None
        self.back_btn = QPushButton("Back")
        self.back_btn.setAutoDefault(False)
        self.back_btn.setVisible(False)
        self.back_btn.clicked.connect(self._go_back)
        bar = QHBoxLayout()
        bar.addWidget(self.back_btn)
        bar.addStretch(1)
        lay.addLayout(bar)
        add_zoom_shortcuts(self, self.browser)
        lay.addWidget(self.browser)
        self.resize(360, 320)
        self._placed = False

    def set_html(self, html):
        self.browser.setHtml(html)

    def _show_page_md(self, md, base):
        """Show Markdown text; base is the folder its relative links and
        images are relative to."""
        self._base = base
        self._cur = (md, base)
        self.browser.document().setBaseUrl(
            QUrl.fromLocalFile(base + os.sep))
        self.browser.setMarkdown(md)
        self.browser.verticalScrollBar().setValue(0)

    def _on_link(self, url):
        """A link in a topic: web links open in the browser; a link to
        another Markdown page (a concept page, say) opens in this
        window, and Back returns."""
        if url.scheme() in ("http", "https", "mailto"):
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(url)
            return
        p = url.toLocalFile() if url.scheme() == "file" else url.path()
        full = os.path.normpath(os.path.join(
            self._base or help_topics.HELP_DIR, p))
        if not (full.lower().endswith(".md") and os.path.exists(full)):
            return
        try:
            with open(full, encoding="utf-8") as fh:
                md = fh.read()
        except OSError as e:
            md = f"# Cannot open the page\n\n{full}\n\n{e}\n"
        if self._cur is None:
            return
        self._stack.append(self._cur)
        self._show_page_md(md, os.path.dirname(full))
        self.back_btn.setVisible(True)

    def _go_back(self):
        if not self._stack:
            return
        md, base = self._stack.pop()
        if not self._stack and self._topic is not None:
            md, base = self._topic     # the topic as it is now
        self._show_page_md(md, base)
        self.back_btn.setVisible(bool(self._stack))

    def hideEvent(self, ev):
        """Closing the window ends a side trip: it reopens on the topic."""
        if self._stack:
            self._stack.clear()
            self.back_btn.setVisible(False)
            if self._topic is not None:
                self._show_page_md(*self._topic)
        super().hideEvent(ev)

    def set_topic(self, topic_id, extra_md=""):
        """Show the help topic docs/help/<topic_id>.md (the single copy
        of that text, also shown by the Help window); extra_md is added
        below it. If a linked page is being read, the topic is kept for
        Back and the page stays put."""
        try:
            topic = next(t for t in help_topics.load_topics()
                         if t.id == topic_id)
            md = topic.body
        except (StopIteration, ValueError) as e:
            md = (f"# Help\n\nThe help topic '{topic_id}' could not be "
                  f"loaded: {e}\n")
        if extra_md:
            md += "\n" + extra_md + "\n"
        self._topic = (md, help_topics.HELP_DIR)
        if not self._stack:
            self._show_page_md(md, help_topics.HELP_DIR)

    def _place(self, main_win):
        """Prefer the space beside the main window; fall back to the
        lower-right corner of the viewport."""
        try:
            avail = main_win.screen().availableGeometry()
            fr = main_win.frameGeometry()
            w, h = self.width(), self.height()
            if avail.right() - fr.right() >= w + 8:
                self.move(fr.right() + 8, fr.top())
            elif fr.left() - avail.left() >= w + 8:
                self.move(fr.left() - w - 8, fr.top())
            else:
                view = main_win.canvas
                br = view.mapToGlobal(QPoint(view.width(), view.height()))
                self.move(br.x() - w - 8, br.y() - h - 8)
        except Exception as e:
            print(f"[dialog_style] info window placement failed: {e}")

    def toggle(self, main_win):
        if self.isVisible():
            self.hide()
            return
        if not self._placed:
            self._place(main_win)
            self._placed = True  # after that the user may drag it
        self.show()
