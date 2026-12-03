# geovec

Geometry by computing with vectors, with the steps explained. Describe a figure,
ask it to prove something, and drag the points to see it hold.

```
uv run geovec                                       # the app
uv run geovec --text geovec/examples/1-treasure.geo # explanation in the terminal
```

## Writing a figure

| Line | Meaning |
|---|---|
| `point A B C` | free points |
| `circle A B C` | points on one circle centred at the origin `O` |
| `M = midpoint(A, B)` | build a point (also `A + B - C`, `2 * A / 3`) |
| `polygon A B C` | draw a closed shape (replaces the automatic outline) |
| `segment A M`, `dashed A M` | draw a solid or dashed line |
| `show M` | where is it, and what does it depend on? |
| `prove collinear(A, B, C)` | prove or disprove |

Constructions: `midpoint(A,B)`, `centroid(A,B,C)`, `right(v)`, `left(v)` (90° turns),
`foot(P,A,B)`, `intersect(A,B,C,D)`, `circumcenter(A,B,C)`, `orthocenter(A,B,C)`.

Claims: `collinear(A,B,C)`, `perp(A,B,C,D)`, `parallel(A,B,C,D)`,
`equal_length(A,B,C,D)`, `concyclic(A,B,C,D)`, `concurrent(A,B,C,D,E,F)`, `same(A,B)`.

## How it proves things

Every construction is rational, so coordinates are exact fractions of polynomials
and "equals zero" is an exact test. Special positions (for example three free
points that happen to be on a line) are not treated separately.

Steps are written with vectors when the points are built from sums, midpoints and
90° turns, intersections of such lines at a fixed fraction, or are the orthocentre /
circumcentre of points on `circle`. With other intersections, feet, `concyclic` and `concurrent`, the explanation only states the
method and the result.

Not supported yet: angle bisectors, incircles, tangents, angles, given conditions
such as "AB = AC".

## Tests

```
QT_QPA_PLATFORM=offscreen uv run pytest
```
