"""vsim -- a small cycle-based simulator for a synthesizable Verilog-2001 subset.

Supports: modules with ANSI ports and #(parameter) headers, parameter/localparam
(optionally ranged), wire/reg/integer/genvar declarations (signed, ranges,
memories), continuous assigns, always @(posedge clk) (non-blocking) and
always @(*) (blocking) with if/else, case, for, begin/end, module instances
with named connections and parameter overrides, generate for/if blocks,
`include, and the IEEE 1364-2005 expression width/sign rules (context
propagation, sign extension, >>> arithmetic shift only on signed operands).
Two-state (no X/Z).  Single clock.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

# ============================================================================ lexer
TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<num>(?:\d[\d_]*)?\s*'[sS]?[bBoOdDhH]\s*[0-9a-fA-FxXzZ_?]+ | \d[\d_]*(?:\.\d+)?)
  | (?P<str>"(?:[^"\\]|\\.)*")
  | (?P<sysid>\$[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<id>[A-Za-z_][A-Za-z0-9_$]*)
  | (?P<op><<<|>>>|===|!==|<<|>>|<=|>=|==|!=|&&|\|\||\+:|-:|~&|~\||~\^|\^~|\*\*|[-+*/%<>!~&|^?:;,.()\[\]{}#@=])
""", re.X)

KEYWORDS = {"module", "endmodule", "input", "output", "inout", "wire", "reg", "integer", "genvar",
            "parameter", "localparam", "assign", "always", "initial", "begin", "end", "if", "else",
            "case", "casez", "endcase", "default", "for", "generate", "endgenerate", "posedge",
            "negedge", "or", "signed"}


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def preprocess(path: str, incdirs: list[str]) -> str:
    src = strip_comments(open(path).read())
    out = []
    for line in src.split("\n"):
        m = re.match(r"\s*`include\s+\"([^\"]+)\"", line)
        if m:
            for d in [os.path.dirname(path)] + incdirs:
                p = os.path.join(d, m.group(1))
                if os.path.exists(p):
                    out.append(preprocess(p, incdirs))
                    break
            else:
                raise FileNotFoundError(m.group(1))
        elif re.match(r"\s*`(timescale|default_nettype|resetall)", line):
            out.append("")
        elif "`" in line:
            raise SyntaxError("unsupported directive: " + line)
        else:
            out.append(line)
    return "\n".join(out)


def tokenize(src: str) -> list[str]:
    toks, pos = [], 0
    while pos < len(src):
        m = TOKEN_RE.match(src, pos)
        if not m:
            raise SyntaxError(f"bad char at {src[pos:pos + 30]!r}")
        pos = m.end()
        if m.lastgroup != "ws":
            toks.append(re.sub(r"\s+", "", m.group(0)) if m.lastgroup == "num" else m.group(0))
    return toks


# ============================================================================ AST
@dataclass
class Num:
    value: int
    width: int
    signed: bool


@dataclass
class Id:
    name: str


@dataclass
class Index:          # base[idx]   (bit select or memory word)
    base: object
    idx: object


@dataclass
class Part:           # base[msb:lsb]
    base: object
    msb: object
    lsb: object


@dataclass
class IPart:          # base[start +: width] / -:
    base: object
    start: object
    width: object
    up: bool


@dataclass
class Concat:
    items: list


@dataclass
class Repl:
    count: object
    item: object


@dataclass
class Unary:
    op: str
    a: object


@dataclass
class Binary:
    op: str
    a: object
    b: object


@dataclass
class Tern:
    c: object
    a: object
    b: object


@dataclass
class Call:
    name: str
    args: list


# statements
@dataclass
class Block:
    stmts: list


@dataclass
class Assign:
    lhs: object
    rhs: object
    nonblocking: bool


@dataclass
class If:
    cond: object
    then: object
    other: object


@dataclass
class Case:
    expr: object
    items: list           # [(labels or None, stmt)]


@dataclass
class For:
    init: Assign
    cond: object
    step: Assign
    body: object


# module items
@dataclass
class Decl:
    kind: str             # wire/reg/integer/genvar/input/output
    signed: bool
    rng: tuple | None
    names: list           # [(name, arr_rng or None, init expr or None)]
    is_port: bool = False
    port_kind: str = ""


@dataclass
class Param:
    name: str
    expr: object
    rng: tuple | None
    local: bool


@dataclass
class ContAssign:
    lhs: object
    rhs: object


@dataclass
class Always:
    kind: str             # "posedge" or "comb"
    clk: str
    body: object


@dataclass
class Inst:
    module: str
    name: str
    params: dict
    ports: dict


@dataclass
class GenFor:
    var: str
    init: object
    cond: object
    step: object
    label: str
    items: list


@dataclass
class GenIf:
    cond: object
    then: list
    other: list
    label_t: str
    label_e: str


@dataclass
class Module:
    name: str
    params: list
    ports: list           # port names in order
    items: list


