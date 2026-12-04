"""Offline checks for help_topics.py (no Qt, no OCP).
Run:  python3 test_help_topics.py"""
import os
import tempfile

import help_topics as H


def write(d, name, text):
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        f.write(text)


def topic(title, group, tools):
    block = f"<!-- help\ngroup: {group}\n"
    if tools:
        block += f"tool: {tools}\n"
    return f"# {title}\n\nBody text.\n\n{block}-->\n"


def raises(fn):
    try:
        fn()
    except H.HelpFormatError:
        return True
    return False


with tempfile.TemporaryDirectory() as d:
    write(d, "slot.md", topic("Slot", "2D geometry", "slot"))
    write(d, "fillet.md", topic("2D Fillet", "2D geometry", "fillet2d"))
    write(d, "array.md", topic("Create Array", "Arrays", "arrays, arrayC"))
    write(d, "odd.md", topic("Odd one", "Zeta group", ""))
    write(d, "README.md", "# Not a topic\n")
    write(d, "notes.txt", "ignored")
    ts = H.load_topics(d)
    assert [t.id for t in ts] == ["fillet", "slot", "array", "odd"], ts
    # order: beats the title
    write(d, "slot.md", topic("Slot", "2D geometry", "slot").replace(
        "group: 2D geometry", "group: 2D geometry\norder: 1"))
    ts = H.load_topics(d)
    assert [t.id for t in ts][:2] == ["slot", "fillet"], ts
    write(d, "slot.md", topic("Slot", "2D geometry", "slot"))
    ts = H.load_topics(d)
    assert H.topic_for_tool(ts, "arrayC").id == "array"
    assert H.topic_for_tool(ts, "nope") is None
    assert ts[0].title == "2D Fillet" and ts[0].group == "2D geometry"
    assert "<!--" not in ts[0].body and ts[0].body.startswith("# 2D Fillet")
    assert [g for g, _ in H.grouped(ts)] == ["2D geometry", "Arrays",
                                             "Zeta group"]
    # errors
    write(d, "bad1.md", "# No block\n")
    assert raises(lambda: H.load_topics(d))
    os.remove(os.path.join(d, "bad1.md"))
    write(d, "bad2.md", "<!-- help\ntool: x\n-->\n# T\n")
    assert raises(lambda: H.load_topics(d))          # no group
    write(d, "bad2.md", "<!-- help\ngroup: g\n-->\nno title\n")
    assert raises(lambda: H.load_topics(d))          # no title
    write(d, "bad2.md", "# T\n<!-- help\ngroup: g\ncolour: red\n-->\n")
    assert raises(lambda: H.load_topics(d))          # unknown field
    write(d, "bad2.md", "# T\n<!-- help\ngroup: g\norder: x\n-->\n")
    assert raises(lambda: H.load_topics(d))          # order not a number
    write(d, "bad2.md", topic("Dup", "g", "slot"))
    assert raises(lambda: H.load_topics(d))          # tool claimed twice
    os.remove(os.path.join(d, "bad2.md"))
    assert len(H.load_topics(d)) == 4
assert H.load_topics("/no/such/folder") == []
assert ts[1].summary == "Body text.", ts[1].summary

assert H.tool_name_of_callback(None) is None
class T:
    def translateC(self): pass
assert H.tool_name_of_callback(T().translateC) == "translate"
assert H.tool_name_of_callback(len) == "len"

# the real topics in docs/help/ must all load
real = H.load_topics()
assert H.topic_for_tool(real, "translate") is not None
assert H.topic_for_tool(real, "rotate") is not None
print(f"help_topics tests passed ({len(real)} real topics)")
