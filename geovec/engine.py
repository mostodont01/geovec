"""Parse a figure, compute it exactly or numerically, and explain it.

Every construction is rational (no square roots), so the same code runs on
floats (for the picture) and on elements of a rational function field (for
proofs, where "equals zero" is then an exact test).
"""

import ast
import math
from dataclasses import dataclass, field as dc_field

from sympy import QQ
from sympy.polys.fields import field


class GeoError(Exception):
    pass


# name -> (argument count, description)
CONSTRUCTIONS = {
    "midpoint": (2, "the middle of {0} and {1}"),
    "centroid": (3, "the centroid of {0}{1}{2}"),
    "right": (1, "turned 90° right"),
    "left": (1, "turned 90° left"),
    "foot": (3, "the foot of the perpendicular from {0} to line {1}{2}"),
    "intersect": (4, "where line {0}{1} meets line {2}{3}"),
    "circumcenter": (3, "the centre of the circle through {0}, {1}, {2}"),
    "orthocenter": (3, "where the altitudes of {0}{1}{2} meet"),
}

CLAIMS = {
    "collinear": (3, "{0}, {1}, {2} lie on one line"),
    "perp": (4, "{0}{1} is perpendicular to {2}{3}"),
    "parallel": (4, "{0}{1} is parallel to {2}{3}"),
    "equal_length": (4, "{0}{1} is as long as {2}{3}"),
    "concyclic": (4, "{0}, {1}, {2}, {3} lie on one circle"),
    "concurrent": (6, "lines {0}{1}, {2}{3}, {4}{5} pass through one point"),
    "same": (2, "{0} and {1} are the same point"),
}


@dataclass
class Statement:
    kind: str  # point | circle | define | show | prove | segment | dashed | polygon
    line: int
    names: list = dc_field(default_factory=list)
    expr: object = None
    text: str = ""


def parse(source):
    statements, known, circle = [], set(), False
    for number, raw in enumerate(source.splitlines(), 1):
        text = raw.split("#")[0].strip()
        if not text:
            continue

        def fail(message):
            raise GeoError(f"line {number}: {message}")

        def expression(code):
            try:
                return ast.parse(code.strip(), mode="eval").body
            except SyntaxError:
                fail(f"I can't read '{code.strip()}'")

        def check(node):
            if isinstance(node, ast.Name):
                if node.id not in known:
                    fail(f"'{node.id}' is not defined yet")
            elif isinstance(node, ast.Constant) and type(node.value) is int:
                pass
            elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                check(node.operand)
            elif isinstance(node, ast.BinOp) and isinstance(
                    node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
                check(node.left)
                check(node.right)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id in CONSTRUCTIONS and not node.keywords:
                count = CONSTRUCTIONS[node.func.id][0]
                if len(node.args) != count:
                    fail(f"{node.func.id} needs {count} arguments")
                for arg in node.args:
                    check(arg)
            else:
                fail(f"I don't understand '{ast.unparse(node)}'")

        def add(name):
            if not name.isidentifier():
                fail(f"'{name}' can't be a point name")
            if name in known:
                fail(f"'{name}' is already defined")
            known.add(name)

        word, _, rest = text.partition(" ")
        if word in ("point", "circle"):
            names = rest.replace(",", " ").split()
            if not names:
                fail(f"which points? e.g. '{word} A B C'")
            if word == "circle" and not circle:
                circle = True
                if "O" in known:
                    fail("O is the centre of the circle, use another name")
                known.add("O")
            for name in names:
                add(name)
            statements.append(Statement(word, number, names, text=text))
        elif word in ("segment", "dashed", "polygon") and "=" not in text:
            names = rest.replace(",", " ").split()
            if len(names) < (3 if word == "polygon" else 2):
                fail(f"{word} needs at least {3 if word == 'polygon' else 2} points")
            for name in names:
                if name not in known:
                    fail(f"'{name}' is not defined yet")
            statements.append(Statement(word, number, names, text=text))
        elif word == "show":
            node = expression(rest)
            check(node)
            statements.append(Statement("show", number, expr=node, text=rest.strip()))
        elif word == "prove":
            node = expression(rest)
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in CLAIMS):
                fail("prove what? one of: " + ", ".join(CLAIMS))
            count = CLAIMS[node.func.id][0]
            if len(node.args) != count:
                fail(f"{node.func.id} needs {count} points")
            for arg in node.args:
                check(arg)
            statements.append(Statement("prove", number, expr=node, text=rest.strip()))
        elif "=" in text:
            name, _, code = text.partition("=")
            node = expression(code)
            check(node)
            add(name.strip())
            statements.append(Statement("define", number, [name.strip()], node, code.strip()))
        else:
            fail(f"I don't understand '{text}'")
    return statements


