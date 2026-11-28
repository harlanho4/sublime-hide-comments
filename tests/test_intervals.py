from HideComments.core.intervals import normalize, reconcile, without_overlap


def test_normalize():
    assert normalize([(8, 9), (2, 5), (4, 7), (3, 3)]) == [(2, 7), (8, 9)]


def test_touching():
    assert normalize([(0, 2), (2, 3)]) == [(0, 2), (2, 3)]
    assert normalize([(0, 2), (2, 3)], merge_touching=True) == [(0, 3)]


def test_blocked():
    assert without_overlap([(1, 3), (3, 5), (6, 7)], [(2, 3)]) == [(3, 5), (6, 7)]


def test_restore_only_owned():
    assert reconcile([(1, 3), (10, 20)], [(1, 3)], []) == ([(1, 3)], [], [])


def test_skip_existing_user_fold():
    assert reconcile([(0, 30)], [], [(2, 5), (35, 40)]) == ([], [], [(35, 40)])


def test_merged_fold_is_foreign():
    assert reconcile([(1, 9)], [(1, 3)], []) == ([], [], [])


def test_incremental_refresh():
    assert reconcile([(1, 3), (5, 8)], [(1, 3), (5, 8)], [(5, 8), (10, 12)]) == (
        [(1, 3)], [(5, 8)], [(10, 12)]
    )


def test_empty():
    assert reconcile([], [], []) == ([], [], [])
