"""Fake vaults that take a while to build are built once. Each test gets its own copy to change."""

import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest
from vault_keys import protect_copied_key
from vault_world import World, make_world_folder

AT_ONCE = 6  # a run is mostly waiting for other processes to start
SIZE_SIGNAL = "return data.wide('shrout')"


def _after_a_run(world: World, mode: str) -> World:
    assert world.run(mode) == 0
    return world


@pytest.fixture(scope="session")
def world_copy(tmp_path_factory):
    """world_copy(state, folder): a fake setup in one of these states.

    fresh           no run yet
    check, sealed   the toy paper has had one such run, number 1, and it was released
    size-check, size-sealed   the same, with the number of shares as the paper's signal
    """
    built = {}

    def build(state):
        if state == "fresh":
            return make_world_folder(tmp_path_factory.mktemp("fresh"))
        world = copy("fresh", tmp_path_factory.mktemp(state))
        if state.startswith("size-"):
            world.set_signal(SIZE_SIGNAL)
        return _after_a_run(world, state.removeprefix("size-"))

    def copy(state, folder):
        if state not in built:
            built[state] = build(state)
        shutil.copytree(built[state].root, folder, dirs_exist_ok=True)
        world = World(folder, built[state].marks)
        protect_copied_key(world.vault / "gate" / "signing_key")
        return world

    return copy


@pytest.fixture(scope="session")
def at_once():
    """at_once(work, cases): work(case) for every case, several at the same time. Returns {case: result}.

    A test with several cases that each start programs does the starting here, in a module fixture,
    and then looks at one case per test.
    """

    def run(work, cases):
        cases = list(cases)
        with ThreadPoolExecutor(AT_ONCE) as pool:
            return dict(zip(cases, pool.map(work, cases)))

    return run
