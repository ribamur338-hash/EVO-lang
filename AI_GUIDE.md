# EVO 0.36 — coding-agent language guide

## Contract

Write only the implemented syntax listed below. Use the smallest clear, correct program. Prefer native EVO aggregations when they accurately express the intended work. Run the program and test expected outputs. Proposed instructions are not accepted as language features until implemented and tested.

## Public development benchmark (0.18)

Run `python -m evo_bench.runner manifest` to inspect the frozen development
corpus and `python -m evo_bench.runner prompt positive_sum evo --guide` to see
a problem statement without reference tests or solutions. The public cases
and references are separate files. The development set is authored alongside
EVO; it is not an independent/held-out evaluation. See evo_bench/README.md.

String substring counts are not the implicit-item `.count(predicate)`.
For a nonempty literal needle, use `text.split(needle).len-1` for the
nonoverlapping count, including zero matches.

## Null coalescing and streaming checkpoints (0.17)

    default(x,y)=x??y
    print default(null,7)
    print default(0,7)

`x??y` evaluates x once and returns it unless it is exactly null. Only then
does it evaluate y. False, zero and empty values are returned unchanged.
Exceptions propagate (use !? explicitly for error recovery). Right-associative;
precedence below or, above !?, above ternary. Parenthesize for mixed cases.
Available in the data profile and standalone compiler.

    python evo.py stream file.evo --profile data
    python evo.py syntax-fix file.evo --max-edits 3

Use `evo_stream.Stream(data=True).feed(chunk)` to check LF-committed lines as
text arrives, and `finish()` once to validate remaining text and policy. A
checkpoint is complete (syntax valid at that boundary), pending (open
suite/try handler), or invalid (stop, revise and restart). Pending does not
certify earlier code or future validity. Partial physical lines are buffered;
data policy runs at finalization only. No execution or dependencies. The
implementation reuses committed line tokens and recompiles the prefix at each checkpoint, not a general
incremental parser or token mask. 64 KiB and 256 lines maximum; LF/CRLF separators only.

Syntax repair defaults to one insertion; opt into 2 or 3 with --max-edits.
Only a unique minimum set of colon insertions that validates the entire file
is accepted; ambiguity, budget exhaustion (512 checks), other syntax faults
or selected-policy violations cause refusal. Review before --apply.

## Finite constrained menu and syntax repair (0.16)

Create a JSON request such as:

    {"prefix":"solve(xs)=","suffixes":["xs.sum","sum(xs)","xs.len","xs.sum("],"reference":"solve(xs)=xs.sum"}

    python evo.py constrain request.json --profile data
    python evo.py constrain request.json --profile data --emitted

Requires optional tiktoken. The compiler checks prefix+suffix, without running
the code or loading dependencies. Optional reference requires equal generated
AST, source lines, imports, exports and tests; without it valid suffixes may
represent different behavior. The optional profile rejects data-policy
violations. C101 reference mismatch, C102 duplicate suffix.
The report includes accepted (sorted by emitted suffix token count, then whole
source token count), rejected and nodes. Node zero is the root; a node is
[terminal candidate index or null, {token ID: child node index}]. A client
can use evo_constrain.mask(report, emitted_ids) to get allowed IDs and a
terminal index. Stop only when terminal is not null (index 0 is valid).
An invalid path has no permitted IDs and no terminal. Use the exact named
tokenizer and decode suffix bytes separately from the fixed prefix; suffix
token count may differ from whole-source token count due to BPE boundaries.
An empty suffix is allowed only if the prefix itself passes validation.
No live model or unrestricted grammar-constrained decoder is implemented:
only the finite supplied suffix menu is constrained. Test before using any
candidate; policy and syntax are not a security or correctness proof.

    python evo.py syntax-fix file.evo --profile data
    python evo.py syntax-fix file.evo --apply

Preview one unique missing colon on a recognized block header with an
existing indented body. The complete candidate must pass validation. Refuses
multiple unresolved errors, already-valid input, ambiguous insertions, and
policy violations when the profile is selected. Does not read dependencies
or run source; --apply explicitly writes only the entry file. Test after review.

## Compact functions and token optimizer (0.15)

    add(a,b=2)=a+b
    print add(3)

The short declaration is equivalent to `fn add(a,b=2)=>a+b` for untyped
expression functions. Defaults, lexical scope, recursion and module exports
follow named-function semantics. Use `fn` for block bodies and type contracts.
A call-shaped left hand side followed by = now declares a function; it is not
a writable call target. Parameters must be names with optional defaults.

    python evo.py optimize file.evo
    python evo.py optimize file.evo --json
    python evo.py optimize file.evo --apply

