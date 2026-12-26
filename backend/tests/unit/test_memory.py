"""Place memory: forming, refreshing, capacity, fading, giving up, forgetting, and its senses."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.organisms import memory as mem
from app.organisms.memory import DANGER, EMPTY, FOOD, FORMED, KIND, STRENGTH, X, Y
from app.simulation.geometry import Geometry

PLANE = Geometry(1000.0, 1000.0, wrap=False)
TORUS = Geometry(1000.0, 1000.0, wrap=True)
RADIUS = 30.0


def remember(store, row, x, y, kind=FOOD, tick=0, geometry=PLANE):
    mem.record(store, np.array([row]), np.array([x]), np.array([y]), kind, tick, RADIUS, geometry)


def kinds(store, row=0):
    return store[row, :, KIND].astype(int).tolist()


# -- forming ------------------------------------------------------------------------------
def test_a_newborn_remembers_nothing():
    store = mem.blank(3, 4)
    assert store.shape == (3, 4, 5)
    assert not store.any()
    assert mem.describe(store[0], 10.0, 10.0, 0, PLANE) == []


def test_an_experience_takes_the_first_empty_slot():
    store = mem.blank(2, 3)
    remember(store, 1, 100.0, 200.0, tick=7)
    assert kinds(store, 1) == [FOOD, EMPTY, EMPTY]
    assert store[1, 0].tolist() == [100.0, 200.0, 1.0, FOOD, 7.0]
    assert not store[0].any()  # the other organism is untouched
    remember(store, 1, 400.0, 400.0, tick=9)
    assert kinds(store, 1) == [FOOD, FOOD, EMPTY]


def test_an_experience_near_a_remembered_place_refreshes_it_and_moves_it():
    store = mem.blank(1, 3)
    remember(store, 0, 100.0, 100.0, tick=1)
    store[0, 0, STRENGTH] = 0.4
    remember(store, 0, 120.0, 100.0, tick=50)  # 20 u away: the same patch
    assert kinds(store) == [FOOD, EMPTY, EMPTY]
    assert store[0, 0].tolist() == [120.0, 100.0, 1.0, FOOD, 50.0]
    remember(store, 0, 151.0, 100.0, tick=60)  # 31 u from the moved place: another one
    assert kinds(store) == [FOOD, FOOD, EMPTY]


def test_kinds_do_not_merge_and_the_nearest_of_two_places_is_refreshed():
    store = mem.blank(1, 4)
    remember(store, 0, 100.0, 100.0, FOOD)
    remember(store, 0, 105.0, 100.0, DANGER)  # same spot, another kind: its own memory
    assert kinds(store) == [FOOD, DANGER, EMPTY, EMPTY]
    remember(store, 0, 140.0, 100.0, FOOD)  # 40 u from the first food place: a second one
    store[0, :, STRENGTH] = 0.5
    remember(store, 0, 122.0, 100.0, FOOD, tick=3)  # 22 u from one, 18 u from the other
    assert store[0, 2].tolist() == [122.0, 100.0, 1.0, FOOD, 3.0]
    assert store[0, 0, STRENGTH] == 0.5


def test_a_full_memory_replaces_its_weakest_entry():
    store = mem.blank(1, 3)
    for i, strength in enumerate((0.9, 0.2, 0.6)):
        remember(store, 0, 100.0 + 200.0 * i, 50.0)
        store[0, i, STRENGTH] = strength
    remember(store, 0, 900.0, 900.0, DANGER, tick=5)
    assert kinds(store) == [FOOD, DANGER, FOOD]
    assert store[0, 1].tolist() == [900.0, 900.0, 1.0, DANGER, 5.0]


def test_many_organisms_are_recorded_in_one_pass():
    store = mem.blank(5, 2)
    rows = np.array([0, 2, 4])
    x, y = np.array([1.0, 2.0, 3.0]), np.array([4.0, 5.0, 6.0])
    mem.record(store, rows, x, y, FOOD, 11, RADIUS, PLANE)
    assert store[rows, 0, X].tolist() == [1.0, 2.0, 3.0]
    assert store[rows, 0, Y].tolist() == [4.0, 5.0, 6.0]
    assert not store[[1, 3]].any()
    nobody = np.empty(0, dtype=np.int64)
    mem.record(store, nobody, np.empty(0), np.empty(0), FOOD, 12, RADIUS, PLANE)
    assert (store[:, :, FORMED] <= 11).all()


def test_a_place_is_the_same_place_across_the_edge_of_a_wrapped_world():
    store = mem.blank(1, 2)
    remember(store, 0, 995.0, 500.0, geometry=TORUS)
    remember(store, 0, 5.0, 500.0, tick=4, geometry=TORUS)  # 10 u away through the edge
    assert kinds(store) == [FOOD, EMPTY]
    assert store[0, 0, X] == 5.0
    flat = mem.blank(1, 2)
    remember(flat, 0, 995.0, 500.0)
    remember(flat, 0, 5.0, 500.0)  # 990 u away on a plane
    assert kinds(flat) == [FOOD, FOOD]


# -- fading, giving up, forgetting --------------------------------------------------------
def test_memories_fade_by_a_fixed_share_and_are_forgotten_when_weak():
    store = mem.blank(1, 2)
    remember(store, 0, 100.0, 100.0)
    for _ in range(10):
        mem.fade(store, decay=0.1, forget_below=0.05)
    assert store[0, 0, STRENGTH] == pytest.approx(0.9**10)
    ticks = math.ceil(math.log(0.05) / math.log(0.9))  # 29 ticks to fall under 0.05
    for _ in range(ticks - 10 - 1):
        mem.fade(store, 0.1, 0.05)
    assert kinds(store) == [FOOD, EMPTY]
    mem.fade(store, 0.1, 0.05)
    assert not store.any()  # erased whole: the slot is free again


def test_an_empty_slot_stays_empty_and_no_decay_keeps_everything():
    store = mem.blank(2, 2)
    remember(store, 0, 1.0, 1.0)
    before = store.copy()
    mem.fade(store, decay=0.0, forget_below=0.05)
    assert np.array_equal(store, before)


def test_only_a_fruitless_visit_weakens_a_food_memory():
    store = mem.blank(4, 2)
    for row in range(4):
        remember(store, row, 100.0, 100.0)
        remember(store, row, 100.0, 100.0, DANGER)
    x = np.array([110.0, 110.0, 400.0, 110.0])  # the third organism is far from the place
    y = np.full(4, 100.0)
    fruitless = np.array([True, False, True, True])  # the second one sees food
    mem.give_up(store, x, y, fruitless, RADIUS, 0.25, PLANE)
    assert store[:, 0, STRENGTH].tolist() == [0.75, 1.0, 1.0, 0.75]
    assert store[:, 1, STRENGTH].tolist() == [1.0, 1.0, 1.0, 1.0]  # danger is not given up


# -- senses -------------------------------------------------------------------------------
def read(store, x, y, heading=0.0, reach=60.0, geometry=PLANE):
    n = store.shape[0]
    return mem.senses(
        store,
        np.full(n, x),
        np.full(n, y),
        np.full(n, heading),
        np.full(n, reach),
        RADIUS,
        geometry,
    )


def test_no_memory_reads_as_silence():
    assert not read(mem.blank(3, 4), 500.0, 500.0).any()
    assert mem.senses(mem.blank(0, 4), *(np.empty(0),) * 4, RADIUS, PLANE).shape == (0, 6)
    assert not read(mem.blank(2, 0), 1.0, 1.0).any()


def test_the_strongest_food_memory_is_pointed_to():
    store = mem.blank(1, 3)
    remember(store, 0, 500.0, 700.0)  # to the left of an organism heading along x
    remember(store, 0, 800.0, 500.0)  # straight ahead of it
    store[0, 0, STRENGTH] = 0.3
    sin, cos, strength = read(store, 500.0, 500.0, heading=0.0)[0, :3]
    assert (sin, cos, strength) == pytest.approx((0.0, 1.0, 1.0))  # the stronger one, dead ahead
    store[0, 1, STRENGTH] = 0.1
    sin, cos, strength = read(store, 500.0, 500.0, heading=0.0)[0, :3]
    assert (sin, cos, strength) == pytest.approx(
        (1.0, 0.0, 0.3), abs=1e-12
    )  # now the one to the left
    # the bearing is relative to where the organism is heading
    sin, cos, _ = read(store, 500.0, 500.0, heading=math.pi / 2)[0, :3]
    assert (sin, cos) == pytest.approx((0.0, 1.0), abs=1e-12)


def test_being_at_the_place_gives_strength_without_a_bearing():
    store = mem.blank(1, 2)
    remember(store, 0, 500.0, 500.0)
    assert read(store, 510.0, 500.0)[0, :3].tolist() == [0.0, 0.0, 1.0]
    sin, cos, strength = read(store, 540.0, 500.0)[0, :3]  # 40 u away: outside the place
    assert (sin, cos, strength) == pytest.approx((0.0, -1.0, 1.0), abs=1e-12)  # behind it


def test_the_nearest_danger_is_felt_by_how_close_and_how_fresh_it_is():
    store = mem.blank(1, 3)
    remember(store, 0, 530.0, 500.0, DANGER)
    remember(store, 0, 500.0, 590.0, DANGER)
    remember(store, 0, 500.0, 505.0, FOOD)
    out = read(store, 500.0, 500.0, reach=60.0)[0]
    assert out[3:] == pytest.approx((0.0, 1.0, 0.5), abs=1e-12)  # 30 u ahead of 60: half
    store[0, 0, STRENGTH] = 0.5
    assert read(store, 500.0, 500.0)[0, 5] == pytest.approx(0.25)
    assert read(store, 500.0, 500.0, reach=30.0)[0, 3:].tolist() == [0.0, 0.0, 0.0]  # out of reach
    assert read(store, 100.0, 100.0)[0, 3:].tolist() == [0.0, 0.0, 0.0]


def test_a_remembered_place_is_sensed_through_the_edge_of_a_wrapped_world():
    store = mem.blank(1, 1)
    remember(store, 0, 950.0, 500.0, geometry=TORUS)
    sin, cos, _ = read(store, 50.0, 500.0, geometry=TORUS)[0, :3]
    assert (sin, cos) == pytest.approx((0.0, -1.0), abs=1e-12)  # 100 u behind, through the edge
    sin, cos, _ = read(store, 50.0, 500.0, geometry=PLANE)[0, :3]
    assert (sin, cos) == pytest.approx((0.0, 1.0), abs=1e-12)  # 900 u ahead on a plane


# -- the inspector's view -----------------------------------------------------------------
def test_describe_lists_what_is_stored_strongest_first():
    store = mem.blank(1, 4)
    remember(store, 0, 100.0, 100.0, FOOD, tick=10)
    remember(store, 0, 400.0, 100.0, DANGER, tick=30)
    store[0, 0, STRENGTH] = 0.42
    report = mem.describe(store[0], 100.0, 140.0, 50, PLANE)
    assert [entry["kind"] for entry in report] == ["danger", "food"]
    assert report[1] == {
        "slot": 0,
        "kind": "food",
        "x": 100.0,
        "y": 100.0,
        "strength": 0.42,
        "formed": 10,
        "age": 40,
        "dx": 0.0,
        "dy": -40.0,
        "distance": 40.0,
    }
    # in a wrapped world the way there is the short one, through the edge
    far = mem.blank(1, 1)
    remember(far, 0, 990.0, 500.0, geometry=TORUS)
    assert mem.describe(far[0], 10.0, 500.0, 0, TORUS)[0]["dx"] == -20.0
    assert mem.describe(far[0], 10.0, 500.0, 0, PLANE)[0]["dx"] == 980.0


# -- invariants ---------------------------------------------------------------------------
experience = st.tuples(
    st.integers(0, 5),  # organism
    st.floats(0.0, 1000.0),
    st.floats(0.0, 1000.0),
    st.sampled_from([FOOD, DANGER]),
)


@settings(max_examples=60, deadline=None)
@given(st.lists(experience, max_size=60), st.integers(1, 5), st.booleans())
def test_the_store_stays_well_formed_whatever_happens(events, slots, wrap):
    geometry = TORUS if wrap else PLANE
    store = mem.blank(6, slots)
    for tick, (row, x, y, kind) in enumerate(events):
        mem.give_up(
            store, np.full(6, x), np.full(6, y), np.ones(6, dtype=bool), RADIUS, 0.2, geometry
        )
        mem.fade(store, 0.05, 0.1)
        remember(store, row, x, y, kind, tick, geometry)
        strength, kind_now = store[:, :, STRENGTH], store[:, :, KIND]
        assert ((kind_now == EMPTY) == (strength == 0.0)).all()  # empty means no strength
        assert (strength[kind_now != EMPTY] >= 0.1).all()  # nothing weaker than the threshold
        assert (strength <= 1.0).all()
        assert set(np.unique(kind_now)) <= {EMPTY, FOOD, DANGER}
        assert store[row, :, STRENGTH].max() == 1.0  # what just happened is remembered
        # two memories of one kind are never the same place
        for organism in range(6):
            for k in (FOOD, DANGER):
                held = store[organism][store[organism, :, KIND] == k]
                for i in range(len(held)):
                    for j in range(i + 1, len(held)):
                        apart = geometry.distance(held[i, X], held[i, Y], held[j, X], held[j, Y])
                        assert apart > RADIUS
        out = read(store, x, y, geometry=geometry)
        assert np.isfinite(out).all()
        assert (np.abs(out) <= 1.0 + 1e-12).all()


# -- who has memory ---------------------------------------------------------------------------
def test_marking_spreads_evenly_over_founders_and_needs_no_random_draw():
    ids = np.arange(200)
    for share in (0.1, 0.25, 0.5, 0.9):
        chosen = mem.marked(ids, share)
        assert abs(int(chosen.sum()) - share * 200) <= 2
        # any stretch of consecutive founders holds very nearly the same share
        for start in range(0, 100_000, 997):
            window = mem.marked(np.arange(start, start + 100), share)
            assert abs(int(window.sum()) - share * 100) <= 3
        assert np.array_equal(chosen, mem.marked(ids, share))  # the same ids, the same answer
    assert mem.marked(ids, 1.0).all()
    assert mem.marked(np.empty(0, dtype=np.int64), 0.5).shape == (0,)


def test_a_larger_share_marks_everyone_a_smaller_one_did():
    ids = np.arange(500)
    assert (mem.marked(ids, 0.6) | ~mem.marked(ids, 0.3)).all()
