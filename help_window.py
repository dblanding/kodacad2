"""help_window.py -- the Help window (Qt).

One window that is re-used: a list of topics on the left (built from the
files in docs/help/, see help_topics.py) and the topic's Markdown on the
right. Opened by Help -> Help Topics... and by typing `?` + Enter in the
line edit; in the second case it jumps to the topic of the tool that is
running. Links in a topic that lead to other Markdown files (a concept
page, a tutorial) are shown in the same window; the Back button returns.
"""
import os

from PySide6.QtCore import QEvent, QObject, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QHBoxLayout, QPushButton, QSplitter,
                               QTextBrowser, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

import help_topics as ht

WELCOME = """# KodaCAD Help

Choose a topic on the left.

While a tool is running, type **?** in the line edit and press Enter: this
window opens at that tool's topic.
"""


class HelpWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("KodaCAD Help")
        self.resize(840, 560)
        self._topics = []
        self._history = []      # paths shown before the current page
        self._current = None    # path of the page shown now, or None

        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setMinimumWidth(190)
        self._tree.currentItemChanged.connect(self._on_item)

        self._back = QPushButton("Back")
        self._back.setEnabled(False)
        self._back.clicked.connect(self._go_back)
        bar = QHBoxLayout()
        bar.addWidget(self._back)
        bar.addStretch(1)

        self._text = QTextBrowser()
        self._text.setOpenLinks(False)
        self._text.anchorClicked.connect(self._on_link)
        import dialog_style
        dialog_style.add_zoom_shortcuts(self, self._text)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addLayout(bar)
        rl.addWidget(self._text, 1)

        split = QSplitter()
        split.addWidget(self._tree)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([210, 630])
        lay = QVBoxLayout(self)
        lay.addWidget(split)

    # -- public ---------------------------------------------------------

    def show_for_tool(self, tool_name=None):
        """Open (or raise) the window; select the topic of tool_name if
        there is one. Topics are read again each time, so an edited file
        shows without restarting KodaCAD."""
        error = self._reload()
        topic = ht.topic_for_tool(self._topics, tool_name) \
            if tool_name else None
        self.show()
        self.raise_()
        self.activateWindow()
        if error:
            self._show_text(f"# Help topics could not be read\n\n{error}\n",
                            None)
        elif topic is not None:
            self._select(topic)
        elif tool_name:
            self._show_text(
                WELCOME + f"\nThere is no help topic for **{tool_name}** "
                "yet.\n", None)
        else:
            self._show_text(WELCOME, None)

    # -- internals ------------------------------------------------------

    def _reload(self):
        """Rebuild the list. Returns an error message or None."""
        self._tree.blockSignals(True)
        self._tree.clear()
        self._topics = []
        error = None
        try:
            self._topics = ht.load_topics()
        except ht.HelpFormatError as e:
            error = str(e)
        for group, topics in ht.grouped(self._topics):
            gi = QTreeWidgetItem([group])
            gi.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self._tree.addTopLevelItem(gi)
            for t in topics:
                ti = QTreeWidgetItem([t.title])
                ti.setData(0, Qt.ItemDataRole.UserRole, t.id)
                gi.addChild(ti)
            gi.setExpanded(True)
        self._tree.blockSignals(False)
        return error

    def _select(self, topic):
        for i in range(self._tree.topLevelItemCount()):
            gi = self._tree.topLevelItem(i)
            for j in range(gi.childCount()):
                ti = gi.child(j)
                if ti.data(0, Qt.ItemDataRole.UserRole) == topic.id:
                    self._tree.blockSignals(True)
                    self._tree.setCurrentItem(ti)
                    self._tree.blockSignals(False)
                    self._show_page(topic.path, topic.body)
                    return

    def _on_item(self, item, _previous):
        if item is None:
            return
        tid = item.data(0, Qt.ItemDataRole.UserRole)
        for t in self._topics:
            if t.id == tid:
                self._show_page(t.path, t.body)
                return

    def _show_page(self, path, text=None, push=True):
        """Show a Markdown file. text overrides reading it (a topic has
        its help block removed)."""
        if text is None:
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except OSError as e:
                text = f"# Cannot open the page\n\n{path}\n\n{e}\n"
        if push and self._current and self._current != path:
            self._history.append(self._current)
        self._show_text(text, path)
        self._back.setEnabled(bool(self._history))

    def _show_text(self, text, path):
        base = os.path.dirname(path) if path else ht.HELP_DIR
        self._current = path
        doc = self._text.document()
        doc.setBaseUrl(QUrl.fromLocalFile(base + os.sep))
        self._text.setSearchPaths([base])
        self._text.setMarkdown(text)
        self._text.verticalScrollBar().setValue(0)
        if path is None:
            self._tree.blockSignals(True)
            self._tree.setCurrentItem(None)
            self._tree.blockSignals(False)
            self._history.clear()
            self._back.setEnabled(False)

    def show_path(self, path, back_to=None):
        """Open (or raise) the window on one Markdown file, e.g. a concept
        page linked from a topic shown in a dialog's '?' window."""
        self._reload()
        self.show()
        self.raise_()
        self.activateWindow()
        self._history.clear()
        self._current = back_to   # _show_page pushes it, so Back works
        self._tree.blockSignals(True)
        self._tree.setCurrentItem(None)
        self._tree.blockSignals(False)
        self._show_page(path)

    def _on_link(self, url):
        if url.scheme() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)
            return
        if url.isRelative() or url.scheme() == "file":
            base = os.path.dirname(self._current) if self._current \
                else ht.HELP_DIR
            p = url.toLocalFile() if url.scheme() == "file" else url.path()
            full = os.path.normpath(os.path.join(base, p))
            if full.lower().endswith(".md") and os.path.exists(full):
                self._tree.blockSignals(True)
                self._tree.setCurrentItem(None)
                self._tree.blockSignals(False)
                self._show_page(full)

    def _go_back(self):
        if self._history:
            self._show_page(self._history.pop(), push=False)
            self._back.setEnabled(bool(self._history))


class HelpClickFilter(QObject):
    """What's This? mode: when the user clicks a toolbar button, Qt sends the
    button a QEvent.WhatsThis. Open the Help window at that tool's topic
    instead of Qt's small bubble. The button carries the tool's name in its
    "helpTool" property."""

    def __init__(self, main_window):
        super().__init__(main_window)
        self._win = main_window

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.WhatsThis:
            tool = obj.property("helpTool")
            if tool:
                ev.accept()
                self._win.showHelp(str(tool))
                return True
        return False