# ============================================================================ parser
class Parser:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else None

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expect(self, s):
        tok = self.next()
        if tok != s:
            raise SyntaxError(f"expected {s!r} got {tok!r} near {' '.join(self.t[self.i - 5:self.i + 5])}")
        return tok

    def accept(self, s):
        if self.peek() == s:
            self.i += 1
            return True
        return False

    # ---------------------------------------------------------------- modules
    def parse_modules(self):
        mods = {}
        while self.peek() is not None:
            if self.peek() == "module":
                m = self.parse_module()
                mods[m.name] = m
            else:
                raise SyntaxError(f"unexpected {self.peek()}")
        return mods

    def parse_module(self):
        self.expect("module")
        name = self.next()
        params, ports, items = [], [], []
        if self.accept("#"):
            self.expect("(")
            while True:
                self.accept("parameter")
                rng = self.parse_range_opt()
                pname = self.next()
                self.expect("=")
                params.append(Param(pname, self.parse_expr(), rng, False))
                if not self.accept(","):
                    break
            self.expect(")")
        if self.accept("("):
            if not self.accept(")"):
                while True:
                    d = self.parse_port_decl()
                    items.append(d)
                    ports += [n for n, _, _ in d.names]
                    if not self.accept(","):
                        break
                self.expect(")")
        self.expect(";")
        while self.peek() != "endmodule":
            items += self.parse_item()
        self.expect("endmodule")
        return Module(name, params, ports, items)

    def parse_port_decl(self):
        kind = self.next()
        assert kind in ("input", "output", "inout"), kind
        net = "wire"
        if self.peek() in ("wire", "reg"):
            net = self.next()
        signed = self.accept("signed")
        rng = self.parse_range_opt()
        names = [(self.next(), None, None)]
        # subsequent names of the same declaration: "input a, b" is ambiguous with next port
        while self.peek() == "," and self.peek(1) not in ("input", "output", "inout") \
                and self.peek(2) in (",", ")"):
            self.next()
            names.append((self.next(), None, None))
        return Decl(net, signed, rng, names, True, kind)

    def parse_range_opt(self):
        if self.peek() == "[":
            self.next()
            msb = self.parse_expr()
            self.expect(":")
            lsb = self.parse_expr()
            self.expect("]")
            return (msb, lsb)
        return None

    def parse_item(self):
        tok = self.peek()
        if tok in ("wire", "reg", "integer", "genvar"):
            return [self.parse_decl()]
        if tok in ("parameter", "localparam"):
            local = self.next() == "localparam"
            out = []
            self.accept("signed")
            rng = self.parse_range_opt()
            while True:
                pname = self.next()
                self.expect("=")
                out.append(Param(pname, self.parse_expr(), rng, local))
                if not self.accept(","):
                    break
            self.expect(";")
            return out
        if tok == "assign":
            self.next()
            out = []
            while True:
                lhs = self.parse_lvalue()
                self.expect("=")
                out.append(ContAssign(lhs, self.parse_expr()))
                if not self.accept(","):
                    break
            self.expect(";")
            return out
        if tok == "always":
            self.next()
            self.expect("@")
            if self.accept("*"):
                return [Always("comb", "", self.parse_stmt())]
            self.expect("(")
            if self.accept("*"):
                self.expect(")")
                return [Always("comb", "", self.parse_stmt())]
            if self.accept("posedge"):
                clk = self.next()
                self.expect(")")
                return [Always("posedge", clk, self.parse_stmt())]
            raise SyntaxError("unsupported sensitivity list")
        if tok == "initial":
            self.next()
            self.parse_stmt()        # ignored
            return []
        if tok == "generate":
            self.next()
            items = []
            while self.peek() != "endgenerate":
                items += self.parse_gen_item()
            self.expect("endgenerate")
            return items
        if tok in ("for", "if"):
            return self.parse_gen_item()
        # module instance
        mod = self.next()
        params = {}
        if self.accept("#"):
            self.expect("(")
            while True:
                self.expect(".")
                pn = self.next()
                self.expect("(")
                params[pn] = self.parse_expr()
                self.expect(")")
                if not self.accept(","):
                    break
            self.expect(")")
        iname = self.next()
        self.expect("(")
        ports = {}
        if not self.accept(")"):
            while True:
                self.expect(".")
                pn = self.next()
                self.expect("(")
                ports[pn] = None if self.peek() == ")" else self.parse_expr()
                self.expect(")")
                if not self.accept(","):
                    break
            self.expect(")")
        self.expect(";")
        return [Inst(mod, iname, params, ports)]

    def parse_gen_item(self):
        if self.peek() == "for":
            self.next()
            self.expect("(")
            var = self.next()
            self.expect("=")
            init = self.parse_expr()
            self.expect(";")
            cond = self.parse_expr()
            self.expect(";")
            v2 = self.next()
            self.expect("=")
            step = self.parse_expr()
            assert v2 == var
            self.expect(")")
            self.expect("begin")
            label = ""
            if self.accept(":"):
                label = self.next()
            items = []
            while self.peek() != "end":
                items += self.parse_item()
            self.expect("end")
            return [GenFor(var, init, cond, step, label, items)]
        if self.peek() == "if":
            self.next()
            self.expect("(")
            cond = self.parse_expr()
            self.expect(")")
            lt, then = self.parse_gen_body()
            le, other = "", []
            if self.accept("else"):
                if self.peek() == "if":
                    other = self.parse_gen_item()
                else:
                    le, other = self.parse_gen_body()
            return [GenIf(cond, then, other, lt, le)]
        return self.parse_item()

    def parse_gen_body(self):
        if self.accept("begin"):
            label = ""
            if self.accept(":"):
                label = self.next()
            items = []
            while self.peek() != "end":
                items += self.parse_gen_item()
            self.expect("end")
            return label, items
        return "", self.parse_gen_item()

    def parse_decl(self):
        kind = self.next()
        signed = self.accept("signed")
        rng = self.parse_range_opt() if kind in ("wire", "reg") else None
        names = []
        while True:
            n = self.next()
            arr = self.parse_range_opt()
            init = None
            if self.accept("="):
                init = self.parse_expr()
            names.append((n, arr, init))
            if not self.accept(","):
                break
        self.expect(";")
        return Decl(kind, signed, rng, names)

    # ---------------------------------------------------------------- statements
    def parse_stmt(self):
        tok = self.peek()
        if tok == "begin":
            self.next()
            if self.accept(":"):
                self.next()
            stmts = []
            while self.peek() != "end":
                stmts.append(self.parse_stmt())
            self.expect("end")
            return Block(stmts)
        if tok == "if":
            self.next()
            self.expect("(")
            c = self.parse_expr()
            self.expect(")")
            th = self.parse_stmt()
            el = self.parse_stmt() if self.accept("else") else None
            return If(c, th, el)
        if tok in ("case", "casez"):
            self.next()
            self.expect("(")
            e = self.parse_expr()
            self.expect(")")
            items = []
            while not self.accept("endcase"):
                if self.accept("default"):
                    self.accept(":")
                    items.append((None, self.parse_stmt()))
                else:
                    labels = [self.parse_expr()]
                    while self.accept(","):
                        labels.append(self.parse_expr())
                    self.expect(":")
                    items.append((labels, self.parse_stmt()))
            return Case(e, items)
        if tok == "for":
            self.next()
            self.expect("(")
            init = self.parse_assign_stmt()
            self.expect(";")
            cond = self.parse_expr()
            self.expect(";")
            step = self.parse_assign_stmt()
            self.expect(")")
            return For(init, cond, step, self.parse_stmt())
        if tok == ";":
            self.next()
            return Block([])
        a = self.parse_assign_stmt()
        self.expect(";")
        return a

    def parse_assign_stmt(self):
        lhs = self.parse_lvalue()
        if self.accept("<="):
            return Assign(lhs, self.parse_expr(), True)
        self.expect("=")
        return Assign(lhs, self.parse_expr(), False)

    def parse_lvalue(self):
        if self.peek() == "{":
            self.next()
            items = [self.parse_lvalue()]
            while self.accept(","):
                items.append(self.parse_lvalue())
            self.expect("}")
            return Concat(items)
        return self.parse_postfix(Id(self.next()))

    # ---------------------------------------------------------------- expressions
    BIN_PREC = [["||"], ["&&"], ["|"], ["^", "~^", "^~"], ["&"], ["==", "!=", "===", "!=="],
                ["<", "<=", ">", ">="], ["<<", ">>", "<<<", ">>>"], ["+", "-"], ["*", "/", "%"],
                ["**"]]

    def parse_expr(self):
        c = self.parse_bin(0)
        if self.accept("?"):
            a = self.parse_expr()
            self.expect(":")
            b = self.parse_expr()
            return Tern(c, a, b)
        return c

    def parse_bin(self, level):
        if level == len(self.BIN_PREC):
            return self.parse_unary()
        a = self.parse_bin(level + 1)
        while self.peek() in self.BIN_PREC[level]:
            op = self.next()
            b = self.parse_bin(level + 1)
            a = Binary(op, a, b)
        return a

    def parse_unary(self):
        tok = self.peek()
        if tok in ("+", "-", "!", "~", "&", "|", "^", "~&", "~|", "~^", "^~"):
            self.next()
            return Unary(tok, self.parse_unary())
        return self.parse_primary()

    def parse_primary(self):
        tok = self.next()
        if tok == "(":
            e = self.parse_expr()
            self.expect(")")
            return self.parse_postfix(e)
        if tok == "{":
            first = self.parse_expr()
            if self.peek() == "{":          # replication
                self.next()
                items = [self.parse_expr()]
                while self.accept(","):
                    items.append(self.parse_expr())
                self.expect("}")
                self.expect("}")
                return Repl(first, items[0] if len(items) == 1 else Concat(items))
            items = [first]
            while self.accept(","):
                items.append(self.parse_expr())
            self.expect("}")
            return Concat(items)
        if tok.startswith("$"):
            self.expect("(")
            args = [self.parse_expr()]
            while self.accept(","):
                args.append(self.parse_expr())
            self.expect(")")
            return Call(tok, args)
        if re.match(r"^[\d']", tok):
            return parse_number(tok)
        return self.parse_postfix(Id(tok))

    def parse_postfix(self, base):
        while self.peek() == "[":
            self.next()
            a = self.parse_expr()
            if self.accept(":"):
                b = self.parse_expr()
                self.expect("]")
                base = Part(base, a, b)
            elif self.peek() in ("+:", "-:"):
                up = self.next() == "+:"
                b = self.parse_expr()
                self.expect("]")
                base = IPart(base, a, b, up)
            else:
                self.expect("]")
                base = Index(base, a)
        return base


