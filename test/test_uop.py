"""Week 1 spec for your UOp class. You write uop.py; these tests tell you when it's right.

Interface contract (the only names I assume):
    from uop import UOp, Ops, dtypes
    UOp(op, src: tuple, arg)       # positional, src is a tuple
    UOp.dtype, UOp.shape           # recursive properties, computed from src
    Ops.CONST, Ops.ADD, Ops.MUL, Ops.CMPLT, Ops.STACK, Ops.INDEX
    dtypes.bool, dtypes.i32, dtypes.f32, dtypes.void

Deliberately NOT tested yet (your design decisions, write them down first):
    - bounds: inclusive or half-open? what does MOD do on negatives?
    - cost: what unit?
"""
import pytest
from uop import UOp, Ops, dtypes


def c(v):
    return UOp(Ops.CONST, (), v)


# ---- CONST: dtype comes from the arg -------------------------------------
def test_const_dtypes():
    assert c(3).dtype == dtypes.i32
    assert c(3.0).dtype == dtypes.f32
    assert c(True).dtype == dtypes.bool   # gotcha: bool is a subclass of int in Python


def test_const_is_rank_0():
    assert c(3).shape == ()


# ---- hash consing --------------------------------------------------------
def test_same_inputs_same_object():
    assert UOp(Ops.ADD, (c(1), c(2)), None) is UOp(Ops.ADD, (c(1), c(2)), None)


def test_different_arg_different_object():
    assert c(1) is not c(2)


def test_src_order_matters():
    a, b = c(1), c(2)
    assert UOp(Ops.ADD, (a, b), None) is not UOp(Ops.ADD, (b, a), None)


def test_int_and_float_consts_are_distinct():
    # 1 == 1.0 and hash(1) == hash(1.0) in Python. Your table must not merge them.
    assert c(1) is not c(1.0)
    assert c(1).dtype != c(1.0).dtype


def test_bool_and_int_consts_are_distinct():
    assert c(True) is not c(1)
def test_stuff():
    print(c(True))
    assert c(True) is not c(1)

def test_shared_subgraph_is_one_node():
    x = UOp(Ops.ADD, (c(1), c(2)), None)
    m = UOp(Ops.MUL, (x, UOp(Ops.ADD, (c(1), c(2)), None)), None)
    assert m.src[0] is m.src[1]


# ---- immutability --------------------------------------------------------
def test_cannot_mutate_fields():
    u = c(1)
    for field in ("op", "src", "arg"):
        with pytest.raises(AttributeError):
            setattr(u, field, None)


def test_src_is_a_tuple():
    assert isinstance(UOp(Ops.ADD, (c(1), c(2)), None).src, tuple)


# ---- recursive properties: dtype -----------------------------------------
def test_alu_dtype_follows_sources():
    assert UOp(Ops.ADD, (c(1), c(2)), None).dtype == dtypes.i32
    assert UOp(Ops.MUL, (c(1.0), c(2.0)), None).dtype == dtypes.f32


def test_cmplt_returns_bool():
    assert UOp(Ops.CMPLT, (c(1), c(2)), None).dtype == dtypes.bool


def test_mismatched_dtypes_rejected():
    with pytest.raises(Exception):
        UOp(Ops.ADD, (c(1), c(2.0)), None)

'''    ADD = 1
    MUL = 2
    STACK = 3
    INDEX = 4
    CONST = 5
    CMPLT = 6
    '''
# ---- recursive properties: shape -----------------------------------------
def test_alu_on_rank_0_is_rank_0():
    assert UOp(Ops.ADD, (c(1), c(2)), None).shape == ()


def test_stack_adds_leading_axis():
    assert UOp(Ops.STACK, (c(1), c(2), c(3)), None).shape == (3,)


def test_stack_requires_same_shapes():
    s = UOp(Ops.STACK, (c(1), c(2)), None)
    with pytest.raises(Exception):
        UOp(Ops.STACK, (s, c(3)), None)


def test_index_pops_leading_axis():
    s = UOp(Ops.STACK, (c(1), c(2), c(3)), None)
    assert UOp(Ops.INDEX, (s, c(0)), None).shape == ()

"""Week 1 spec for UOp, rewritten for the shape stage. Drop in as test/test_uop.py.

Contract: from uop import UOp, Ops, dtypes ; UOp(op, src: tuple, arg)
Rejections must raise TypeError or ValueError (not AttributeError, not a bare
Exception), so a crash from a typo in your code can't masquerade as a rejection.

Week-1 rules taken from the syllabus: shapes are rank 0 or rank 1 only, and
ALU ops take rank 0 inputs only. Tests tagged [WEEK1] get deleted in week 5.
Still undecided by you (no tests yet): bounds semantics, cost units.
"""
import gc
import weakref
import pytest
from uop import UOp, Ops, dtypes

