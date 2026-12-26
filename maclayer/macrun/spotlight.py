"""Spotlight: MDQuery with its query language, NSMetadataQuery with predicates, and what is known of a file (MDItem, NSMetadataItem).
There is no index: the apps and the user's folder are looked through when a program asks."""

from __future__ import annotations

import os
import re
import time
from typing import Callable, Dict, List, Optional, Tuple

from . import applications
from .foundation import from_python, new_array, new_string, post_notification, py_str
from .foundation_collections import _items
from .libsystem import guest_path_str, libc
from .objc import Runtime, host_class, method

for _name in ("NSMetadataQuery", "NSMetadataItem", "MDQuery", "MDItem"):
    host_class(_name, "NSObject")

MOST, LONGEST = 50000, 5.0                                 # files looked at, seconds, for one query
NOT_FOUND = 0x7FFFFFFFFFFFFFFF
AWAY = {"Library", "AppData", "node_modules", "$Recycle.Bin"}               # (Spotlight does not show what is in them either)
PACKAGES = (".app", ".bundle", ".framework", ".plugin", ".rtfd", ".prefPane", ".photoslibrary", ".xcodeproj")


# ======================================================================= what is known of a file
class File:
    """A file or folder: its path as a program sees it, and here."""

    def __init__(self, guest: str, host: str):
        self.guest, self.host = guest, host
        self.name = guest.rstrip("/").rsplit("/", 1)[-1] or "/"
        self._kept: Dict[str, object] = {}

    def attribute(self, R: Runtime, name: str):
        if name.startswith("NSMetadataItem") and name.endswith("Key"):
            name = "kMDItem" + name[14:-3]
        if name not in self._kept:
            get = ATTRIBUTES.get(name)
            try:
                self._kept[name] = get(R, self) if get else None
            except (OSError, ValueError):
                self._kept[name] = None
        return self._kept[name]

    def stat(self) -> os.stat_result:
        return os.stat(self.host)

    def is_app(self) -> bool:
        return self.name.endswith(".app") and os.path.isdir(self.host)


class Moment(float):
    """Seconds since 1970, that programs see as a date."""


def _type(R: Runtime, f: File) -> str:
    from .uniform_types import for_extension

    ext = os.path.splitext(f.name)[1][1:]
    if f.is_app():
        return "com.apple.application-bundle"
    if os.path.isdir(f.host) and not f.name.endswith(PACKAGES):
        return "public.folder"
    return for_extension(R, ext) if ext else "public.data"


def _type_tree(R: Runtime, f: File) -> List[str]:
    from .uniform_types import TYPES

    out, todo = [], [str(f.attribute(R, "kMDItemContentType"))]
    while todo:
        t = todo.pop(0)
        if t not in out:
            out.append(t)
            todo += TYPES.get(t, ((),))[0]
    return out


def _kind(R: Runtime, f: File) -> str:
    from .launch_services import kind_string

    return kind_string(f.name, os.path.isdir(f.host))


def _shown_name(R: Runtime, f: File) -> str:
    return f.name[:-4] if f.name.endswith(".app") else f.name


def _size(R: Runtime, f: File) -> Optional[int]:
    return None if os.path.isdir(f.host) else f.stat().st_size


def _app(key: str) -> Callable:
    return lambda R, f: applications.information(f.host).get(key) if f.is_app() else None


def _side(at: int) -> Callable:
    def get(R: Runtime, f: File):
        if "public.image" not in f.attribute(R, "kMDItemContentTypeTree"):
            return None
        from PIL import Image

        with Image.open(f.host) as im:
            return im.size[at]
    return get


def _time(key: str) -> Callable:
    return lambda R, f: Moment(getattr(f.stat(), key))