def parse_number(tok: str) -> Num:
    tok = tok.replace("_", "")
    if "'" not in tok:
        return Num(int(tok), 32, True)
    size, rest = tok.split("'")
    signed = False
    if rest[0] in "sS":
        signed = True
        rest = rest[1:]
    base = {"b": 2, "o": 8, "d": 10, "h": 16}[rest[0].lower()]
    digits = rest[1:]
    if re.search(r"[xXzZ?]", digits):
        raise ValueError("x/z literals not supported")
    v = int(digits, base)
    w = int(size) if size else 32
    return Num(v & ((1 << w) - 1), w, signed)


# ============================================================================ elaboration
@dataclass
class Sig:
    width: int
    signed: bool
    lsb: int = 0
    msb_first: bool = True      # [msb:lsb] with msb >= lsb
    depth: int = 0              # memories
    arr_lo: int = 0
    is_param: bool = False
    value: int = 0


class Scope:
    def __init__(self, prefix, params, parent_lookup=None):
        self.prefix = prefix
        self.params = params        # name -> (value, width, signed)
        self.local = {}             # short name -> full name
        self.parent = parent_lookup

    def full(self, name):
        if name in self.local:
            return self.local[name]
        if self.parent:
            return self.parent.full(name)
        raise KeyError(name)

    def param(self, name):
        if name in self.params:
            return self.params[name]
        if self.parent:
            return self.parent.param(name)
        return None


