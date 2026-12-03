"""Turn a figure into readable steps.

Points built only from adding, scaling, midpoints and 90° turns are kept as
combinations of arrows ({(name, turned): coefficient}), which gives steps a
person would write by hand. Anything else is explained through coordinates.
The verdict of a proof always comes from the exact coordinate computation.
"""

import ast
from dataclasses import dataclass
from fractions import Fraction

from .engine import (CLAIMS, CONSTRUCTIONS, Figure, GeoError, claim_values,
                     point_value)


@dataclass
class Block:
    title: str
    lines: list
    status: object = None  # True / False for proofs


# ---------- arrows: linear combinations ----------

def combine(a, b, k=1):
    result = dict(a)
    for key, value in b.items():
        result[key] = result.get(key, 0) + k * value
    return {key: value for key, value in result.items() if value}


def times(k, a):
    return {key: k * value for key, value in a.items() if k * value}


def turn_right(a):
    # R turns by 90° clockwise, and R twice is the same as multiplying by -1
    return {(name, not turned): (-value if turned else value)
            for (name, turned), value in a.items()}


def linear(node, vectors, on_circle):
    """The combination for an expression, or None if it isn't linear."""
    if isinstance(node, ast.Name):
        return vectors[node.id]
    if isinstance(node, ast.Constant):
        return Fraction(node.value)
    if isinstance(node, ast.UnaryOp):
        value = linear(node.operand, vectors, on_circle)
        if value is None:
            return None
        return times(-1, value) if isinstance(value, dict) else -value
    if isinstance(node, ast.BinOp):
        a = linear(node.left, vectors, on_circle)
        b = linear(node.right, vectors, on_circle)
        if a is None or b is None:
            return None
        if isinstance(node.op, (ast.Add, ast.Sub)):
            sign = 1 if isinstance(node.op, ast.Add) else -1
            return combine(a, b, sign) if isinstance(a, dict) else a + sign * b
        if isinstance(node.op, ast.Mult):
            return times(a, b) if isinstance(b, dict) else \
                times(b, a) if isinstance(a, dict) else a * b
        if not b:
            return None
        return times(1 / b, a) if isinstance(a, dict) else a / b

    name = node.func.id
    args = [linear(a, vectors, on_circle) for a in node.args]
    round_centre = all(isinstance(a, ast.Name) and a.id in on_circle for a in node.args)
    if name in ("circumcenter", "orthocenter") and round_centre \
            and len({a.id for a in node.args}) == 3:
        if name == "circumcenter":
            return {}
        return combine(combine(args[0], args[1]), args[2])
    if any(a is None for a in args):
        return None
    if name == "intersect":
        found = crossing(*args)
        if found is None:
            return None
        return combine(args[0], combine(args[1], args[0], -1), found[0])
    if name == "midpoint":
        return times(Fraction(1, 2), combine(args[0], args[1]))
    if name == "centroid":
        return times(Fraction(1, 3), combine(combine(args[0], args[1]), args[2]))
    if name == "right":
        return turn_right(args[0])
    if name == "left":
        return times(-1, turn_right(args[0]))
    return None


def crossing(a, b, c, d):
    """Fractions (s, t) with a + s(b − a) = c + t(d − c), if they are plain numbers.

    Each arrow gives one equation u·s − v·t = w. Returns None if the fractions
    depend on the shape of the figure (or any of the points isn't linear).
    """
    if any(p is None for p in (a, b, c, d)):
        return None
    u, v, w = combine(b, a, -1), combine(d, c, -1), combine(c, a, -1)
    keys = list({**u, **v, **w})
    rows = [(u.get(k, 0), -v.get(k, 0), w.get(k, 0)) for k in keys]
    for i, (p, q, m) in enumerate(rows):
        for x, y, n in rows[i + 1:]:
            det = p * y - q * x
            if det:
                s, t = (m * y - q * n) / det, (p * n - m * x) / det
                fits = all(f * s + g * t == h for f, g, h in rows)
                return (s, t) if fits else None
    return None