ATTRIBUTES: Dict[str, Callable] = {
    "kMDItemPath": lambda R, f: f.guest, "kMDItemFSName": lambda R, f: f.name, "kMDItemDisplayName": _shown_name,
    "kMDItemContentType": _type, "kMDItemContentTypeTree": _type_tree, "kMDItemKind": _kind,
    "kMDItemFSSize": _size, "kMDItemLogicalSize": _size, "kMDItemPhysicalSize": _size,
    "kMDItemFSCreationDate": _time("st_ctime"), "kMDItemContentCreationDate": _time("st_ctime"), "kMDItemDateAdded": _time("st_ctime"),
    "kMDItemFSContentChangeDate": _time("st_mtime"), "kMDItemContentModificationDate": _time("st_mtime"),
    "kMDItemAttributeChangeDate": _time("st_mtime"), "kMDItemLastUsedDate": _time("st_atime"),
    "kMDItemCFBundleIdentifier": _app("CFBundleIdentifier"), "kMDItemVersion": _app("CFBundleShortVersionString"),
    "kMDItemCopyright": _app("NSHumanReadableCopyright"), "kMDItemAppStoreCategoryType": _app("LSApplicationCategoryType"),
    "kMDItemPixelWidth": _side(0), "kMDItemPixelHeight": _side(1),
    "kMDItemFSInvisible": lambda R, f: int(f.name.startswith(".")),
    "kMDItemURL": lambda R, f: "file://" + f.guest,
}


def as_object(R: Runtime, value) -> int:
    from .foundation_time import new_date

    return new_date(R, value) if isinstance(value, Moment) else from_python(R, value)


# ======================================================================= the query language
_TOKEN = re.compile(r"""\s*(&&|\|\||==|!=|<=|>=|[()=<>!,]|"(?:\\.|[^"\\])*"[a-zA-Z]*|'(?:\\.|[^'\\])*'[a-zA-Z]*|\$time(?:\.\w+)?(?:\([^)]*\))?|[^\s()=<>!,&|"']+)""")


class QueryError(ValueError):
    pass


def _tokens(text: str) -> List[str]:
    out, at = [], 0
    text = text.strip()
    while at < len(text):
        m = _TOKEN.match(text, at)
        if not m:
            raise QueryError(text[at:])
        out.append(m[1])
        at = m.end()
    return out


_UNITS = {"now": 1.0, "today": 86400.0, "yesterday": 86400.0, "this_week": 7 * 86400.0, "this_month": 30 * 86400.0, "this_year": 365 * 86400.0}


def _moment(token: str) -> float:
    """$time.today(-3): a time, in seconds since 1970."""
    m = re.match(r"\$time(?:\.(\w+))?(?:\(([^)]*)\))?", token)
    unit, given = m[1] or "now", (m[2] or "0").strip()
    if unit == "iso":
        import datetime

        return datetime.datetime.fromisoformat(given.replace("Z", "+00:00")).timestamp()
    count, now = float(given or 0), time.time()
    if unit != "now":
        t = time.localtime(now)
        now = time.mktime((t.tm_year, 1 if unit == "this_year" else t.tm_mon, 1 if unit in ("this_month", "this_year") else t.tm_mday, 0, 0, 0, 0, 0, -1))
        count -= unit == "yesterday"
    return now + count * _UNITS.get(unit, 1.0)


def _pattern(text: str, how: str):
    """What a string with * in it matches, c: whatever the case, d: whatever the accents, w: from the beginning of a word."""
    words = ".*".join(re.escape(p) for p in _plain(text, how).split("*"))
    if "w" in how:
        return re.compile(r"(?:.*[\W_])?" + words + r"(?:[\W_].*)?", re.S)
    return re.compile(words, re.S)


def _plain(text: str, how: str) -> str:
    if "d" in how:
        import unicodedata

        text = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    if "w" in how:                                        # (a capital in the middle begins a word)
        text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    return text.casefold() if "c" in how else text


Test = Callable[[Runtime, File], bool]