Requires optional tiktoken. The optimizer searches existing syntax variants
(spacing, parentheses, quotes, not/!, increment, simple collection/range
aliases, compact functions), preserving the generated Python AST, original
source-line mapping, exports/imports and native tests. It accepts a candidate
only if neither o200k_base nor cl100k_base increases and at least one falls.
Preview is default; --apply changes only the entry file. It never executes
source or loads dependencies. Source cap 128 KiB; --max-checks defaults to 512
(range 1..4096). Local search, not a global minimum, model-token measurement,
or equivalence proof for arbitrary source/host introspection. Review and test.

## Candidate gate and process limits (0.14)

    python evo.py validate - --profile data
    python evo.py limit file.evo --json
    python evo.py limit file.evo --test --wall 3 --cpu 2 --memory 128 --output 65536

The gate accepts a file or stdin (-), returns compact JSON with ok and errors
(each [line, code, message]), and uses the actual compiler rather than the
approximate EBNF. Without --profile data it checks syntax only, and never
loads local dependencies. S101 syntax, S102 excessive parser nesting;
P-series data-policy diagnostics. Use --plain for low-token text feedback. This is post-generation validation, not
token-level constrained decoding. A successful gate does not imply correctness.

The Linux-only limit command applies the data profile in a fresh process with
wall-clock seconds, CPU seconds, address-space MiB and per-stream output bytes.
Defaults 3/2/128/65536; source cap 256 KiB. Reaching the output cap is failure.
Memory allocation errors caught by EVO source need not stop it immediately;
the address-space limit still applies. No OS filesystem/network sandbox,
no security guarantee. Unsupported systems fail closed. Trusted code only.

## Compact reference and restricted data profile (0.13)

Use `python evo.py guide` for the short agent reference, and `python evo.py spec`
for JSON lexer/precedence/type/policy facts. grammar.ebnf describes the
hand-written source parser; contextual constraints and compiler validation
remain authoritative. It does not generate a parser or certify constrained decoding.

    python evo.py audit file.evo
    python evo.py run file.evo --profile data
    python evo.py test file.evo --profile data

The audit is nonexecuting and inspects the emitted AST (including function
bodies, except code removed by compiler literal folding). The profile blocks
all imports, unexpected AST forms, unapproved attributes, and names outside
the explicit builtins/utilities or syntactic bindings. Runtime executes only
the body, with a reduced builtins namespace and in-memory json/csv/rx proxies.
It does not load source dependencies. A name bound in another scope may pass
the lexical audit yet raise at runtime; it cannot fall back to a removed host
builtin. See spec for the precise allowlists. No filesystem/network capability
is exposed through the documented data-profile APIs. Diagnostics: P101 import,
P102 unavailable name, P103 unavailable attribute, P104 unsupported AST form.
Ordinary run and compile remain unchanged and unrestricted.

**Not a sandbox or security guarantee.** There is no operating-system
isolation, time/memory limit, or proof against all Python/runtime attacks.
Run trusted code only; use external isolation for untrusted agents.

## Lexical conventions

- Source files use UTF-8. Names are ASCII letters, digits and underscore, with a letter/underscore first.
- Indent blocks with four spaces (other consistent space indent widths are accepted); no tabs. End block headers with a colon. Newlines separate statements. No semicolons or multiline expressions.
- Comments start with `#`. Strings use single or double quotes and Python-style literal escapes. Use `+` for concatenation of strings, not interpolation.
- Integers use Python arbitrary-precision integers; floats use Python floating-point; literal overflow is rejected. Boolean literals: `true`, `false`; absent value: `null`.
- Reserved: fn, print, null, true, false, and, or, not, if, else, elif, for, in, while, break, continue, return, raise, import, it, const, try, catch, finally, assert, throws, test. Python reserved words are also disallowed as identifiers. Names starting with two underscores or `_evo_` are disallowed.
- Chained comparisons are rejected; write `a<b and b<c`. Operators generally have Python semantics, with `..` and `?:` extensions. Boolean operators use Python short-circuit and truth-value behavior.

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

- Numeric operators: + - * / // % **; comparison: == != < <= > >=; membership: in; logical: and or not. Use parentheses for clarity. Exponentiation is right-associative. `!` is accepted with the same precedence as logical negation, but `not` is the canonical spelling. For compound statements, `x++` and `x--` return no value.
- `a..b` is a half-open ascending range, meaning range(a,b).
- Ternary `condition?yes:no` evaluates only the selected branch. Null fallback `x??y` evaluates y only if x is null.
- Indexing uses zero-based Python indices; negative indices and simple slices work.
- Maps: strings/numbers and other Python-hashable keys. Lists and maps are mutable.
- Indexed targets support `=`, `+=`, `-=`, `*=`, `/=`, `++`, `--` on lists and maps (including nested subscripts), rooted at a variable name. For example, `m["a"][0]++`. Negative list indices work; map assignment may create a key, but augmented assignment requires an existing entry. Slice and field assignment are not supported. Use `xs.append(x)` for appending.