def signed_sum(terms):
    """[(coefficient, label)] -> '½A − RB'."""
    pretty = {Fraction(1, 2): "½", Fraction(1, 3): "⅓", Fraction(2, 3): "⅔",
              Fraction(1, 4): "¼", Fraction(3, 4): "¾"}
    text = ""
    for value, label in terms:
        size = abs(value)
        number = "" if size == 1 else pretty.get(size, str(size) + "·")
        sign = "−" if value < 0 else "+"
        if text:
            text += f" {sign} {number}{label}"
        else:
            text = ("−" if value < 0 else "") + number + label
    return text or "0"


def vector_text(a):
    ordered = sorted(a.items(), key=lambda item: (item[0][1], item[0][0]))
    return signed_sum((v, ("R" if turned else "") + name) for (name, turned), v in ordered)


# ---------- dot and cross products of combinations ----------

def product(u, v, kind, on_circle):
    """Multiply out u·v or u×v into [(coefficient, term)], nothing added up yet."""
    result = []
    for (x, i), a in u.items():
        for (y, j), b in v.items():
            # reduce to a dot or cross product of the unturned arrows
            if i == j:
                form, sign = kind, 1
            elif kind == "dot":      # X·RY = X×Y,  RX·Y = −X×Y
                form, sign = "cross", 1 if j else -1
            else:                    # X×RY = −X·Y, RX×Y = X·Y
                form, sign = "dot", -1 if j else 1
            if form == "cross":
                if x == y:
                    continue
                if y < x:
                    x_, y_, sign = y, x, -sign
                else:
                    x_, y_ = x, y
                term = f"{x_}×{y_}"
            elif x == y:
                term = "r²" if x in on_circle else f"|{x}|²"
            else:
                term = "·".join(sorted((x, y)))
            result.append((sign * a * b, term))
    return result


def collect(pieces):
    """Add up like terms."""
    total = {}
    for value, term in pieces:
        total[term] = total.get(term, 0) + value
    return {term: value for term, value in total.items() if value}


def terms_text(terms):
    return signed_sum((v, k) for k, v in terms.items())


# ---------- the report ----------