def _comparison(name: str, op: str, token: str) -> Test:
    if token[:1] in "\"'":
        end = token.rindex(token[0])
        text, how = re.sub(r"\\(.)", r"\1", token[1:end]), token[end + 1:]
    else:
        text, how = token, ""
    number: Optional[float] = None
    try:
        number = _moment(token) if token.startswith("$time") else float(text)
    except ValueError:
        pass
    wanted = _pattern(text, how)

    def one(value) -> bool:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if number is None:
                return text == "*"
            return {"=": value == number, "<": value < number, ">": value > number, "<=": value <= number, ">=": value >= number}[op]
        if op == "=":
            return wanted.fullmatch(_plain(str(value), how)) is not None
        return {"<": str(value) < text, ">": str(value) > text, "<=": str(value) <= text, ">=": str(value) >= text}[op]

    names = ["kMDItemDisplayName", "kMDItemFSName"] if name in ("*", "**") else [name]

    def test(R: Runtime, f: File) -> bool:
        for n in names:
            value = f.attribute(R, n)
            if value is not None and any(one(v) for v in (value if isinstance(value, list) else [value])):
                return True
        return False
    return test


def parse(text: str) -> Test:
    """A query as a function that says whether a file is meant."""
    tokens, at = _tokens(text), 0

    def peek() -> str:
        return tokens[at] if at < len(tokens) else ""

    def take(want: str = "") -> str:
        nonlocal at
        t = peek()
        if not t or want and t != want:
            raise QueryError(text)
        at += 1
        return t

    def either() -> Test:
        tests = [both()]
        while peek() == "||":
            take()
            tests.append(both())
        return tests[0] if len(tests) == 1 else lambda R, f: any(t(R, f) for t in tests)

    def both() -> Test:
        tests = [single()]
        while peek() == "&&":
            take()
            tests.append(single())
        return tests[0] if len(tests) == 1 else lambda R, f: all(t(R, f) for t in tests)

    def single() -> Test:
        if peek() == "!":
            take()
            inner = single()
            return lambda R, f: not inner(R, f)
        if peek() == "(":
            take()
            inner = either()
            take(")")
            return inner
        name = take()
        if name == "InRange":
            take("(")
            name = take()
            take(",")
            low = _comparison(name, ">=", take())
            take(",")
            high = _comparison(name, "<=", take())
            take(")")
            return lambda R, f: low(R, f) and high(R, f)
        op = take()
        value = take()
        if op == "!=":
            same = _comparison(name, "=", value)
            return lambda R, f: not same(R, f)
        if op not in ("=", "==", "<", ">", "<=", ">="):
            raise QueryError(text)
        return _comparison(name, op[0] if op == "==" else op, value)

    whole = either()
    if at != len(tokens):
        raise QueryError(text)
    return whole


# ======================================================================= looking through folders
def places(R: Runtime, scopes: List[str]) -> List[str]:
    """The folders that scopes mean, as a program sees them."""
    home = R.m.env.get("HOME", "/Users/user")
    out = []
    for s in scopes or ["Computer"]:
        s = s[7:] if s.startswith("file://") else s
        if s.startswith("/"):
            out.append(s.rstrip("/") or "/")
        elif s.startswith("~"):
            out.append(home + s[1:].rstrip("/"))
        elif "Computer" in s:
            out += [applications.FOLDER, home]
        elif "Home" in s:
            out.append(home)
    return [p for i, p in enumerate(out) if not any(p == q or p.startswith(q + "/") for q in out[:i])]