## Local modules (0.9)

In the same directory as the entry point, create `pricing.evo`:

```evo
rate=2
fn cost(x)=>x*rate
```

Then in `main.evo`:

```evo
import pricing as p
print p.cost(5)
```

Run `python evo.py run main.evo`. Local imports must be top-level and use a
single identifier; file extensions, paths and dotted package names are not
supported. The loader checks dependencies before execution and caches each
module by name for that execution. Cycles are errors. Only direct top-level
function and variable declarations whose names do not start with underscore
are exported; imported aliases and test names are not exports. Assignments
inside control-flow blocks alone do not declare exports. Access exports with
`p.cost` or `p["cost"]`; use bracket access for names that overlap canonical
EVO collection operations (for example `p["sum"](x)`). Module bindings are
read-only, but exported lists/maps may be mutated through aliases. The
`math` name remains reserved for the built-in Python math module. The compiler
embeds the dependency graph into standalone output; no source files are
needed to run that output. Native tests run only in the entry file, not its
dependencies. Imports execute trusted code and are not isolation.

## Numeric arrays (0.6)

Use native scalars, vectors (one-dimensional lists) and rectangular matrices (lists of equal-length rows of numbers). Values must be finite integers or floats, not booleans. Arrays are validated before an operation; ragged, higher-rank or incompatible inputs raise runtime errors. No NumPy dependency is required.

| EVO | Meaning |
|---|---|
| `a@b` | Vector dot product, matrix-vector/vector-matrix product, or matrix multiplication |
| `a.*b` | Elementwise product of equal-shaped arrays, or scalar multiplication on either side |
| `a.T` | Transpose matrix; new copy of vector; unchanged scalar |
| `a.shape` | Shape list: scalar [], vector [n], matrix [rows,cols] |

`@` and `.*` have the same precedence and left association as multiplication. Ordinary `*` remains numeric multiplication or Python-style repetition; no implicit array broadcasting except scalars. Matrix multiplication contracts matching inner dimensions and does not mutate operands. Empty vector dot empty vector is 0. The empty list represents a vector of length 0, so transposing a nonzero-row, zero-column matrix is rejected (its transposed shape cannot be represented). Matrix products with zero output columns produce empty rows.

Integer-only products and sums are exact. When a float participates, products and dot-product accumulations use the exact binary rational inputs, rounding once to float; unrepresentable finite results raise overflow. This may cost execution time compared to numerical libraries. It is not a BLAS or tensor engine. Use parentheses for clarity.

## Ordered set algebra

The four binary operators accept iterables of hashable items and return new duplicate-free lists. They use Python equality (true and 1 are equal). Neither operand is mutated. Maps iterate keys; strings iterate characters. Unhashable items or noniterable operands raise runtime errors. These are collection operators, not integer bitwise operators.

| EVO | Meaning |
|---|---|
| `a\|b` | Union: left items, then new right items |
| `a&b` | Intersection: common items in left order |
| `a\b` | Difference: left items not in right |
| `a^b` | Symmetric difference: left-only, then right-only |

All preserve first occurrence. Precedence, high to low: arithmetic and ranges, intersection/difference (same level), symmetric difference, union, comparisons, logical operators. Operators at the same level associate left-to-right. Use parentheses in complex expressions. Backslash is a dedicated set-difference operator outside string literals; it does not change arithmetic subtraction.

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

## Error recovery and native tests (0.8)

```evo
fn number(s)=>int(s)!?0

try:
    raise "invalid input"
catch message:
    print message
finally:
    print "done"

test conversion:
    assert number("12")==12
    assert number("bad")==0
    throws int("bad")
```

- `expression!?fallback` evaluates the left expression once; if it raises an ordinary exception, evaluate and return the fallback once. A successful null, false or zero is not an error. Fallback errors propagate; the operator catches exceptions, not null values. Precedence is below logical or and ??, above ternary ?:, right-associative. Use it deliberately; a broad fallback can hide bugs.
- `try:` requires a single optional `catch:` or `catch name:`, followed by an optional `finally:`; at least one handler is required. All ordinary Python exceptions are caught, not process-control exceptions such as KeyboardInterrupt/SystemExit. Named catch binds the text of the exception to a normal variable. `finally` executes even if an exception or return leaves the try body. No typed catches or try-else yet.
- `assert condition` or `assert condition,message` checks truthiness. A false condition raises an EVO assertion error with original source line; optional message is evaluated only on failure. Assertions remain enabled even with Python optimization.
- `throws expression` succeeds when evaluation raises an ordinary exception; raises an assertion error if it returns normally. It does not check the exception type.
- `test name:` declares a unique top-level test. Run `python evo.py test path.evo` to execute all declared tests in source order. The runner reports each pass/fail, continues after ordinary failures, and exits nonzero if any fail or no tests exist. The program's top-level code executes once before the tests, so keep setup explicit and avoid unwanted side effects. Test functions have fresh locals but may share mutable global state. Running/compiling an ordinary program declares but does not execute test blocks; check validates their syntax. Uncaught runtime errors in the CLI identify the original EVO source line where available.

