"""help_topics.py -- the short "how to use this tool" topics (plain Python).

No Qt or OCP here, so it can be checked offline (test_help_topics.py) and by
tools/check_docs.py. The Qt window that shows the topics is help_window.py.

A topic is one Markdown file in docs/help/. The file is the ONLY place its
text lives (single point of truth): the Help window, the `?` typed into the
line edit and, later, the What's This? mode all read it from there.

File format:

    # Translate                      <- the title: first '# ' heading
    ...Markdown...
    <!-- help
    group: 2D editing                <- which group of the topic list
    order: 9                         <- optional: place within the group
    tool: translate                  <- name(s) of the tool(s) it explains:
    -->                                 a callback translateC -> 'translate'

`tool:` may list several names separated by commas (a toolbar button's name
is its handler's name, e.g. `line`, `fillet2d`). Within a group topics are
ordered by `order:` (a number; default 999), then by title. docs/help/README.md
describes the house style; it is not itself a topic.
"""
import os
import re

HELP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "docs", "help")

# Groups are listed in this order; any other group follows alphabetically.
GROUP_ORDER = ["General", "File", "Edit", "Workplanes",
               "2D construction", "2D geometry", "2D editing", "3D tools",
               "Position", "Model tree", "Arrays", "Views", "Utility"]

_BLOCK = re.compile(r"<!--\s*help\b(.*?)-->", re.S)
_TITLE = re.compile(r"^#\s+(.+?)\s*#*\s*$", re.M)


class HelpFormatError(ValueError):
    pass


class Topic:
    def __init__(self, topic_id, title, group, tools, path, body, order=999):
        self.id = topic_id          # the file name without .md
        self.title = title
        self.group = group
        self.tools = tuple(tools)
        self.path = path
        self.body = body            # Markdown without the help block
        self.order = order

    @property
    def summary(self):
        """The first paragraph after the title, as plain one-line text."""
        para, started = [], False
        for line in self.body.splitlines()[1:]:
            if line.strip():
                para.append(line.strip())
                started = True
            elif started:
                break
        return " ".join(para).replace("**", "").replace("`", "")

    def __repr__(self):
        return f"Topic({self.id!r}, {self.group!r})"


def parse_topic(path):
    """Read one topic file. Raises HelpFormatError with a clear message."""
    name = os.path.basename(path)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = _BLOCK.search(text)
    if not m:
        raise HelpFormatError(f"{name}: no '<!-- help ... -->' block")
    fields = {}
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" not in line:
            raise HelpFormatError(f"{name}: bad line in help block: {line!r}")
        k, v = line.split(":", 1)
        fields[k.strip().lower()] = v.strip()
    unknown = set(fields) - {"group", "tool", "order"}
    if unknown:
        raise HelpFormatError(f"{name}: unknown field(s) {sorted(unknown)}")
    if not fields.get("group"):
        raise HelpFormatError(f"{name}: the help block needs 'group:'")
    body = (text[:m.start()] + text[m.end():]).strip() + "\n"
    t = _TITLE.search(body)
    if not t:
        raise HelpFormatError(f"{name}: no '# Title' heading")
    tools = [x.strip() for x in fields.get("tool", "").split(",")
             if x.strip()]
    try:
        order = int(fields.get("order", 999))
    except ValueError:
        raise HelpFormatError(f"{name}: 'order:' must be a whole number")
    return Topic(os.path.splitext(name)[0], t.group(1), fields["group"],
                 tools, path, body, order)


def _group_key(group):
    try:
        return (GROUP_ORDER.index(group), "")
    except ValueError:
        return (len(GROUP_ORDER), group.lower())


def load_topics(help_dir=None):
    """All topics, in list order (group, then title). Raises
    HelpFormatError for a bad file or a tool named by two topics."""
    help_dir = help_dir or HELP_DIR
    topics = []
    if os.path.isdir(help_dir):
        for fn in sorted(os.listdir(help_dir)):
            if fn.endswith(".md") and fn.lower() != "readme.md":
                topics.append(parse_topic(os.path.join(help_dir, fn)))
    seen = {}
    for t in topics:
        for tool in t.tools:
            if tool in seen:
                raise HelpFormatError(
                    f"tool {tool!r} is claimed by both {seen[tool]!r} and "
                    f"{t.id!r}")
            seen[tool] = t.id
    topics.sort(key=lambda t: (_group_key(t.group), t.order,
                               t.title.lower()))
    return topics


def topic_for_tool(topics, tool_name):
    """The topic that explains tool_name, or None."""
    for t in topics:
        if tool_name in t.tools:
            return t
    return None


def tool_name_of_callback(cb):
    """'translateC' -> 'translate' (the name the 'Current Operation' label
    already shows). None if cb is None or has no usable name."""
    name = getattr(cb, "__name__", None)
    if not isinstance(name, str) or not name:
        return None
    return name[:-1] if name.endswith("C") else name


def grouped(topics):
    """[(group, [topics])] in list order."""
    out = []
    for t in topics:
        if out and out[-1][0] == t.group:
            out[-1][1].append(t)
        else:
            out.append((t.group, [t]))
    return out