def files(m, folders: List[str]):
    """Everything in these folders, those nearest first; of a package only itself."""
    from collections import deque

    began, count = time.monotonic(), 0
    todo = deque((p, m.map_path(p), True) for p in folders)
    if any(p == "/" for p in folders):                     # (the whole computer is too much)
        todo = deque((p, m.map_path(p), True) for p in (applications.FOLDER, m.env.get("HOME", "/Users/user")))
    while todo:
        guest, host, _first = todo.popleft()
        try:
            names = sorted(applications.listdir(m, host))
        except OSError:
            continue
        for n in names:
            if n.startswith("."):
                continue
            full = applications.child(m, host, n)
            f = File(guest.rstrip("/") + "/" + n, full)
            count += 1
            if count > MOST or time.monotonic() - began > LONGEST:
                return
            yield f
            if os.path.isdir(full) and not os.path.islink(full) and n not in AWAY and not n.endswith(PACKAGES):
                todo.append((f.guest, full, False))


def _search(R: Runtime, folders: List[str], test: Optional[Test], most: int, done: Callable[[List[File]], None]) -> None:
    """Look while the program goes on, then done(what was found) from its run loop."""
    import threading

    from .appkit import app_state
    from .dispatch import later

    def look() -> List[File]:
        found = []
        for f in files(R.m, folders):
            if test is None or test(R, f):
                found.append(f)
                if most and len(found) >= most:
                    break
        return found
    b = app_state(R).backend
    if b is None or not b.waits():
        found = look()
        return later(R, 0.0, lambda: done(found))
    from . import uniform_types

    uniform_types.for_extension(R, "txt")                  # (reads what the program declares: here, not in the thread)
    result: list = []

    def work():
        try:
            result.append(look())
        except Exception:  # noqa: BLE001 - nothing is found then
            result.append([])
    threading.Thread(target=work, daemon=True).start()

    def wait():
        if result:
            done(result[0])
        else:
            b.after(0.02, wait)
    b.after(0.0, wait)


# ======================================================================= MDItem, NSMetadataItem
def new_item(R: Runtime, f: File, cls: str = "MDItem") -> int:
    obj = R.alloc(R.host(cls))
    R.state[obj] = f
    return obj


def _file(R: Runtime, obj: int) -> Optional[File]:
    f = R.state.get(obj)
    return f if isinstance(f, File) else None


def _item_at(R: Runtime, path: str, cls: str) -> int:
    host = R.m.map_path(path)
    return new_item(R, File(path.rstrip("/") or "/", host), cls) if path and os.path.exists(host) else 0


@libc("MDItemCreate", "MDItemCreateWithURL")
def _item_create(L):
    from .foundation_extras import url_path

    R, given = L.m.objc, L.arg(1)
    L.ret(_item_at(R, "" if not given else url_path(R, given) if L.stub_kind.endswith("URL") else py_str(R, given), "MDItem"))


@libc("MDItemsCreateWithURLs")
def _items_create(L):
    from .foundation_extras import url_path

    R = L.m.objc
    made = [_item_at(R, url_path(R, u), "MDItem") for u in _items(R, L.arg(1))] if L.arg(1) else []
    L.ret(new_array(R, [i or R.send(R.host("NSNull").addr, "null") for i in made]))


@libc("MDItemCopyAttribute")
def _item_attribute(L):
    R = L.m.objc
    f = _file(R, L.arg(0))
    L.ret(as_object(R, f.attribute(R, py_str(R, L.arg(1)))) if f and L.arg(1) else 0)


def _all_attributes(R: Runtime, f: File, names: List[str]) -> int:
    from .foundation_collections import new_dictionary

    known = [(n, f.attribute(R, n)) for n in names]
    return new_dictionary(R, [(new_string(R, n), as_object(R, v)) for n, v in known if v is not None])


@libc("MDItemCopyAttributes")
def _item_attributes(L):
    R = L.m.objc
    f = _file(R, L.arg(0))
    L.ret(_all_attributes(R, f, [py_str(R, n) for n in _items(R, L.arg(1))]) if f and L.arg(1) else 0)


@libc("MDItemCopyAttributeNames")
def _item_names(L):
    R = L.m.objc
    f = _file(R, L.arg(0))
    L.ret(new_array(R, [new_string(R, n) for n in ATTRIBUTES if f.attribute(R, n) is not None]) if f else 0)