class Design:
    def __init__(self, mods: dict[str, Module]):
        self.mods = mods
        self.sigs: dict[str, Sig] = {}
        self.mem: dict[str, list[int]] = {}
        self.val: dict[str, int] = {}
        self.comb = []              # (kind, scope, obj) kind in assign/always/port
        self.seq = []
        self.clocks = set()
        self.port_dir = {}

    # --------------------------------------------------------------- constants
    def const(self, e, scope) -> int:
        if isinstance(e, Num):
            return e.value - (1 << e.width) if (e.signed and e.value >> (e.width - 1)) else e.value
        if isinstance(e, Id):
            p = scope.param(e.name)
            if p is None:
                raise KeyError(f"not a constant: {e.name}")
            return p[0]
        if isinstance(e, Unary):
            a = self.const(e.a, scope)
            return {"-": -a, "+": a, "!": int(not a), "~": ~a}[e.op]
        if isinstance(e, Binary):
            a, b = self.const(e.a, scope), self.const(e.b, scope)
            op = e.op
            if op in ("/", "%"):
                return int(a / b) if op == "/" else a - b * int(a / b)
            if op == "**":
                return a ** b
            if op in ("<<", "<<<"):
                return a << b
            if op in (">>", ">>>"):
                return a >> b
            ops = {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
                   "==": lambda: int(a == b), "!=": lambda: int(a != b), "<": lambda: int(a < b),
                   "<=": lambda: int(a <= b), ">": lambda: int(a > b), ">=": lambda: int(a >= b),
                   "&&": lambda: int(bool(a) and bool(b)), "||": lambda: int(bool(a) or bool(b)),
                   "&": lambda: a & b, "|": lambda: a | b, "^": lambda: a ^ b}
            return ops[op]()
        if isinstance(e, Tern):
            return self.const(e.a, scope) if self.const(e.c, scope) else self.const(e.b, scope)
        if isinstance(e, Call) and e.name == "$clog2":
            v = self.const(e.args[0], scope)
            return max(0, (v - 1).bit_length())
        raise ValueError(f"non-constant expression {e}")

    # --------------------------------------------------------------- elaborate
    def elaborate(self, top: str, overrides: dict | None = None):
        self._inst(self.mods[top], "", overrides or {}, None, {})

    def _inst(self, mod: Module, prefix: str, overrides: dict, parent: Scope | None, conns: dict):
        params = {}
        scope = Scope(prefix, params)
        for p in mod.params:
            if p.name in overrides:
                v = overrides[p.name]
            else:
                v = self.const(p.expr, scope)
            params[p.name] = self._param_value(v, p, scope)
        self._items(mod.items, scope, prefix)
        # port connections
        for pname, expr in conns.items():
            if expr is None:
                continue
            full = scope.full(pname)
            d = self.port_dir[full]
            if d == "input":
                self.comb.append(("assign", (Id(pname), expr, scope, parent)))
            else:
                self.comb.append(("assign", (expr, Id(pname), parent, scope)))

    def _param_value(self, v, p, scope):
        if p.rng is not None:
            msb, lsb = self.const(p.rng[0], scope), self.const(p.rng[1], scope)
            w = msb - lsb + 1
            return (v & ((1 << w) - 1), w, False)
        return (v, 32, True)

    def _declare(self, full, sig):
        self.sigs[full] = sig
        if sig.depth:
            self.mem[full] = [0] * sig.depth
        else:
            self.val[full] = 0

    def _items(self, items, scope: Scope, prefix: str):
        for it in items:
            if isinstance(it, Param):
                v = self.const(it.expr, scope)
                scope.params[it.name] = self._param_value(v, it, scope)
            elif isinstance(it, Decl):
                for n, arr, init in it.names:
                    full = prefix + n
                    scope.local[n] = full
                    if it.kind == "integer":
                        sig = Sig(32, True)
                    elif it.kind == "genvar":
                        continue
                    else:
                        if it.rng:
                            msb, lsb = self.const(it.rng[0], scope), self.const(it.rng[1], scope)
                            sig = Sig(abs(msb - lsb) + 1, it.signed, min(msb, lsb), msb >= lsb)
                        else:
                            sig = Sig(1, it.signed)
                        if arr:
                            a0, a1 = self.const(arr[0], scope), self.const(arr[1], scope)
                            sig.depth = abs(a1 - a0) + 1
                            sig.arr_lo = min(a0, a1)
                    self._declare(full, sig)
                    if it.is_port:
                        self.port_dir[full] = it.port_kind
                    if init is not None:
                        self.comb.append(("assign", (Id(n), init, scope, scope)))
            elif isinstance(it, ContAssign):
                self.comb.append(("assign", (it.lhs, it.rhs, scope, scope)))
            elif isinstance(it, Always):
                if it.kind == "posedge":
                    self.seq.append((scope, it.body))
                    self.clocks.add(scope.full(it.clk))
                else:
                    self.comb.append(("always", (scope, it.body)))
            elif isinstance(it, Inst):
                sub = self.mods[it.module]
                ov = {k: self.const(v, scope) for k, v in it.params.items()}
                self._inst(sub, prefix + it.name + ".", ov, scope, it.ports)
            elif isinstance(it, GenFor):
                v = self.const(it.init, scope)
                while True:
                    sc = Scope(prefix, {it.var: (v, 32, True)}, scope)
                    if not self.const(it.cond, sc):
                        break
                    sub_prefix = f"{prefix}{it.label}[{v}]."
                    child = Scope(sub_prefix, {it.var: (v, 32, True)}, scope)
                    self._items(it.items, child, sub_prefix)
                    v = self.const(it.step, sc)
            elif isinstance(it, GenIf):
                if self.const(it.cond, scope):
                    child = Scope(prefix + (it.label_t + "." if it.label_t else ""), {}, scope)
                    self._items(it.then, child, child.prefix)
                elif it.other:
                    child = Scope(prefix + (it.label_e + "." if it.label_e else ""), {}, scope)
                    self._items(it.other, child, child.prefix)
            else:
                raise TypeError(it)


