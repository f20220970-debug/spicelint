from spicelint.unionfind import UnionFind


def test_union_and_cycle_detection():
    uf = UnionFind()
    assert uf.union("a", "b") and uf.union("b", "c")
    assert uf.connected("a", "c")
    assert not uf.union("a", "c")      # already joined: this edge closes a loop
    assert not uf.connected("a", "z")


def test_long_chain_stays_fast():
    uf = UnionFind()
    for i in range(200_000):
        uf.union(i, i + 1)
    assert uf.connected(0, 200_000)
