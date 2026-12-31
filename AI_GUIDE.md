# EVO 0.1 — coding-agent language guide

## Contract

Write only the implemented syntax listed below. Use the smallest clear, correct program. Prefer native EVO aggregations when they accurately express the intended work. Run the program and test expected outputs. Proposed instructions are not accepted as language features until implemented and tested.

## Lexical conventions

- Source files use UTF-8. Names are ASCII letters, digits and underscore, with a letter/underscore first.
- Indent blocks with four spaces (other consistent space indent widths are accepted); no tabs. End block headers with a colon. Newlines separate statements. No semicolons or multiline expressions.
- Comments start with `#`. Strings use single or double quotes and Python-style literal escapes. Use `+` for concatenation of strings, not interpolation.
- Integers use Python arbitrary-precision integers; floats use Python floating-point. Boolean literals: `true`, `false`; absent value: `null`.
- Reserved: fn, print, null, true, false, and, or, not, if, else, elif, for, in, while, break, continue, return, raise, import, it, const. Python reserved words are also disallowed as identifiers. Names starting with two underscores or `_evo_` are disallowed.
- Do not use chained comparisons; write `a<b and b<c`. Operators generally have Python semantics, with `..` and `?:` extensions. Boolean operators use Python short-circuit and truth-value behavior.

## Expressions

```evo
x=5
x+=2
x++
x--
xs=[10,20,30]
m={"a":1,"b":2}
print xs[0]
print xs[1:3]
print m["a"]
print "hello "+"world"
print x>0?1:0
```

- Numeric operators: + - * / // % **; comparison: == != < <= > >=; membership: in; logical: and or not. Use parentheses for clarity. Exponentiation is right-associative. `!` is accepted as unary negation but `not` is the canonical spelling. For compound statements, `x++` and `x--` return no value.
- `a..b` is a half-open ascending range, meaning range(a,b).
- Ternary `condition?yes:no` evaluates only the selected branch.
- Indexing uses zero-based Python indices; negative indices and simple slices work.
- Maps: strings/numbers and other Python-hashable keys. Lists and maps are mutable.
- No assignment to a subscript or field in this release. Use `xs.append(x)` for appending.

## Control flow

```evo
for i in 5:
    print i
for i in 2..5:
    print i
for x in [1,2,3]:
    print x
while x>0:
    x--
if x==0:
    print "zero"
elif x<0:
    print "negative"
else:
    print "positive"
```

An integer as a for-loop iterable means 0 through n-1 (empty for n<=0). Ranges and ordinary iterables are also supported. Loop variables follow Python scope. Break and continue work inside loops.

## Functions

```evo
fn add(a,b)=>a+b
fn abs_value(x):
    if x<0:
        return -x
    return x
print add(2,3)
```

Function declarations support positional parameter names and a single expression after `=>`, or an indented statement suite with return. No default parameters, keyword arguments, annotations or forward declarations. Names use Python-style lexical scopes; no explicit global/nonlocal declarations. Names can be reassigned like Python. No static typing or const semantics yet. Avoid shadowing standard library names.

## Collections: implicit item expressions

Inside the following collection operations only, `it` is the current item. Each operation evaluates independently and preserves order. Avoid nested implicit-item expressions when they would require access to an outer item.

| EVO | Meaning |
|---|---|
| `xs.len` | Number of elements |
| `xs.sum` | Sum of collection (0 for empty numeric collection) |
| `xs.map(it*2)` | New list of transformed values |
| `xs.filter(it>0)` | New list of matching values |
| `xs.count(it>0)` | Count matching values |
| `xs.sum(it*it)` | Sum transformed values, without a temporary list |
| `xs.sum(it*it if it>0)` | Guarded fused aggregation: sum only transformed matching values |

Example:

```evo
orders=[{"price":10,"paid":true},{"price":5,"paid":false}]
print orders.sum(it["price"] if it["paid"])
```

Ordinary Python-backed list methods such as append are currently available. For portable EVO examples, avoid relying on unspecified host-specific attributes or methods.

## Standard utilities

| Operation | Usage |
|---|---|
| Print | `print a,b` (space-separated, newline) |
| Math | `abs(x)`, `min(xs)`, `max(xs)`, `round(x)`, `sum(xs)`, `len(xs)`, `sorted(xs)`, `range(n)` |
| Text files | `read_text(path)`, `write_text(path,text)` (UTF-8; overwrites on write) |
| JSON | `json.read(path)`, `json.write(path,value)`, `json.parse(text)`, `json.stringify(value)` |
| Conversion | `int(x)`, `float(x)`, `str(x)`, `bool(x)` |
| Math module | `import math`; `math.sqrt(x)` and other Python math operations |
| Errors | `raise "message"` |

The runtime currently relies on ordinary Python types and built-in functions. Top-level print renders true, false and null in EVO form; nested collection display uses Python formatting.

## Explicitly not supported

Do not emit `const` declarations, ambiguous BASIC equality with `=`, class declarations, explicit lambda syntax, function type annotations, f-strings, general comprehensions, async/await, try/catch, arbitrary import, standalone modules, or indexed writes. No source-level GUI, HTTP server or database API. These are future design candidates.

## Agent validation loop

1. Read this guide and the task.
2. Write canonical EVO using implemented features only.
3. Run `python evo.py check program.evo`.
4. Run `python evo.py run program.evo` with expected inputs for trusted code.
5. Correct any compiler or runtime errors. Record the total attempts, generated tokens and elapsed time.
6. Compare outputs with an independent reference. Report any unsupported feature rather than inventing working syntax.

You do not need to retrain a language model to attempt this process. A specification, examples and execution feedback are sufficient to test in-context learning. Actual model proficiency must be measured, not assumed.