@method("NSMetadataItem", "initWithURL:")
def _nsitem_init(R, obj, sel):
    from .foundation_extras import url_path

    path = url_path(R, R.x(2)) if R.x(2) else ""
    host = R.m.map_path(path)
    if not path or not os.path.exists(host):
        return R.ret(0)
    R.state[obj] = File(path, host)
    R.ret(obj)


@method("NSMetadataItem", "valueForAttribute:", "valueForKey:", "valueForUndefinedKey:")
def _nsitem_value(R, obj, sel):
    f = _file(R, obj)
    R.ret(as_object(R, f.attribute(R, py_str(R, R.x(2)))) if f and R.x(2) else 0)


@method("NSMetadataItem", "valuesForAttributes:")
def _nsitem_values(R, obj, sel):
    f = _file(R, obj)
    R.ret(_all_attributes(R, f, [py_str(R, n) for n in _items(R, R.x(2))]) if f and R.x(2) else 0)


@method("NSMetadataItem", "attributes")
def _nsitem_attributes(R, obj, sel):
    f = _file(R, obj)
    R.ret(new_array(R, [new_string(R, n) for n in ATTRIBUTES if f.attribute(R, n) is not None] if f else []))


# ======================================================================= MDQuery
class Query:
    def __init__(self, text: str, test: Test):
        self.text, self.test = text, test
        self.scopes: List[str] = []
        self.most = 0
        self.found: List[int] = []
        self.done = self.stopped = False
        self.within: Optional[List[int]] = None            # (a query about what another found)
        self.order: List[str] = []


def _query(L, i: int = 0) -> Optional[Query]:
    q = L.m.objc.state.get(L.arg(i))
    return q if isinstance(q, Query) else None


@libc("MDQueryCreate", "MDQueryCreateSubset", "MDQueryCreateForItems")
def _query_create(L):
    # (allocator, text, attributes whose values to list, attributes to sort by); a subset's comes after the query it is of
    R, sub = L.m.objc, L.stub_kind == "MDQueryCreateSubset"
    text = L.arg(2 if sub else 1)
    try:
        q = Query(py_str(R, text), parse(py_str(R, text))) if text else None
    except QueryError:
        q = None
    if q is None:
        return L.ret(0)
    order = L.arg(4 if sub else 3)
    q.order = [py_str(R, n) for n in _items(R, order)] if order else []
    if sub:
        q.within = list(getattr(_query(L, 1), "found", []))
    elif L.stub_kind.endswith("Items") and L.arg(4):
        q.within = _items(R, L.arg(4))
    obj = R.alloc(R.host("MDQuery"))
    R.state[obj] = q
    L.ret(obj)


@libc("MDQueryCopyQueryString")
def _query_text(L):
    q = _query(L)
    L.ret(new_string(L.m.objc, q.text) if q else 0)


@libc("MDQuerySetSearchScope")
def _query_scope(L):
    from .foundation_extras import url_path

    R, q = L.m.objc, _query(L)
    if q and L.arg(1):
        q.scopes = [url_path(R, s) if R.is_kind(s, "NSURL") else py_str(R, s) for s in _items(R, L.arg(1))]


@libc("MDQuerySetMaxCount")
def _query_most(L):
    q = _query(L)
    if q:
        q.most = L.arg(1)


@libc("MDQuerySetSortOrder")
def _query_order(L):
    q = _query(L)
    if q:
        q.order = [py_str(L.m.objc, n) for n in _items(L.m.objc, L.arg(1))] if L.arg(1) else []
    L.ret(int(q is not None))


@libc("MDQuerySetDispatchQueue", "MDQueryDisableUpdates", "MDQueryEnableUpdates", "MDQuerySetBatchingParameters", "MDQuerySetCreateResultFunction",
      "MDQuerySetCreateValueFunction", "MDQuerySetSortComparator", "MDQuerySetSortComparatorBlock", "MDQuerySetSortOptionFlagsForAttribute")