## Functions

```evo
fn add(a,b)=>a+b
fn abs_value(x):
    if x<0:
        return -x
    return x
print add(2,3)
fn scale(n=2)=>x=>x*n
double=scale()
print double(5)
fn apply(f,x)=>f(x)
print apply(x=>x+1,4)
```

Function declarations (including the compact untyped expression form) support positional parameter names, trailing defaults and a single expression after `=>`, or an indented statement suite with return. Defaults are evaluated once, left to right, at definition time; mutable defaults are shared between invocations. Prefer immutable defaults, or use null and allocate a new list/map in the body. Required parameters cannot follow optional ones. No keyword arguments or forward declarations. Optional named-function types are described below.

Anonymous expression functions use `x=>expression` for one parameter, `(x,y)=>expression` for multiple and `()=>expression` for none. Their parameters have no defaults. Functions are first-class values: store them, pass them, return them, or call them. Arrow bodies extend through the expression until a delimiter; parenthesize functions when calling immediately (e.g. `(x=>x+1)(4)`) or using as operands or conditional branches. Closures have Python-style lexical scope and late binding of captured names. There are no explicit global/nonlocal declarations. Avoid shadowing standard library names or creating closures over implicit `it` when you intend to capture each separate item; use named parameters instead.

Existing implicit-item methods do NOT automatically invoke function values: use `xs.map(f(it))` rather than `xs.map(f)` to transform with a callback. No comprehensive static typing or const semantics yet.

## Optional function contracts and inference (0.11)

Use prefix type names to annotate named function parameters and/or the return:

```evo
fn int add(int a,int b=2)=>a+b
fn str label(str name)=>"Item: "+name
fn num scale(num x,n=2)=>x*n
fn fn make(int n)=>x=>x*n
print add(4)
```

Return annotation precedes the function name; parameter annotations precede
parameter names. An omitted annotation leaves the corresponding value dynamic.
Use only these types:

| Type | Accepted values |
|---|---|
| int | Exact integers, not booleans |
| float | Exact floating-point values, not integers |
| num | int or float, not booleans |
| str | String |
| bool | Boolean |
| list | List (element types not checked) |
| map | Map (key/value types not checked) |
| null | Null only |
| fn | Callable |
| any | Any value |

No implicit conversion, no typed variables, generics, union types or anonymous
function annotations. A typed function checks arguments (including defaults)
before executing its body, then checks the result, including implicit null on
fallthrough. Defaults still evaluate at definition time; their runtime type
is checked when used in a call. A mismatch raises an ordinary TypeError and
can be caught with `!?` or `try/catch`. Untyped functions are not wrapped.
Annotations do not guarantee finiteness of floats. Existing names such as int
remain valid as ordinary variable names where the grammar expects a name.

Run `python evo.py lint file.evo` before execution. The optional `--json`
flag returns an array of diagnostics with file, line, code and message (for
syntactically valid input); nonzero exit means diagnostics or syntax errors.
Plain output is more token-efficient for agents. The linter does not execute
the program or its imported modules. It resolves known exported signatures
and values through local imports, including alias and constant bracket access.
Within named functions it only uses previously known module alias facts when
the alias has a single syntactic binding and is not shadowed. It does not infer
arbitrary dynamic attributes or general cross-module state.

| Code | Static diagnostic |
|---|---|
| E101 | Known argument type incompatible with a declared parameter |
| E102 | Known call has wrong positional arity |
| E103 | Incompatible explicit or straight-line implicit return |
| E104 | Known default value incompatible with a declared parameter |
| E105 | Addition of known incompatible built-in types |
| E106 | Module member is not a public export |

Analysis tracks literals, simple assignments, some arithmetic/comparisons and
direct named functions/signatures along straight-line statements. It clears
facts after uncertain control flow, and does not analyze callback bodies,
conditional branches, short-circuit RHS or unknown/dynamic member calls.
Dynamic values are not errors. Lint has limited coverage and is not a proof
of correctness, so run tests. Use `check` for syntax only. Runtime enforcement
is independent of lint. Literal boolean ternaries and left-hand boolean
logic may be folded before execution; unselected branches are still parsed.

## Assisted repairs (0.12)

Use `python evo.py lint file.evo --hints` for concise guidance with each
diagnostic. `--json` includes a hint and optional candidate edit
(receiver, old, new) for module-member spelling errors. Do not treat an
edit suggestion as proof of the intended behavior.

    python evo.py fix file.evo
    python evo.py fix file.evo --apply