# ============================================================================ evaluation
def mask(w):
    return (1 << w) - 1


def sx(v, w):
    """interpret w-bit pattern v as signed"""
    return v - (1 << w) if (v >> (w - 1)) & 1 else v


class Sim:
    def __init__(self, design: Design):
        self.d = design
        self._st = {}
        self._order()

    # ------------------------------------------------------------ self type
    def stype(self, e, scope):
        key = (id(e), id(scope))
        r = self._st.get(key)
        if r is None:
            r = self._stype(e, scope)
            self._st[key] = r
        return r

    def _stype(self, e, scope):
        """self-determined (width, signed)"""
        d = self.d
        if isinstance(e, Num):
            return e.width, e.signed
        if isinstance(e, Id):
            p = scope.param(e.name)
            if p is not None and e.name not in scope.local:
                return p[1], p[2]
            s = d.sigs[scope.full(e.name)]
            return s.width, s.signed
        if isinstance(e, Index):
            if isinstance(e.base, Id):
                full = scope.full(e.base.name) if scope.param(e.base.name) is None else None
                if full and d.sigs[full].depth:
                    s = d.sigs[full]
                    return s.width, s.signed
            return 1, False
        if isinstance(e, Part):
            msb, lsb = self.d.const(e.msb, scope), self.d.const(e.lsb, scope)
            return abs(msb - lsb) + 1, False
        if isinstance(e, IPart):
            return self.d.const(e.width, scope), False
        if isinstance(e, Concat):
            return sum(self.stype(x, scope)[0] for x in e.items), False
        if isinstance(e, Repl):
            return self.d.const(e.count, scope) * self.stype(e.item, scope)[0], False
        if isinstance(e, Unary):
            if e.op in ("+", "-", "~"):
                return self.stype(e.a, scope)
            return 1, False
        if isinstance(e, Binary):
            if e.op in ("==", "!=", "===", "!==", "<", "<=", ">", ">=", "&&", "||"):
                return 1, False
            wa, sa = self.stype(e.a, scope)
            if e.op in ("<<", ">>", "<<<", ">>>", "**"):
                return wa, sa
            wb, sb = self.stype(e.b, scope)
            return max(wa, wb), sa and sb
        if isinstance(e, Tern):
            wa, sa = self.stype(e.a, scope)
            wb, sb = self.stype(e.b, scope)
            return max(wa, wb), sa and sb
        if isinstance(e, Call):
            w, _ = self.stype(e.args[0], scope)
            if e.name == "$signed":
                return w, True
            if e.name == "$unsigned":
                return w, False
        raise TypeError(e)

    # ------------------------------------------------------------ evaluation
    def ev(self, e, scope, W, S):
        """value of e as a W-bit pattern evaluated in a context of width W, signedness S"""
        d = self.d
        if isinstance(e, (Num, Id, Index, Part, IPart, Concat, Repl, Call)) \
                or (isinstance(e, Binary) and e.op in ("==", "!=", "===", "!==", "<", "<=", ">",
                                                        ">=", "&&", "||")) \
                or (isinstance(e, Unary) and e.op not in ("+", "-", "~")):
            w, s = self.stype(e, scope)
            v = self.prim(e, scope, w, s)
            if W > w and S and (v >> (w - 1)) & 1:
                v |= mask(W) ^ mask(w)
            return v & mask(W)
        if isinstance(e, Unary):
            a = self.ev(e.a, scope, W, S)
            return {"+": a, "-": (-a) & mask(W), "~": (~a) & mask(W)}[e.op]
        if isinstance(e, Binary):
            op = e.op
            if op in ("<<", ">>", "<<<", ">>>"):
                a = self.ev(e.a, scope, W, S)
                wb, sb = self.stype(e.b, scope)
                n = self.prim(e.b, scope, wb, sb)
                if sb:
                    n = sx(n, wb)
                if op in ("<<", "<<<"):
                    return (a << n) & mask(W) if n < W else 0
                if op == ">>" or not S:
                    return a >> n if n < W else 0
                return (sx(a, W) >> min(n, W)) & mask(W)
            a = self.ev(e.a, scope, W, S)
            b = self.ev(e.b, scope, W, S)
            if op == "+":
                return (a + b) & mask(W)
            if op == "-":
                return (a - b) & mask(W)
            if op == "*":
                return (a * b) & mask(W)
            if op == "&":
                return a & b
            if op == "|":
                return a | b
            if op == "^":
                return a ^ b
            if op in ("~^", "^~"):
                return (~(a ^ b)) & mask(W)
            if op in ("/", "%"):
                x, y = (sx(a, W), sx(b, W)) if S else (a, b)
                q = int(x / y) if y else 0
                return (q if op == "/" else x - y * q) & mask(W)
            raise ValueError(op)
        if isinstance(e, Tern):
            wc, sc = self.stype(e.c, scope)
            c = self.prim(e.c, scope, wc, sc)
            return self.ev(e.a if c else e.b, scope, W, S)
        raise TypeError(e)

    def prim(self, e, scope, w, s):
        """self-determined value (w-bit pattern) of a primary / self-determined op"""
        d = self.d
        if isinstance(e, Num):
            return e.value
        if isinstance(e, Id):
            p = scope.param(e.name)
            if p is not None and e.name not in scope.local:
                return p[0] & mask(p[1])
            return d.val[scope.full(e.name)]
        if isinstance(e, Index):
            base = e.base
            if isinstance(base, Id) and scope.param(base.name) is None:
                full = scope.full(base.name)
                sig = d.sigs[full]
                iw, isg = self.stype(e.idx, scope)
                i = self.prim(e.idx, scope, iw, isg)
                if isg:
                    i = sx(i, iw)
                if sig.depth:
                    k = i - sig.arr_lo
                    return d.mem[full][k] if 0 <= k < sig.depth else 0
                pos = (i - sig.lsb) if sig.msb_first else (i - sig.lsb)
                return (d.val[full] >> pos) & 1 if 0 <= pos < sig.width else 0
            bw, bs = self.stype(base, scope)
            bv = self.prim(base, scope, bw, bs)
            iw, isg = self.stype(e.idx, scope)
            i = self.prim(e.idx, scope, iw, isg)
            return (bv >> i) & 1
        if isinstance(e, Part):
            msb, lsb = self.d.const(e.msb, scope), self.d.const(e.lsb, scope)
            bw, bs = self.stype(e.base, scope)
            bv = self.prim(e.base, scope, bw, bs)
            off = self._lsb(e.base, scope)
            return (bv >> (lsb - off)) & mask(msb - lsb + 1)
        if isinstance(e, IPart):
            sw, ss = self.stype(e.start, scope)
            st = self.prim(e.start, scope, sw, ss)
            wd = self.d.const(e.width, scope)
            lsb = st if e.up else st - wd + 1
            bw, bs = self.stype(e.base, scope)
            bv = self.prim(e.base, scope, bw, bs)
            off = self._lsb(e.base, scope)
            return (bv >> (lsb - off)) & mask(wd)
        if isinstance(e, Concat):
            v = 0
            for x in e.items:
                xw, xs = self.stype(x, scope)
                v = (v << xw) | (self.prim(x, scope, xw, xs) & mask(xw))
            return v
        if isinstance(e, Repl):
            n = self.d.const(e.count, scope)
            xw, xs = self.stype(e.item, scope)
            xv = self.prim(e.item, scope, xw, xs) & mask(xw)
            v = 0
            for _ in range(n):
                v = (v << xw) | xv
            return v
        if isinstance(e, Call):
            aw, asg = self.stype(e.args[0], scope)
            return self.ev(e.args[0], scope, aw, asg)
        if isinstance(e, Unary) and e.op in ("+", "-", "~"):
            return self.ev(e, scope, w, s)
        if isinstance(e, Unary):        # reduction / logical not (operand self-determined)
            aw, asg = self.stype(e.a, scope)
            a = self.ev(e.a, scope, aw, asg)
            if e.op == "!":
                return int(a == 0)
            if e.op == "&":
                return int(a == mask(aw))
            if e.op == "|":
                return int(a != 0)
            if e.op == "^":
                return bin(a).count("1") & 1
            if e.op == "~&":
                return int(a != mask(aw))
            if e.op == "~|":
                return int(a == 0)
            if e.op in ("~^", "^~"):
                return 1 - (bin(a).count("1") & 1)
        if isinstance(e, Binary) and e.op not in ("==", "!=", "===", "!==", "<", "<=", ">", ">=",
                                                  "&&", "||"):
            return self.ev(e, scope, w, s)
        if isinstance(e, Unary) and e.op in ("+", "-", "~"):
            return self.ev(e, scope, w, s)
        if isinstance(e, Tern):
            return self.ev(e, scope, w, s)
        if isinstance(e, Binary):       # relational / logical
            if e.op in ("&&", "||"):
                aw, asg = self.stype(e.a, scope)
                bw, bsg = self.stype(e.b, scope)
                a = self.ev(e.a, scope, aw, asg) != 0
                b = self.ev(e.b, scope, bw, bsg) != 0
                return int(a and b) if e.op == "&&" else int(a or b)
            aw, asg = self.stype(e.a, scope)
            bw, bsg = self.stype(e.b, scope)
            cw, cs = max(aw, bw), asg and bsg
            a = self.ev(e.a, scope, cw, cs)
            b = self.ev(e.b, scope, cw, cs)
            if cs:
                a, b = sx(a, cw), sx(b, cw)
            return int({"==": a == b, "!=": a != b, "===": a == b, "!==": a != b, "<": a < b,
                        "<=": a <= b, ">": a > b, ">=": a >= b}[e.op])
        if isinstance(e, Binary) or isinstance(e, Tern):
            return self.ev(e, scope, w, s)
        raise TypeError(e)

    def _lsb(self, base, scope):
        if isinstance(base, Id) and scope.param(base.name) is None:
            return self.d.sigs[scope.full(base.name)].lsb
        return 0

    # ------------------------------------------------------------ assignment
    def lwidth(self, lhs, scope):
        if isinstance(lhs, Concat):
            return sum(self.lwidth(x, scope) for x in lhs.items)
        if isinstance(lhs, Id):
            return self.d.sigs[scope.full(lhs.name)].width
        if isinstance(lhs, Index):
            sig = self.d.sigs[scope.full(lhs.base.name)]
            return sig.width if sig.depth else 1
        if isinstance(lhs, Part):
            return abs(self.d.const(lhs.msb, scope) - self.d.const(lhs.lsb, scope)) + 1
        if isinstance(lhs, IPart):
            return self.d.const(lhs.width, scope)
        raise TypeError(lhs)

    def rhs_value(self, lhs, lscope, rhs, rscope):
        lw = self.lwidth(lhs, lscope)
        rw, rs = self.stype(rhs, rscope)
        return self.ev(rhs, rscope, max(lw, rw), rs) & mask(lw), lw

    def targets(self, lhs, scope, value, width):
        """list of (kind, full, index/pos, width, value) writes"""
        out = []
        if isinstance(lhs, Concat):
            pos = width
            for x in lhs.items:
                xw = self.lwidth(x, scope)
                pos -= xw
                out += self.targets(x, scope, (value >> pos) & mask(xw), xw)
            return out
        full = scope.full(lhs.base.name if not isinstance(lhs, Id) else lhs.name)
        sig = self.d.sigs[full]
        if isinstance(lhs, Id):
            return [("whole", full, 0, sig.width, value)]
        if isinstance(lhs, Index):
            iw, isg = self.stype(lhs.idx, scope)
            i = self.prim(lhs.idx, scope, iw, isg)
            if sig.depth:
                return [("mem", full, i - sig.arr_lo, sig.width, value)]
            return [("slice", full, i - sig.lsb, 1, value)]
        if isinstance(lhs, Part):
            lsb = min(self.d.const(lhs.msb, scope), self.d.const(lhs.lsb, scope))
            return [("slice", full, lsb - sig.lsb, width, value)]
        if isinstance(lhs, IPart):
            sw, ss = self.stype(lhs.start, scope)
            st = self.prim(lhs.start, scope, sw, ss)
            wd = self.d.const(lhs.width, scope)
            lsb = st if lhs.up else st - wd + 1
            return [("slice", full, lsb - sig.lsb, wd, value)]
        raise TypeError(lhs)

    def apply(self, writes):
        changed = False
        d = self.d
        for kind, full, pos, w, v in writes:
            if kind == "whole":
                if d.val[full] != v:
                    d.val[full] = v
                    changed = True
            elif kind == "slice":
                if 0 <= pos and pos + w <= d.sigs[full].width:
                    old = d.val[full]
                    new = (old & ~(mask(w) << pos)) | ((v & mask(w)) << pos)
                    if new != old:
                        d.val[full] = new
                        changed = True
            else:
                mem = d.mem[full]
                if 0 <= pos < len(mem) and mem[pos] != v:
                    mem[pos] = v
                    changed = True
        return changed

    # ------------------------------------------------------------ statements
    def exec_stmt(self, st, scope, nba):
        if isinstance(st, Block):
            for s in st.stmts:
                self.exec_stmt(s, scope, nba)
        elif isinstance(st, Assign):
            v, w = self.rhs_value(st.lhs, scope, st.rhs, scope)
            wr = self.targets(st.lhs, scope, v, w)
            if st.nonblocking:
                nba.extend(wr)
            else:
                self.apply(wr)
        elif isinstance(st, If):
            cw, cs = self.stype(st.cond, scope)
            if self.ev(st.cond, scope, cw, cs):
                self.exec_stmt(st.then, scope, nba)
            elif st.other is not None:
                self.exec_stmt(st.other, scope, nba)
        elif isinstance(st, Case):
            ew, es = self.stype(st.expr, scope)
            for labels, body in st.items:
                if labels is None:
                    self.exec_stmt(body, scope, nba)
                    return
                for lab in labels:
                    lw, ls = self.stype(lab, scope)
                    cw = max(ew, lw)
                    if self.ev(st.expr, scope, cw, es and ls) == self.ev(lab, scope, cw, es and ls):
                        self.exec_stmt(body, scope, nba)
                        return
        elif isinstance(st, For):
            self.exec_stmt(st.init, scope, nba)
            guard = 0
            while True:
                cw, cs = self.stype(st.cond, scope)
                if not self.prim(st.cond, scope, cw, cs):
                    break
                self.exec_stmt(st.body, scope, nba)
                self.exec_stmt(st.step, scope, nba)
                guard += 1
                if guard > 100000:
                    raise RuntimeError("runaway loop")
        else:
            raise TypeError(st)

    # ------------------------------------------------------------ scheduling
    def _reads(self, node, scope, acc):
        if isinstance(node, Id):
            try:
                if scope.param(node.name) is None or node.name in scope.local:
                    acc.add(scope.full(node.name))
            except KeyError:
                pass
            return
        if isinstance(node, (list, tuple)):
            for x in node:
                self._reads(x, scope, acc)
            return
        if hasattr(node, "__dataclass_fields__"):
            for f in node.__dataclass_fields__:
                self._reads(getattr(node, f), scope, acc)

    def _writes_stmt(self, st, scope, acc):
        if isinstance(st, Block):
            for s in st.stmts:
                self._writes_stmt(s, scope, acc)
        elif isinstance(st, Assign):
            self._lhs_names(st.lhs, scope, acc)
        elif isinstance(st, If):
            self._writes_stmt(st.then, scope, acc)
            if st.other is not None:
                self._writes_stmt(st.other, scope, acc)
        elif isinstance(st, Case):
            for _, b in st.items:
                self._writes_stmt(b, scope, acc)
        elif isinstance(st, For):
            self._writes_stmt(st.init, scope, acc)
            self._writes_stmt(st.step, scope, acc)
            self._writes_stmt(st.body, scope, acc)

    def _lhs_index_reads(self, lhs, scope, acc):
        if isinstance(lhs, Concat):
            for x in lhs.items:
                self._lhs_index_reads(x, scope, acc)
        elif isinstance(lhs, Index):
            self._reads(lhs.idx, scope, acc)
        elif isinstance(lhs, IPart):
            self._reads(lhs.start, scope, acc)

    def _lhs_names(self, lhs, scope, acc):
        if isinstance(lhs, Concat):
            for x in lhs.items:
                self._lhs_names(x, scope, acc)
        elif isinstance(lhs, Id):
            acc.add(scope.full(lhs.name))
        else:
            acc.add(scope.full(lhs.base.name))

    def _order(self):
        procs = []
        for kind, obj in self.d.comb:
            r, w = set(), set()
            if kind == "assign":
                lhs, rhs, ls, rs = obj
                self._reads(rhs, rs, r)
                self._lhs_names(lhs, ls, w)
                # index expressions on the lhs are reads too (not the target itself)
                self._lhs_index_reads(lhs, ls, r)
            else:
                sc, body = obj
                self._reads(body, sc, r)
                self._writes_stmt(body, sc, w)
            procs.append((kind, obj, r, w))
        # topological order on nets (memories are state, read-only for comb logic)
        writers = {}
        for i, p in enumerate(procs):
            for n in p[3]:
                writers.setdefault(n, []).append(i)
        indeg = [0] * len(procs)
        succ = [[] for _ in procs]
        for i, p in enumerate(procs):
            deps = set()
            for n in p[2]:
                if n in self.d.mem:
                    continue
                for j in writers.get(n, []):
                    if j != i:
                        deps.add(j)
            for j in deps:
                succ[j].append(i)
                indeg[i] += 1
        order, ready = [], [i for i in range(len(procs)) if indeg[i] == 0]
        while ready:
            i = ready.pop()
            order.append(i)
            for j in succ[i]:
                indeg[j] -= 1
                if indeg[j] == 0:
                    ready.append(j)
        if len(order) != len(procs):
            left = [i for i in range(len(procs)) if i not in set(order)]
            order += left           # combinational loop: settle iteratively
            self.loopy = True
        else:
            self.loopy = False
        self.procs = [procs[i] for i in order]

    def settle(self, max_iter=20):
        for it in range(max_iter):
            changed = False
            for kind, obj, _r, _w in self.procs:
                if kind == "assign":
                    lhs, rhs, ls, rs = obj
                    v, w = self.rhs_value(lhs, ls, rhs, rs)
                    changed |= self.apply(self.targets(lhs, ls, v, w))
                else:
                    sc, body = obj
                    before = [(n, self.d.val.get(n)) for n in _w]
                    nba = []
                    self.exec_stmt(body, sc, nba)
                    changed |= self.apply(nba)
                    changed |= any(self.d.val.get(n) != v for n, v in before)
            if not self.loopy:
                return
            if not changed:
                return
        raise RuntimeError("combinational logic does not settle")

    def clock(self):
        nba = []
        for scope, body in self.d.seq:
            self.exec_stmt(body, scope, nba)
        self.apply(nba)
        self.settle()

    # ------------------------------------------------------------ convenience
    def set(self, name, value):
        s = self.d.sigs[name]
        self.d.val[name] = value & mask(s.width)

    def get(self, name, signed=None):
        s = self.d.sigs[name]
        v = self.d.val[name]
        if signed if signed is not None else s.signed:
            return sx(v, s.width)
        return v


def load(files, incdirs, top, params=None):
    mods = {}
    for f in files:
        src = preprocess(f, incdirs)
        mods.update(Parser(tokenize(src)).parse_modules())
    d = Design(mods)
    d.elaborate(top, params or {})
    sim = Sim(d)
    sim.settle()
    return sim