def _query_nothing(L):
    L.ret(0)


def _sorted(R: Runtime, found: List[File], order: List[str]) -> List[File]:
    for name in reversed(order):
        def key(f: File, name=name):
            v = f.attribute(R, name)
            return (v is None, isinstance(v, str), v if isinstance(v, (int, float)) else 0, str(v).casefold())
        found = sorted(found, key=key)
    return found


@libc("MDQueryExecute")
def _query_execute(L):
    R, obj, q = L.m.objc, L.arg(0), _query(L)
    if q is None:
        return L.ret(0)

    def over(found: List[File]) -> None:
        if q.stopped:
            return
        q.found = [new_item(R, f) for f in _sorted(R, found, q.order)]
        q.done = True
        post_notification(R, "kMDQueryDidFinishNotification", obj)
    if q.within is not None:
        found = [f for f in (_file(R, i) for i in q.within) if f and q.test(R, f)]
    elif L.arg(1) & 1:                                     # kMDQuerySynchronous
        found = [f for f in files(R.m, places(R, q.scopes)) if q.test(R, f)][:q.most or None]
    else:
        R.send(obj, "retain")
        _search(R, places(R, q.scopes), q.test, q.most, over)
        return L.ret(1)
    over(found)
    L.ret(1)


@libc("MDQueryStop")
def _query_stop(L):
    q = _query(L)
    if q:
        q.stopped = True


@libc("MDQueryIsGatheringComplete")
def _query_complete(L):
    q = _query(L)
    L.ret(int(bool(q and q.done)))


@libc("MDQueryGetResultCount")
def _query_count(L):
    q = _query(L)
    L.ret(len(q.found) if q else 0)


@libc("MDQueryGetResultAtIndex")
def _query_result(L):
    q = _query(L)
    L.ret(q.found[L.arg(1)] if q and L.arg(1) < len(q.found) else 0)


@libc("MDQueryGetIndexOfResult")
def _query_index(L):
    q = _query(L)
    L.ret(q.found.index(L.arg(1)) if q and L.arg(1) in q.found else 0xFFFFFFFFFFFFFFFF)


@libc("MDQueryGetAttributeValueOfResultAtIndex")
def _query_value(L):
    R, q = L.m.objc, _query(L)
    f = _file(R, q.found[L.arg(2)]) if q and L.arg(2) < len(q.found) else None
    L.ret(as_object(R, f.attribute(R, py_str(R, L.arg(1)))) if f and L.arg(1) else 0)


@libc("MDQueryCopyValuesOfAttribute")
def _query_values(L):
    R, q = L.m.objc, _query(L)
    seen = []
    for f in (_file(R, i) for i in q.found) if q and L.arg(1) else ():
        v = f.attribute(R, py_str(R, L.arg(1)))
        seen += [x for x in (v if isinstance(v, list) else [v]) if x is not None and x not in seen]
    L.ret(new_array(R, [as_object(R, v) for v in seen]))


# ======================================================================= NSMetadataQuery
def _state(R: Runtime, obj: int) -> dict:
    st = R.state.get(obj)
    if not isinstance(st, dict):
        st = R.state[obj] = {}
    return st


@method("NSMetadataQuery", "setPredicate:", "setSearchScopes:", "setSortDescriptors:", "setValueListAttributes:", "setGroupingAttributes:",
        "setSearchItems:", "setDelegate:", "setOperationQueue:", "setNotificationBatchingInterval:")
def _ns_set(R, obj, sel):
    if sel != "setNotificationBatchingInterval:":
        _state(R, obj)[sel] = R.send(R.x(2), "retain") if R.x(2) and sel != "setDelegate:" else R.x(2)


@method("NSMetadataQuery", "predicate", "searchScopes", "sortDescriptors", "valueListAttributes", "groupingAttributes", "searchItems",
        "delegate", "operationQueue")