BAD = (TypeError, ValueError)


def c(v):
    return UOp(Ops.CONST, (), v)


def stack(*xs):
    return UOp(Ops.STACK, tuple(xs), None)


def add(a, b):
    return UOp(Ops.ADD, (a, b), None)


def index(a, i):
    return UOp(Ops.INDEX, (a, i), None)


# ======================= stage 1: identity (you pass these) =================
def test_same_inputs_same_object():
    assert add(c(1), c(2)) is add(c(1), c(2))


def test_different_arg_different_object():
    assert c(1) is not c(2)


def test_src_order_matters():
    a, b = c(1), c(2)
    assert add(a, b) is not add(b, a)


def test_int_and_float_consts_are_distinct():
    assert c(1) is not c(1.0)


def test_bool_and_int_consts_are_distinct():
    assert c(True) is not c(1)


def test_shared_subgraph_is_one_node():
    m = UOp(Ops.MUL, (add(c(1), c(2)), add(c(1), c(2))), None)
    assert m.src[0] is m.src[1]


def test_cannot_mutate_fields():
    u = c(1)
    for field in ("op", "src", "arg", "dtype", "shape"):
        with pytest.raises(AttributeError):
            setattr(u, field, None)


def test_src_is_a_tuple():
    assert isinstance(add(c(1), c(2)).src, tuple)


def test_unreferenced_node_is_collected():
    # your table must not keep nodes alive on its own
    u = add(c(1), c(2))
    r = weakref.ref(u)
    del u
    gc.collect()
    assert r() is None


# ======================= stage 2: dtype (you pass these) ====================
def test_const_dtypes():
    assert c(3).dtype == dtypes.i32
    assert c(3.0).dtype == dtypes.f32
    assert c(True).dtype == dtypes.bool


def test_alu_dtype_follows_sources():
    assert add(c(1), c(2)).dtype == dtypes.i32
    assert UOp(Ops.MUL, (c(1.0), c(2.0)), None).dtype == dtypes.f32


def test_cmplt_is_bool_for_any_matching_sources():
    assert UOp(Ops.CMPLT, (c(1), c(2)), None).dtype == dtypes.bool
    assert UOp(Ops.CMPLT, (c(1.0), c(2.0)), None).dtype == dtypes.bool


def test_mismatched_dtypes_rejected():
    with pytest.raises(BAD):
        add(c(1), c(2.0))


# ======================= stage 3: shape (the ones to work on) ===============
# one rule per test, ordered easiest first
def test_const_shape_is_empty_tuple():
    assert c(3).shape == ()


def test_alu_on_scalars_has_empty_shape():
    assert add(c(1), c(2)).shape == ()
    assert UOp(Ops.CMPLT, (c(1), c(2)), None).shape == ()


def test_stack_of_scalars_gets_leading_axis():
    assert stack(c(1), c(2), c(3)).shape == (3,)


def test_stack_of_one_is_still_an_axis():
    assert stack(c(1)).shape == (1,)


def test_stack_dtype_follows_sources():
    assert stack(c(1), c(2)).dtype == dtypes.i32
    assert stack(c(1.0), c(2.0)).dtype == dtypes.f32


def test_stack_rejects_mixed_dtypes():
    with pytest.raises(BAD):
        stack(c(1), c(2.0))


def test_stack_rejects_mixed_shapes():
    with pytest.raises(BAD):
        stack(stack(c(1), c(2)), c(3))


def test_stack_rejects_empty():
    with pytest.raises(BAD):
        UOp(Ops.STACK, (), None)


def test_index_pops_leading_axis():
    assert index(stack(c(1), c(2), c(3)), c(0)).shape == ()


def test_index_dtype_follows_stacked_values():
    assert index(stack(c(1.0), c(2.0)), c(0)).dtype == dtypes.f32


def test_index_rejects_scalar_source():
    with pytest.raises(BAD):
        index(c(5), c(0))


def test_alu_rejects_rank_1_inputs():  # [WEEK1] syllabus: ALU ops must be rank 0
    s = stack(c(1), c(2))
    with pytest.raises(BAD):
        add(s, s)


def test_stack_rejects_rank_2_result():  # [WEEK1] syllabus: rank <= 1 this week
    s = stack(c(1), c(2))
    with pytest.raises(BAD):
        stack(s, s)


# ======================= stage 4: bad nodes must never be cached ============
def test_rejected_dtype_node_is_not_cached():
    # if you store before validating, the second call hits the cache and "succeeds"
    for _ in range(2):
        with pytest.raises(BAD):
            add(c(1), c(2.0))


def test_rejected_shape_node_is_not_cached():
    for _ in range(2):
        with pytest.raises(BAD):
            stack(stack(c(1), c(2)), c(3))