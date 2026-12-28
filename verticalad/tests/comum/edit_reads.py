"""Which fields of edit.json the code of the module reads, taken from its source. A group that takes free names (`mix`, `music`,
`glitch`, an effect) refuses none, so the answer of adlib cannot tell a field from a typo: only who looks it up knows it.

It follows the document by where it comes from: `ed.data`, what goes in as an argument, what a function returns, a loop, a
variable. A name asked of one of those (`mix["lufs"]`, `m.get("bpm")`, `"until" in ev`) is a field of that group."""
import ast
from pathlib import Path

GROUPS = {"mix": "mix", "music": "music", "cover": "cover", "captions": "captions", "overlay": "overlay", "intro": "intro",
          "glitch": "glitch[]", "sfx": "sfx[]", "takes": "takes[]"}
DOORS = (("validate_optional_fields", 0), ("_edit_from_data", 1), ("hook_data", 0))       # adlib, before there is an `ed`
SAME = {"dict", "deepcopy", "list", "copy", "sorted", "reversed", "tuple"}      # what these give back is still the group


def _step(place: str | None, name: str) -> str | None:
    """The group `name` leads to from a place of the document ("" is the document), or None when nobody looks inside it."""
    if place == "":
        return GROUPS.get(name)
    return "music.ending" if (place, name) == ("music", "ending") else None


class _Reader(ast.NodeVisitor):
    def __init__(self, tree, params, returns, module):
        self.known, self.params, self.returns, self.module = [{}], params, returns, module
        self.reads, self.name, self.texts = set(), None, {}
        self.visit(tree)

    # ---- what an expression is
    def place(self, e) -> str | None:
        if isinstance(e, ast.Name):
            return next((scope[e.id] for scope in reversed(self.known) if e.id in scope), None)
        if isinstance(e, ast.Attribute):
            return "" if e.attr == "data" and isinstance(e.value, ast.Name) and e.value.id in ("ed", "edit", "main", "self") else None
        if isinstance(e, ast.BoolOp):
            return next((p for v in e.values if (p := self.place(v)) is not None), None)
        if isinstance(e, ast.IfExp):
            return self.place(e.body) if self.place(e.body) is not None else self.place(e.orelse)
        if isinstance(e, ast.Dict):                     # {**DEFAULTS, **d["mix"]}
            return next((p for k, v in zip(e.keys, e.values) if k is None and (p := self.place(v)) is not None), None)
        if isinstance(e, ast.NamedExpr):
            return self.place(e.value)
        if isinstance(e, ast.Subscript):
            inside = self.place(e.value)
            if isinstance(e.slice, ast.Constant) and isinstance(e.slice.value, str):
                return _step(inside, e.slice.value)
            return inside[:-2] + "#" if inside and inside.endswith("[]") else None
        if isinstance(e, ast.Call):
            called = e.func.attr if isinstance(e.func, ast.Attribute) else getattr(e.func, "id", None)
            if called in ("get", "pop", "setdefault") and isinstance(e.func, ast.Attribute) and e.args and isinstance(e.args[0], ast.Constant):
                return _step(self.place(e.func.value), e.args[0].value)
            if called in SAME and e.args:
                return self.place(e.args[0])
            return self.returns.get(called)
        return None

    def item(self, e) -> str | None:
        """What a loop over `e` gives: the item of a list of the document."""
        place = self.place(e)
        return place[:-2] + "#" if place and place.endswith("[]") else None

    def note(self, place, name):
        if place is None or place.endswith("[]"):
            return
        asked = self.texts.get(name.id, ()) if isinstance(name, ast.Name) else (name.value,) if isinstance(name, ast.Constant) else ()
        self.reads.update((place, one, self.module) for one in asked if isinstance(one, str))

    # ---- where it goes
    def bind(self, target, place):
        if isinstance(target, ast.Name):
            self.known[-1][target.id] = place

    def loop(self, target, source):
        if isinstance(source, ast.Call) and getattr(source.func, "id", None) == "enumerate" and isinstance(target, ast.Tuple):
            target, source = target.elts[1], source.args[0]
        if isinstance(target, ast.Name) and isinstance(source, (ast.Tuple, ast.List)):         # for key in ("bpm", "dropAt"): music.get(key)
            self.texts[target.id] = [e.value for e in source.elts if isinstance(e, ast.Constant)]
        self.bind(target, self.item(source))

    def visit_FunctionDef(self, node):
        args = node.args.posonlyargs + node.args.args
        self.known.append({a.arg: p for i, a in enumerate(args) if (p := self.params.get((node.name, i))) is not None})
        outer, self.name = self.name, node.name
        self.generic_visit(node)
        self.name = outer
        self.known.pop()

    def visit_Return(self, node):
        self.generic_visit(node)
        if node.value is not None and self.name and (p := self.place(node.value)) is not None:
            self.returns.setdefault(self.name, p)

    def visit_Assign(self, node):
        self.generic_visit(node)
        for target in node.targets:
            if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                for one, value in zip(target.elts, node.value.elts):
                    self.bind(one, self.place(value))
            self.bind(target, self.place(node.value))

    def visit_NamedExpr(self, node):
        self.generic_visit(node)
        self.bind(node.target, self.place(node.value))

    def visit_For(self, node):
        self.loop(node.target, node.iter)
        self.generic_visit(node)

    def visit_comp(self, node):
        self.known.append({})
        for g in node.generators:
            self.loop(g.target, g.iter)
        self.generic_visit(node)
        self.known.pop()

    visit_ListComp = visit_SetComp = visit_GeneratorExp = visit_DictComp = visit_comp

    # ---- what is asked of it
    def visit_Subscript(self, node):
        self.generic_visit(node)
        if isinstance(node.ctx, ast.Load):
            self.note(self.place(node.value), node.slice)

    def visit_Compare(self, node):
        self.generic_visit(node)
        for op, right in zip(node.ops, node.comparators):
            if isinstance(op, (ast.In, ast.NotIn)):
                self.note(self.place(right), node.left)

    def visit_Call(self, node):
        self.generic_visit(node)
        called = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
        if called in ("get", "pop") and isinstance(node.func, ast.Attribute) and node.args:
            self.note(self.place(node.func.value), node.args[0])
            return
        for i, arg in enumerate(node.args):
            if (p := self.place(arg)) is not None and called:
                self.params.setdefault((called, i), p)


def fields_read(folder: Path, also: dict[str, str] | None = None) -> set[tuple[str, str, str]]:
    """{(group, field, module)}. `also`: more sources by name, for the test of this reader."""
    sources = {p.stem: p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*.py"))} | (also or {})
    trees = {name: ast.parse(text) for name, text in sources.items()}
    made, asks = {name: set() for name in trees}, {name: set() for name in trees}
    for name, tree in trees.items():
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef):
                made[name].add(n.name)
            elif isinstance(n, ast.Call):
                asks[name].add(n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", None))
    params, returns, reads = {door: "" for door in DOORS}, {}, set()
    told = {name: (set(), set()) for name, text in sources.items() if ".data" not in text}      # the document only gets there by another module
    while True:
        # What one function hands on is only known after reading who calls it: a module is read again when there is news for it.
        again = False
        for name, tree in trees.items():
            news = {door for door in params if door[0] in made[name]}, returns.keys() & asks[name]
            if told.get(name) != news:
                told[name], again = news, True
                reads |= _Reader(tree, params, returns, name).reads
        if not again:
            return reads
