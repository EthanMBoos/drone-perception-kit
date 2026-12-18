from perception_kit.sim.run import along, stops


def test_along_follows_the_legs_and_turns_the_short_way():
    poses = [[0, 0, 10, 350, -90], [10, 0, 10, 10, -90], [10, 10, 10, 10, -45]]
    assert along(poses, 5) == [5, 0, 10, 360, -90]
    assert along(poses, 15) == [10, 5, 10, 10, -67.5]
    assert along(poses, 99) == [10, 10, 10, 10, -45]


def test_stops_are_spaced_by_speed_over_rate():
    route = {"speed": 5.0, "rate": 1.0, "poses": [[0, 0, 10, 0, -90], [20, 0, 10, 0, -90]]}
    assert [p[0] for p in stops(route)] == [0, 5, 10, 15, 20]
    assert list(stops(route | {"stops": True})) == route["poses"]
