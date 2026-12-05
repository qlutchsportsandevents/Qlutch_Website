"""A full 6-over box-cricket match, with the scorecard worked out by hand beforehand.

This is the "golden scorecard" pattern (after danielflower/cricket-scorer, MIT). When
real Qlutch matches are exported from CricHeroes, add one file per match beside this.
"""

from scoring import End, ResultKind, WicketType, match_result, result_text
from scoring.scorecard import dismissal_text, overs_text
from scoring.state import InningsEnd

from .helpers import Sim

W = WicketType


def play_first_innings(s: Sim) -> None:
    # Over 1, b1
    s.ball(1, bowler="b1")
    s.four()
    s.wide()
    s.ball(0)
    s.ball(2)
    s.out(W.CAUGHT, fielders=("b5",))  # a2
    s.ball(1)  # a3
    # Over 2, b2
    s.six(bowler="b2")
    s.no_ball(1)
    s.four()  # a1, free hit
    s.leg_bye(1)
    s.ball(0)
    s.ball(1)
    s.ball(2)
    # Over 3, b3
    s.run_out(1, player="a1", end=End.STRIKER, fielders=("b4",), bowler="b3")
    s.ball(0)  # a4
    s.out(W.BOWLED)  # a4
    s.four()  # a5
    s.ball(1)
    s.ball(1)
    # Over 4, b1: a maiden to a3
    s.dots(6, bowler="b1")
    # Over 5, b4
    s.six(bowler="b4")  # a5
    s.wide(4, boundary=True)
    s.bye(2)
    s.out(W.LBW)  # a5
    s.ball(3)  # a6
    s.ball(1)  # a3
    s.four()  # a6
    # Over 6, b2
    s.ball(2, bowler="b2")  # a3
    s.retire(W.RETIRED_HURT, "a3")
    s.ball(1)  # a7
    s.out(W.CAUGHT, fielders=("b2",))  # a6, caught and bowled
    s.ball(0)  # a3 returns: nobody else is left
    s.four()
    s.ball(1)


def test_first_innings_scorecard():
    s = Sim()
    play_first_innings(s)
    inn = s.innings(1)
    assert inn.complete
    assert inn.end_reason is InningsEnd.OVERS_COMPLETE
    assert (inn.runs, inn.wickets, overs_text(inn.legal_balls)) == (61, 5, "6")

    batting = {
        p: (b.runs, b.balls, b.fours, b.sixes, dismissal_text(b)) for p, b in inn.batters.items()
    }
    assert batting == {
        "a1": (7, 4, 1, 0, "run out (b4)"),
        "a2": (6, 4, 1, 0, "c b5 b b1"),
        "a3": (19, 18, 1, 1, "not out"),
        "a4": (0, 2, 0, 0, "b b3"),
        "a5": (11, 5, 1, 1, "lbw b b4"),
        "a6": (7, 3, 1, 0, "c & b b2"),
        "a7": (1, 1, 0, 0, "not out"),
    }
    assert inn.batters["a3"].returned
    assert list(inn.batters) == ["a1", "a2", "a3", "a4", "a5", "a6", "a7"]

    x = inn.extras
    assert (x.wides, x.no_balls, x.byes, x.leg_byes, x.penalties, x.total) == (6, 1, 2, 1, 0, 10)

    bowling = {
        p: (b.legal_balls, b.runs, b.wickets, b.maidens, b.dots, b.wides, b.no_balls)
        for p, b in inn.bowlers.items()
    }
    assert bowling == {
        "b1": (12, 9, 1, 1, 8, 1, 0),
        "b2": (12, 23, 1, 0, 4, 0, 1),
        "b3": (6, 7, 1, 0, 2, 0, 0),
        "b4": (6, 19, 1, 0, 2, 1, 0),
    }
    assert inn.fielding["b5"].catches == 1
    assert inn.fielding["b2"].catches == 1
    assert inn.fielding["b4"].run_outs_direct == 1

    assert [
        (f.number, f.runs, f.player, overs_text(f.legal_balls)) for f in inn.fall_of_wickets
    ] == [
        (1, 8, "a2", "0.5"),
        (2, 26, "a1", "2.1"),
        (3, 26, "a4", "2.3"),
        (4, 45, "a5", "4.3"),
        (5, 56, "a6", "5.3"),
    ]

    stands = [(set(p.batters), p.runs, p.balls, p.ended_by_wicket) for p in inn.partnerships]
    assert stands == [
        ({"a1", "a2"}, 8, 5, 1),
        ({"a1", "a3"}, 18, 8, 2),
        ({"a3", "a4"}, 0, 2, 3),
        ({"a3", "a5"}, 19, 12, 4),
        ({"a3", "a6"}, 10, 4, None),  # ended by the retirement, not a wicket
        ({"a6", "a7"}, 1, 2, 5),
        ({"a7", "a3"}, 5, 3, None),
    ]

    assert [(o.score, o.wickets_total) for o in inn.overs] == [
        (9, 1),
        (25, 1),
        (32, 3),
        (32, 3),
        (53, 4),
        (61, 5),
    ]
    assert [o.marks for o in inn.overs] == [
        ["1", "4", "1wd", "0", "2", "W", "1"],
        ["6", "nb1", "4", "1lb", "0", "1", "2"],
        ["1+W", "0", "W", "4", "1", "1"],
        ["0"] * 6,
        ["6", "5wd", "2b", "W", "3", "1", "4"],
        ["2", "1", "W", "0", "4", "1"],
    ]
    assert inn.deliveries[8].mark == "nb1"
    assert inn.deliveries[9].free_hit  # the ball after the no-ball


def test_chase_and_result():
    s = Sim()
    play_first_innings(s)
    assert s.inn.target == 62
    for _ in range(6):
        s.six(bowler="a1")
    for _ in range(5):
        s.four(bowler="a2")
    s.six()
    assert s.state.finished
    chase = s.innings(2)
    assert (chase.runs, chase.wickets, overs_text(chase.legal_balls)) == (62, 0, "2")
    assert chase.end_reason is InningsEnd.TARGET_REACHED
    result = match_result(s.state)
    assert result.kind is ResultKind.WIN
    assert result_text(result) == "B won by 6 wickets (24 balls left)"