def _ns_get(R, obj, sel):
    R.ret(_state(R, obj).get(f"set{sel[0].upper()}{sel[1:]}:", 0))


@method("NSMetadataQuery", "startQuery")
def _ns_start(R, obj, sel):
    from .foundation_extras import url_path

    st = _state(R, obj)
    if st.get("started") and not st.get("stopped") or not st.get("setPredicate:"):
        return R.ret(0)
    st.update(started=True, stopped=False, done=False, found=0)
    scopes = [url_path(R, s) if R.is_kind(s, "NSURL") else py_str(R, s) for s in _items(R, st["setSearchScopes:"])] if st.get("setSearchScopes:") else []
    R.send(obj, "retain")

    def gathered(seen: List[File]) -> None:
        if st.get("stopped"):
            return
        post_notification(R, "NSMetadataQueryDidStartGatheringNotification", obj)
        found = []
        for f in seen:
            item = new_item(R, f, "NSMetadataItem")
            if R.send(st["setPredicate:"], "evaluateWithObject:", item) & 0xFF:
                found.append(item)
        found = new_array(R, found)
        if st.get("setSortDescriptors:"):
            found = R.send(found, "sortedArrayUsingDescriptors:", st["setSortDescriptors:"])
        st["found"], st["done"] = R.send(found, "retain"), True
        post_notification(R, "NSMetadataQueryDidFinishGatheringNotification", obj)
        R.send(obj, "release")
    # (iCloud's documents: there are none)
    _search(R, [] if any("Ubiquitous" in s for s in scopes) else places(R, scopes), None, 0, gathered)
    R.ret(1)


@method("NSMetadataQuery", "stopQuery", "enableUpdates", "disableUpdates")
def _ns_stop(R, obj, sel):
    if sel == "stopQuery":
        _state(R, obj)["stopped"] = True


def _found(R: Runtime, obj: int) -> List[int]:
    found = _state(R, obj).get("found")
    return _items(R, found) if found else []


@method("NSMetadataQuery", "isStarted", "isStopped", "isGathering", "resultCount")
def _ns_flag(R, obj, sel):
    st = _state(R, obj)
    R.ret({"isStarted": int(bool(st.get("started"))), "isStopped": int(bool(st.get("stopped"))), "resultCount": len(_found(R, obj)),
           "isGathering": int(bool(st.get("started") and not st.get("done")))}[sel])


@method("NSMetadataQuery", "results")
def _ns_results(R, obj, sel):
    R.ret(_state(R, obj).get("found") or new_array(R, []))


@method("NSMetadataQuery", "groupedResults")
def _ns_groups(R, obj, sel):
    R.ret(new_array(R, []))


@method("NSMetadataQuery", "resultAtIndex:")
def _ns_result(R, obj, sel):
    found = _found(R, obj)
    R.ret(found[R.x(2)] if R.x(2) < len(found) else 0)


@method("NSMetadataQuery", "indexOfResult:")
def _ns_index(R, obj, sel):
    found = _found(R, obj)
    R.ret(found.index(R.x(2)) if R.x(2) in found else NOT_FOUND)


@method("NSMetadataQuery", "valueOfAttribute:forResultAtIndex:")
def _ns_value(R, obj, sel):
    found = _found(R, obj)
    f = _file(R, found[R.x(3)]) if R.x(3) < len(found) else None
    R.ret(as_object(R, f.attribute(R, py_str(R, R.x(2)))) if f and R.x(2) else 0)


@method("NSMetadataQuery", "enumerateResultsUsingBlock:")
def _ns_each(R, obj, sel):
    from .foundation_collections import _stop_cell, _stopped
    from .objc import call_block

    block, stop = R.x(2), _stop_cell(R)
    for i, item in enumerate(_found(R, obj)):
        call_block(R, block, item, i, stop)
        if _stopped(R, stop):
            break