The first command only previews a diff. The second explicitly writes the
entry file, preserving line endings, UTF-8 BOM and file mode. The planner
only considers a unique public export one edit (insertion, deletion,
substitution or adjacent transposition) away from an unknown dot member.
It matches exact lexer tokens on the original line, excludes comments and
strings, refuses multiple matching occurrences, and rejects a replacement
that creates new diagnostics or does not eliminate the target issue.
It refuses bracket edits and names intercepted by collection syntax.
Dependencies must be selected independently. A zero exit status means
the proposed/resulting source has no detected static diagnostics; it does
not attest to runtime correctness. Syntax errors or unresolved diagnostics
return nonzero. No candidate code executes during lint or fix. Preview
and test before applying; only run trusted source.

## Collections: implicit item expressions

Inside the following collection operations only, `it` is the current item. Each operation evaluates independently and preserves order. Avoid nested implicit-item expressions when they would require access to an outer item.

| EVO | Meaning |
|---|---|
| `xs.len` | Number of elements |
| `xs.sum` | Sum of collection (0 for empty numeric collection) |
| `xs.map(it*2)` | New list of transformed values |
| `xs.filter(it>0)` | New list of matching values |
| `xs.count(it>0)` | Count matching values |
| `xs.any(it>0)` | True if any item matches; false on empty input |
| `xs.all(it>0)` | True if every item matches; true on empty input |
| `xs.group(it[0])` | Map keys to lists of original items in input order |
| `xs.stats` | Map: count, sum, min, max and mean in one traversal |
| `xs.stats(it*2 if it>0)` | Stats of transformed matching items |
| `xs.freq` | Map from items to occurrence counts |
| `xs.freq(it[0] if it.len>0)` | Count projected keys of matching items |
| `xs.asc` / `xs.desc` | New list, stable ascending / descending order |
| `xs.asc(it[0])` / `xs.desc(it[0])` | Stable sorting by a key, returning original items |
| `xs.unique` / `xs.unique(it[0])` | Keep first original item for each distinct item/key |
| `xs.find(it>0)` | First matching item, or null if no match |
| `xs.zip(ys)` | New list of pairs, stopping at the shorter input |
| `xs.flat` | New list with immediate nested lists flattened one level; nonlists retained |
| `xs.sum(it*it)` | Sum transformed values, without a temporary list |
| `xs.sum(it*it if it>0)` | Guarded fused aggregation: sum only transformed matching values |

Example:

```evo
orders=[{"price":10,"paid":true},{"price":5,"paid":false}]
print orders.sum(it["price"] if it["paid"])
```

`any` and `all` short-circuit and evaluate predicates at most once per visited item. `group` evaluates each key once, preserves first-seen key order and item order, returns an empty map for empty input, and requires hashable keys. Missing fields or invalid keys propagate runtime errors. Only the canonical method names are implemented: do not use `by`, `groupBy`, `group_by`, `some`, `exists`, or `every`.

Stats accepts finite integers or floats, not booleans. It accumulates integer-only sums exactly; if any float is seen, it accumulates exact binary rational values then rounds the sum once to a float. Mean is a float; an unrepresentable result raises overflow. Empty input returns count 0, sum 0, and null min/max/mean. `freq` requires hashable keys, preserves first-seen key order, and returns an empty map for empty input. Both support bare access, or a projection with an optional `if` guard (predicate evaluated before projection). No aliases for these operations are implemented. The exact stats accumulator may trade execution speed for accuracy; no speedup is claimed.

Ordering returns new lists without changing the source. Comparisons use Python-compatible key ordering; incompatible keys raise a runtime error. Equal keys retain input order in both directions. `unique` uses hashable keys and Python equality (e.g. true and 1 are equal); lists/maps can be deduplicated using a hashable projection. `find` short-circuits, returns null on no match, and also returns null if the first matching item is null. It is an implicit-item predicate operation, not a string substring index. These operations produce empty lists or null on empty input, and projections are evaluated once per visited item. Only these canonical spellings are native; do not use alternate method aliases.

Zip accepts one explicit iterable argument (not an implicit-item expression); pairs are two-element lists, and the result is empty if either input is empty. Flat expands list items one level, preserving nested lists beyond that level, strings, maps and other scalars unchanged. Both return new lists and preserve order.

Ordinary Python-backed list methods such as append are currently available. For portable EVO examples, avoid relying on unspecified host-specific attributes or methods.

## Text and CSV (0.7)

| EVO | Meaning |
|---|---|
| `text~pattern` | Boolean: any regex match in text |
| `rx.scan(text,pattern)` | List of full, nonoverlapping matching substrings |
| `rx.replace(text,pattern,replacement)` | Replace all matches with literal text |
| `csv.parse(text,sep)` | Parse header-based CSV into list of maps |
| `csv.read(path,sep)` | Read UTF-8 CSV file (optional BOM) |
| `csv.stringify(rows,columns,sep)` | Serialize maps to CSV text |
| `csv.write(path,rows,columns,sep)` | Write UTF-8 CSV after validation |