# ---------- coordinates: works for floats and field elements alike ----------

def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def scale(k, p):
    return (k * p[0], k * p[1])


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def cross(p, q):
    return p[0] * q[1] - p[1] * q[0]


def is_zero(value):
    if isinstance(value, float):
        return abs(value) < 1e-9
    return not value


def intersect(a, b, c, d):
    u, v = sub(b, a), sub(d, c)
    denominator = cross(u, v)
    if is_zero(denominator):
        raise GeoError("these two lines are parallel (or a line has only one point)")
    return add(a, scale(cross(sub(c, a), v) / denominator, u))


def foot(p, a, b):
    u = sub(b, a)
    if is_zero(dot(u, u)):
        raise GeoError("a line needs two different points")
    return add(a, scale(dot(sub(p, a), u) / dot(u, u), u))


def circumcenter(a, b, c):
    u, v = sub(b, a), sub(c, a)
    d = 2 * cross(u, v)
    if is_zero(d):
        raise GeoError("three points on one line have no circle through them")
    uu, vv = dot(u, u), dot(v, v)
    return add(a, ((v[1] * uu - u[1] * vv) / d, (u[0] * vv - v[0] * uu) / d))


def construct(name, args):
    if name == "midpoint":
        total = add(args[0], args[1])
        return (total[0] / 2, total[1] / 2)
    if name == "centroid":
        total = add(add(args[0], args[1]), args[2])
        return (total[0] / 3, total[1] / 3)
    if name == "right":
        return (args[0][1], -args[0][0])
    if name == "left":
        return (-args[0][1], args[0][0])
    if name == "foot":
        return foot(*args)
    if name == "intersect":
        return intersect(*args)
    if name == "circumcenter":
        return circumcenter(*args)
    a, b, c = args  # orthocenter: H = A + B + C - 2O
    centre = circumcenter(a, b, c)
    return sub(add(add(a, b), c), add(centre, centre))


def evaluate(node, points, number):
    """Value of an expression: a point (tuple) or a plain number."""
    if isinstance(node, ast.Name):
        return points[node.id]
    if isinstance(node, ast.Constant):
        return number(node.value)
    if isinstance(node, ast.UnaryOp):
        value = evaluate(node.operand, points, number)
        return scale(-1, value) if isinstance(value, tuple) else -value
    if isinstance(node, ast.Call):
        args = [evaluate(a, points, number) for a in node.args]
        if not all(isinstance(a, tuple) for a in args):
            raise GeoError(f"{node.func.id} works on points, not numbers")
        return construct(node.func.id, args)
    a, b = evaluate(node.left, points, number), evaluate(node.right, points, number)
    pa, pb = isinstance(a, tuple), isinstance(b, tuple)
    if isinstance(node.op, (ast.Add, ast.Sub)) and pa == pb:
        if isinstance(node.op, ast.Add):
            return add(a, b) if pa else a + b
        return sub(a, b) if pa else a - b
    if isinstance(node.op, ast.Mult) and not (pa and pb):
        return scale(a, b) if pb else scale(b, a) if pa else a * b
    if isinstance(node.op, ast.Div) and not pb:
        if is_zero(b):
            raise GeoError("division by zero")
        return (a[0] / b, a[1] / b) if pa else a / b
    raise GeoError(f"'{ast.unparse(node)}' mixes points and numbers the wrong way")