class Report:
    def __init__(self, source):
        self.figure = Figure(source)
        self.blocks = []
        self.proofs = []
        self.domain, self.points, self.symbols = self.figure.exact()
        circle = set(self.figure.on_circle)
        self.circle = circle
        self.vectors = {"O": {}} if circle else {}
        for name in self.figure.free + self.figure.on_circle:
            self.vectors[name] = {(name, False): Fraction(1)}
        self._setup()
        for statement in self.figure.statements:
            if statement.kind not in ("define", "show", "prove"):  # nothing to explain
                continue
            try:
                getattr(self, "_" + statement.kind)(statement)
            except GeoError as error:
                raise GeoError(f"line {statement.line}: {error}") from None
            except ZeroDivisionError:
                raise GeoError(f"line {statement.line}: this divides by zero") from None

    def _setup(self):
        lines = ["Every point is an arrow from one fixed origin, so B − A is the arrow from A to B."]
        if self.figure.free:
            lines.append("Free points (anywhere you like): " + ", ".join(self.figure.free))
        if self.circle:
            lines.append(f"On a circle of radius r around the origin O: "
                         f"{', '.join(self.figure.on_circle)}. So |X|² = r² for each of them.")
        if any(w in s.text for s in self.figure.statements for w in ("right(", "left(")):
            lines.append("R means 'turn an arrow 90° right'. Turning left is −R.")
        self.blocks.append(Block("Setup", lines))

    def _value(self, node):
        return point_value(node, self.points, self.domain)

    def _define(self, s):
        name = s.names[0]
        self.points[name] = self._value(s.expr)
        combo = linear(s.expr, self.vectors, self.circle)
        lines = [f"{name} = {s.text}"]
        if isinstance(s.expr, ast.Call):
            args = [ast.unparse(a) for a in s.expr.args]
            description = CONSTRUCTIONS[s.expr.func.id][1].format(*args)
            lines.append(f"In words: {description}.")
        if combo is None:
            self.vectors[name] = {(name, False): Fraction(1)}
            lines.append("This one needs a division, so it is computed with coordinates.")
            lines += self._coordinates(name)
        else:
            self.vectors[name] = combo
            if isinstance(s.expr, ast.Call) and s.expr.func.id == "orthocenter" \
                    and all(ast.unparse(a) in self.circle for a in s.expr.args):
                lines.append("Because O is the circumcentre, the orthocentre is the sum of the corners.")
            if isinstance(s.expr, ast.Call) and s.expr.func.id == "intersect":
                lines += self._crossing(name, s.expr.args)
            inside = self._substituted(s.expr)
            if inside:
                lines.append(f"Putting in what we know: {name} = {inside}")
            lines.append(f"Written out: {name} = {vector_text(combo)}")
        self.blocks.append(Block(f"Build {name}", lines))

    def _crossing(self, name, nodes):
        a, b, c, d = (ast.unparse(n) for n in nodes)
        vectors = [linear(n, self.vectors, self.circle) for n in nodes]
        s, t = crossing(*vectors)
        first = combine(vectors[0], combine(vectors[1], vectors[0], -1), s)
        second = combine(vectors[2], combine(vectors[3], vectors[2], -1), t)
        return [f"A point of line {a}{b} is {a} + s·({b} − {a}); of line {c}{d} it is "
                f"{c} + t·({d} − {c}).",
                f"With s = {s}: {vector_text(first)}",
                f"With t = {t}: {vector_text(second)}",
                f"These are the same arrow, so that point is on both lines: it is {name}."]

    def _substituted(self, node):
        """'½(A + RA − RS) + ½(B − RB + RS)' for a midpoint or centroid of built points."""
        if not (isinstance(node, ast.Call) and node.func.id in ("midpoint", "centroid")
                and all(isinstance(a, ast.Name) for a in node.args)):
            return None
        combos = [self.vectors[a.id] for a in node.args]
        if all(len(c) <= 1 for c in combos):
            return None
        share = "½" if node.func.id == "midpoint" else "⅓"
        return " + ".join(f"{share}({vector_text(c)})" for c in combos)

    def _coordinates(self, name):
        x, y = (str(c).replace("**2", "²") for c in self.points[name])
        if len(x) + len(y) > 160:
            return [f"The coordinates of {name} are too long to be worth reading."]
        return [f"{name} = ( {x} ,  {y} )"]

    def _depends(self, point):
        used = set()
        for coordinate in point:
            for polynomial in (coordinate.numer, coordinate.denom):
                for symbol, degree in zip(self.symbols, polynomial.degrees()):
                    if degree > 0:
                        used.add(symbol)
        movable = self.figure.free + self.figure.on_circle
        return [n for n in movable
                if used & {f"{n}_x", f"{n}_y", f"t_{n}"}], movable

    def _show(self, s):
        point = self._value(s.expr)
        combo = linear(s.expr, self.vectors, self.circle)
        lines = []
        if combo is not None:
            lines.append(f"{s.text} = {vector_text(combo)}")
        elif isinstance(s.expr, ast.Name):
            lines += self._coordinates(s.text)
        used, movable = self._depends(point)
        unused = [n for n in movable if n not in used]
        lines.append("It depends on: " + (", ".join(used) or "nothing"))
        if unused:
            lines.append(f"It does NOT depend on {', '.join(unused)}: move "
                         f"{'it' if len(unused) == 1 else 'them'} anywhere and "
                         f"{s.text} stays put.")
        self.blocks.append(Block(f"Where is {s.text}?", lines))

    def _prove(self, s):
        name = s.expr.func.id
        args = [ast.unparse(a) for a in s.expr.args]
        points = [self._value(a) for a in s.expr.args]
        holds = all(not v for v in claim_values(name, points))
        vectors = [linear(a, self.vectors, self.circle) for a in s.expr.args]
        lines = []
        if name in ("concyclic", "concurrent") or any(v is None for v in vectors):
            lines += self._by_coordinates(name, args, holds)
        else:
            lines += getattr(self, "_say_" + name)(args, vectors)
        if holds and name == "concyclic" \
                and not claim_values("collinear", points[:3])[0]:
            lines.append("Careful: these points are all on one line, so there is no real circle.")
        if holds:
            lines.append("So it is true, wherever the movable points are. ∎")
        else:
            lines.append("So it is FALSE in general. Drag the points in the picture to see it fail.")
        title = CLAIMS[name][1].format(*args)
        self.blocks.append(Block("Prove: " + title, lines, holds))
        self.proofs.append(holds)

    def _by_coordinates(self, name, args, holds):
        idea = {
            "collinear": "Three points are on a line when the cross product of two arrows between them is 0.",
            "perp": "Two arrows are perpendicular when their dot product is 0.",
            "parallel": "Two arrows are parallel when their cross product is 0.",
            "equal_length": "Compare squared lengths, so no square roots are needed: their difference must be 0.",
            "concyclic": "Four points are on one circle when a certain determinant (built from "
                         "x, y and x² + y²) is 0.",
            "concurrent": "Find where the first two lines meet, then check that this point is on the third.",
            "same": "Two points are the same when the arrow between them is 0.",
        }[name]
        result = ("everything cancels and the result is exactly 0."
                  if holds else "the result is not 0.")
        return [idea, "Putting in the coordinates and simplifying exactly (no rounding), " + result]

    def _arrow(self, args, vectors, i, j):
        arrow = combine(vectors[j], vectors[i], -1)
        label = f"{args[j]} − {args[i]}"
        text = vector_text(arrow)
        return arrow, label if text == label else f"{label} = {text}"

    def _expanded(self, pieces):
        """The multiplied-out terms and what remains after adding them up."""
        if not pieces:
            return "each part is an arrow crossed with itself (0), so everything cancels, giving 0"
        raw = signed_sum(pieces)
        left = collect(pieces)
        if not left:
            return f"{raw}. All terms cancel, giving 0"
        return f"{raw}. What is left is {terms_text(left)}, which is not always 0"

    def _multiple(self, u, v):
        """k with v = k·u, if there is one."""
        if not u:
            return None
        key = next(iter(u))
        k = Fraction(v.get(key, 0)) / u[key]
        return k if times(k, u) == v else None

    def _along(self, u, v, first, second, idea):
        k = self._multiple(u, v)
        lines = [idea, first, second]
        if k == 1:
            lines.append("The two arrows are exactly equal, so they point along the same direction.")
        elif k is not None:
            lines.append(f"The second arrow is exactly {k} times the first, "
                         "so they point along the same direction.")
        else:
            lines.append("Their cross product: "
                         + self._expanded(product(u, v, "cross", self.circle)) + ".")
        return lines

    def _say_collinear(self, args, vectors):
        u, first = self._arrow(args, vectors, 0, 1)
        v, second = self._arrow(args, vectors, 0, 2)
        return self._along(u, v, first, second,
                           "Idea: compare the arrows from the first point to the other two.")

    def _say_parallel(self, args, vectors):
        u, first = self._arrow(args, vectors, 0, 1)
        v, second = self._arrow(args, vectors, 2, 3)
        return self._along(u, v, first, second, "Idea: compare the two arrows.")

    def _say_perp(self, args, vectors):
        u, first = self._arrow(args, vectors, 0, 1)
        v, second = self._arrow(args, vectors, 2, 3)
        return ["Idea: perpendicular means the dot product is 0.", first, second,
                "Multiply out the dot product: "
                + self._expanded(product(u, v, "dot", self.circle)) + "."]

    def _say_equal_length(self, args, vectors):
        u, first = self._arrow(args, vectors, 0, 1)
        v, second = self._arrow(args, vectors, 2, 3)
        difference = product(u, u, "dot", self.circle) + \
            [(-value, term) for value, term in product(v, v, "dot", self.circle)]
        return ["Idea: compare squared lengths, |u|² = u·u.", first, second,
                "Subtract the squared lengths: " + self._expanded(difference) + "."]

    def _say_same(self, args, vectors):
        _, line = self._arrow(args, vectors, 0, 1)
        return ["Idea: the arrow between them must be 0.", line]


def to_text(report):
    out = []
    for block in report.blocks:
        mark = {True: "✓ ", False: "✗ ", None: ""}[block.status]
        out.append(mark + block.title)
        out += ["    " + line for line in block.lines]
        out.append("")
    return "\n".join(out)