Regex uses Python regular-expression syntax and Unicode behavior. `~` has comparison precedence and cannot be chained with comparisons. `rx.scan` returns the full match even if there are capture groups, and [] if nothing matches. Replacement is literal: dollar signs and backslashes have no special replacement meaning. Strings use normal EVO escapes; double the backslash in a source string to pass one backslash to a regex. Malformed patterns raise an EVO runtime error. Run only trusted patterns and inputs; pathological regexes may consume excessive time.

CSV delimiter defaults to comma. Header names must be nonempty and unique; each record must have exactly the declared number of fields. Quoted commas, doubled quotes, and embedded newlines are supported. Blank physical records are ignored; empty files and header-only files return []. Every parsed cell is a string, including empty cells (use int/float conversion explicitly). `csv.stringify` and `csv.write` accept an optional list of column names (otherwise use first row's key order), followed by an optional delimiter; use null for inferred columns with a custom delimiter. Every row must have exactly these keys. Strings are preserved, finite numbers are converted to text, booleans become true/false, and null becomes an empty cell. CSV is not a typed serialization format. Empty rows without columns produce an empty string. Output uses CRLF line endings; files are overwritten only after successful validation. Malformed CSV and mismatched row widths raise runtime errors. CSV output is raw data, not sanitized for spreadsheet formulas.

## Standard utilities (0.10)

| EVO | Meaning |
|---|---|
| `fold(xs,0,(a,x)=>a+x)` | Left fold with explicit initial value; callback receives accumulator and current item |
| `chunks(xs,3)` | A new list of consecutive lists of up to 3 items |
| `partition(xs,x=>x>0)` | Two lists: matching items, then nonmatching items |
| `clamp(x,0,10)` | Constrain a numeric value to inclusive bounds |

Fold and partition require callable arguments, consume an ordinary iterable in order, and invoke the callback exactly once per visited item. Fold returns the initial value unchanged on empty input; partition returns [[],[]]. Callback exceptions propagate. Chunks accepts ordinary iterables and a strictly positive integer size (not bool); creates new shallow lists, includes the final short group, and returns [] on empty input. Clamp requires finite integers/floats, not booleans, with lower bound <= upper bound; it returns an input or bound without rounding. These utilities do not themselves mutate inputs. Use only these canonical names.

### Algorithm utilities (0.19)

- `gcd(a,b)`, `lcm(a,b)`: nonnegative greatest common divisor / least common multiple; gcd(0,0)=0; lcm with zero=0. Signed integers accepted.
- `factorial(n)`: nonnegative integer factorial; factorial(0)=1.
- `isprime(n)`: integer primality; false for n<2. `primes(n)`: ascending primes strictly below nonnegative integer n.
- `base(x,b)`: signed integer to lowercase string in radix 2..36; no prefix; zero is "0".
- `reverse(x)`: reversed shallow list copy or string (Unicode code points, not grapheme clusters).
- `scan(xs,initial,(a,x)=>a+x)`: list of successive left-fold accumulators, excluding initial; callback once per item in order, [] for empty input. Results hold accumulator references, not deep copies.

Integer utilities reject booleans and floats. Utilities do not mutate inputs themselves; callbacks may. Large inputs can exhaust resources. No sandbox.

### Reusable algorithm primitives (0.24)

- `apply(f,args)`: invoke a callable once with a list of positional arguments, including an empty list. No keywords; callback errors propagate.
- `rotate(xs,k)`: shallow list copy or string rotated left by k; negative k rotates right. Integer k (not bool), wraps modulo length. Empty input stays empty. Strings use Unicode code points.
- `runs(xs,(a,b)=>predicate)`: eager list of consecutive groups; every adjacent pair is tested once in order, and a falsey result starts a new group. Empty iterable gives []; elements are shared, not deep copied.
- `spans(xs,p=bool)`: maximal truthy/predicate-matching runs as zero-based half-open [start,end) pairs; single pass, predicate once per item.
- `diff(xs)`: adjacent current-minus-previous differences of finite int/float values (not bool); exact integers, rounded once for mixed/float pairs, overflow raises; empty/singleton -> [].
- `windows(xs,n)`: overlapping complete windows as independent shallow lists, positive integer n; no partial windows.
- `rle(xs)`: consecutive equal values as [first_value,count] pairs, comparing adjacent items, supports unhashable elements.

- `median(xs)`: nonempty list of finite int/float values, not bool; always returns float, averaging the two middle values for even lengths. May overflow for unrepresentable floats.
- `dist2(a,b)`: squared Euclidean distance of equal-length finite numeric lists, not bool. Empty vectors give 0. Integer-only results are exact; mixed floats use exact binary rational intermediates and round once, with possible float overflow.
- `occurs(text,needle)`: literal nonoverlapping string substring count; empty needle gives len(text)+1. Neither argument is a regex.
- `pow(a,b,m)`: Python's built-in modular power (integer arguments, nonzero modulus; negative exponents require an inverse). Two-argument pow follows Python semantics. Not a cryptographic constant-time guarantee.

All are available in the data profile and standalone compilation. No new grammar; inputs are not mutated by the utilities, although user callbacks may mutate objects. Eager scans/groups use linear extra memory.

### Streaming and numeric algorithms (0.27)

- `fib(n)`: exact Fibonacci number, F(0)=0, F(1)=1, nonnegative integer n; fast doubling uses O(log n) big-integer arithmetic steps (not O(log n) bit time).
- `digits(n,b=10)`: most-significant-first integer digits of nonnegative n in radix 2..36; zero yields [0]. Reject bool/float.
- `prod(xs)`: finite numeric iterable, empty gives 1; exact integer or binary-rational accumulation, final float rounding if floats occur; rejects bool/nonfinite, possible float overflow.
- `scanmax(xs,init,(a,v)=>step)`: maximum of successive left-fold values excluding init, nonempty iterable required. Compares as produced, keeps first on ties; no stored prefix list. Comparable accumulators; a mutable accumulator can change later, so not an exact substitute for max(scan(...)) with mutation.
- `guardfold(xs,init,step,valid)`: fold, testing valid(accumulator) once after every update; returns null on first falsey result and stops before consuming another item. Otherwise final accumulator (init if empty). A successful null accumulator is also null. Initial value is not tested.
- `maxrun(xs,(a,b)=>predicate)`: maximum length of consecutive run, zero if empty; `runheads(xs,predicate)`: first item of each consecutive run (empty -> []). Both use the same adjacent original-pair order and truthiness as runs, even when the previous item was not retained. maxrun stores no groups, runheads stores only output heads; references, not deep copies.
- Existing `isprime` now uses small-prime division and deterministic Miller–Rabin for n below 2**64, with exact trial division fallback beyond that bound for candidates not rejected by witnesses. Large inputs can still be slow; not constant-time cryptography. `primes` marks odd candidates only, halving sieve flag storage.

All new functions are available in the data profile and standalone compiler. No grammar changes. Callback exceptions propagate; utilities do not themselves mutate inputs. Memory claims exclude input/output and any callback-produced objects.

### Existing standard utilities


| Operation | Usage |
|---|---|
| Print | `print a,b` (space-separated, newline) |
| Math | `abs(x)`, `min(xs)`, `max(xs)`, `round(x)`, `sum(xs)`, `len(xs)`, `sorted(xs)`, `range(n)` |
| Text files | `read_text(path)`, `write_text(path,text)` (UTF-8; overwrites on write) |
| CSV | `csv.read(path)`, `csv.parse(text)`, `csv.write(path,rows)`, `csv.stringify(rows)` |
| Regex | `text~pattern`, `rx.scan(text,pattern)`, `rx.replace(text,pattern,replacement)` |
| JSON | `json.read(path)`, `json.write(path,value)`, `json.parse(text)`, `json.stringify(value)` |
| Conversion | `int(x)`, `float(x)`, `str(x)`, `bool(x)` |
| Math module | `import math`; `math.sqrt(x)` and other Python math operations |
| Errors | `raise "message"` |

The runtime currently relies on ordinary Python types and built-in functions. Top-level print renders true, false and null in EVO form; nested collection display uses Python formatting.

## Explicitly not supported

Do not emit `const` declarations, ambiguous BASIC equality with `=`, class declarations, Python `lambda` spelling, colon-style function annotations, f-strings, general comprehensions, async/await, typed catches, arbitrary Python imports, package imports, field assignment, or slice assignment. No keyword arguments, anonymous function blocks, defaults on anonymous arrows, source-level GUI, HTTP server or database API. These are future design candidates.

## Agent validation loop

1. Read this guide and the task.
2. Write canonical EVO using implemented features only.
3. Run `python evo.py check program.evo` and optionally `python evo.py lint program.evo`.
4. Run `python evo.py run program.evo` with expected inputs for trusted code.
5. Correct any compiler or runtime errors. Record the total attempts, generated tokens and elapsed time.
6. Compare outputs with an independent reference. Report any unsupported feature rather than inventing working syntax.

You do not need to retrain a language model to attempt this process. A specification, examples and execution feedback are sufficient to test in-context learning. Actual model proficiency must be measured, not assumed.

### Search and partial ordering (0.28)

indexof(xs,v) first index or -1 (list/string); bsearch(xs,v) first index or -1, bounds(xs,v) half-open equal range (ascending lists, unchecked). top(xs,k,key=null,largest=true) stable ordered partial selection; merge(a,b,...) stable sorted merge (ascending inputs).

Supply top options positionally; key is a function or null, k is a nonnegative integer. k=0 consumes nothing; ties preserve input order. For bsearch/bounds, values must have consistent ascending comparison/equality. bounds returns identical insertion indices if absent. merge accepts zero or more ascending iterables and keeps duplicates. No sorted-input validation or mutation. Matrix @ uses exact scaled integer arithmetic with one final float rounding per dot; mixed inputs may require more temporary memory.

### Graph algorithms (0.29)

Graphs: directed adjacency map g={vertex:[neighbors]}, int/string vertices; missing keys are sinks. bfs(g,s),dfs(g,s) visit order; hops(g,s) reachable distances by edge count; shortpath(g,s,t) minimum-hop path or null; toposort(g) order or cycle error. dijkstra(g,s) reachable minimum costs; weighted adjacency {vertex:[[neighbor,nonnegative_integer_weight],...]}.

All six validate the entire graph, even unreachable edges; vertices must be
exact integers or strings (not bool), adjacency values lists. No mutation.
Absent starting vertices are isolated; missing neighbor keys are sinks.
Use both directions explicitly for undirected graphs. Duplicate edges and
self-loops are permitted except that cycles make toposort fail.
BFS/DFS follow neighbor list order; DFS is iterative preorder.
hops includes s:0 and only reachable vertices. shortpath includes both
endpoints, returns [s] when s=t, and chooses the first discovered shortest
path on ties. dijkstra uses an exact integer heap, accepts zero weights,
rejects negative, float and boolean weights, and does not return paths.
toposort includes all keys and implicit sinks; initially ready keys follow
map-key order then first-seen implicit nodes; newly ready vertices follow
edge order. Empty graph gives []. Runtime depends on graph size and integer
bit lengths. For JSON round trips prefer string vertex IDs.

### Dynamic programming and combinatorics (0.30)

DP/combinatorics: comb(n,k),perm(n,k) exact counts; memo(f,limit=128) cache pure function (hashable args, null unlimited); lis(xs) strict increasing subsequence length (finite numeric list); lcs(a,b) common subsequence length, editdist(a,b) Levenshtein distance (two lists or two strings); subsetsum(xs,target) boolean exact subset; knapsack(items,capacity) maximum value, items [weight,value] once each. Counts, weights, values, target/capacity nonnegative ints.

comb/perm return zero for k>n and one for k=0. memo returns an LRU-cached
callable; limit=0 disables caching, null is unbounded, otherwise nonnegative
integer entries fitting a machine index (overflow otherwise); top-level argument types distinguished, hashable arguments
required when caching. Only pure functions should be cached; outputs are
shared references, exceptions not cached. Recursive calls must go via the
cached binding:

    f(n)=n<2?n:f(n-1)+f(n-2)
    f=memo(f,null)

Use fib(n) instead for actual Fibonacci numbers. Memoization does not remove
recursion limits and may retain objects. No concurrency/sandbox guarantee.
lis returns a length, not items; strictly increasing, noncontiguous, empty 0.
lcs and editdist use Unicode code points for strings and element equality for
lists; lcs is noncontiguous; editdist costs 1 for insert/delete/substitute,
0 for equality (no transposition shortcut). Both require operands of same
container type and use bit-parallel strings with at most 256 distinct
characters in the shorter operand, otherwise rolling-row DP.
subsetsum uses each nonnegative integer at most once; target 0 is true.
knapsack counts each [weight,value] item once, including zero-weight items;
returns maximum total value, not selected items. All integers exclude bool.
Large target/capacity is reduced using GCD and sparse states when appropriate.
Sparse states may grow exponentially; no resource-limit guarantee.

### Lean guidance and compiler reuse (0.31)

Use `python evo.py guide --style lean --task "Compute the sum of a list."`
for a shorter optional task-cued reference. It is not a new syntax or a guarantee
of model comprehension. In evo_bench.trials, --guide-style lean and
--repair-style lean-escalating are independent, opt-in variants; retry prompts
are frozen before running. Defaults remain quick/legacy. Stream retains lexical
records for committed physical lines but still reparses/checks every prefix, and
finish runs the full validator. Ordinary no-local-import execution reuses the
checked code object; data policy and local-module loading remain unchanged.

### Evaluator evidence and exact streaming reductions (0.32)

Stats and dist2 align finite binary floats in one scaled integer accumulator,
retaining exact results and one final float rounding; integer results stay exact.
The external candidate CLI requires matching passed smoke and complete review
reports bound to image/source fingerprint. See evo_bench/SAFETY_032.md; reports
are not authenticated, and no security certification or actual isolation test
is implied. Local data/limit remains trusted-only, not a sandbox.