def point_value(node, points, number):
    value = evaluate(node, points, number)
    if not isinstance(value, tuple):
        raise GeoError(f"'{ast.unparse(node)}' is a number, not a point")
    return value


def claim_values(name, p):
    """The numbers that must all be zero for the claim to hold."""
    if name == "collinear":
        return [cross(sub(p[1], p[0]), sub(p[2], p[0]))]
    if name == "perp":
        return [dot(sub(p[1], p[0]), sub(p[3], p[2]))]
    if name == "parallel":
        return [cross(sub(p[1], p[0]), sub(p[3], p[2]))]
    if name == "equal_length":
        u, v = sub(p[1], p[0]), sub(p[3], p[2])
        return [dot(u, u) - dot(v, v)]
    if name == "concyclic":
        u, v, w = (sub(q, p[3]) for q in p[:3])
        return [dot(u, u) * cross(v, w) - dot(v, v) * cross(u, w)
                + dot(w, w) * cross(u, v)]
    if name == "concurrent":
        x = intersect(*p[:4])
        return [cross(sub(p[5], p[4]), sub(x, p[4]))]
    return list(sub(p[0], p[1]))


# ---------- the figure ----------

class Figure:
    def __init__(self, source):
        self.statements = parse(source)
        self.free = [n for s in self.statements if s.kind == "point" for n in s.names]
        self.on_circle = [n for s in self.statements if s.kind == "circle" for n in s.names]

    def default_positions(self):
        """Starting places for the movable points, chosen to avoid special cases."""
        spots = [(-2.1, -1.3), (2.4, -1.1), (1.7, 2.3), (-1.6, 1.4), (0.3, -2.6), (3.1, 1.2)]
        angles = [3.7, 5.8, 1.9, 0.5, 2.9, 4.6]
        positions = {}
        for i, name in enumerate(self.free):
            x, y = spots[i % len(spots)]
            k = i // len(spots)
            positions[name] = (x + 0.37 * k, y + 0.23 * k)
        for i, name in enumerate(self.on_circle):
            angle = angles[i % len(angles)] + 0.31 * (i // len(angles))
            positions[name] = (3 * math.cos(angle), 3 * math.sin(angle))
        return positions

    def numeric(self, positions=None):
        """All named points as floats; ones that don't exist here are left out."""
        positions = {**self.default_positions(), **(positions or {})}
        points = {}
        if self.on_circle:
            points["O"] = (0.0, 0.0)
        for s in self.statements:
            if s.kind in ("point", "circle"):
                for name in s.names:
                    x, y = positions[name]
                    if s.kind == "circle":  # snap to the circle of radius 3
                        angle = math.atan2(y, x)
                        x, y = 3 * math.cos(angle), 3 * math.sin(angle)
                    points[name] = (float(x), float(y))
            elif s.kind == "define":
                try:
                    points[s.names[0]] = point_value(s.expr, points, float)
                except (GeoError, KeyError, ZeroDivisionError):
                    pass
        return points

    def exact(self):
        """Points as rational functions of the free coordinates."""
        names = []
        for n in self.free:
            names += [f"{n}_x", f"{n}_y"]
        names += [f"t_{n}" for n in self.on_circle]
        if self.on_circle:
            names.append("r")
        domain, *gens = field(names or ["unused"], QQ)
        symbol = dict(zip(names, gens))
        points = {}
        if self.on_circle:
            points["O"] = (domain(0), domain(0))
        for n in self.free:
            points[n] = (symbol[f"{n}_x"], symbol[f"{n}_y"])
        for n in self.on_circle:
            t, r = symbol[f"t_{n}"], symbol["r"]
            # every point of the circle (but one) is hit by some t
            points[n] = (r * (1 - t * t) / (1 + t * t), r * 2 * t / (1 + t * t))
        return domain, points, symbol
