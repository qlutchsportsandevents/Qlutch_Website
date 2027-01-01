"""Scores and results in words. The phone has the same in `mobile/src/engine/words.ts`."""

from __future__ import annotations


def score_text(sport: str, state: dict) -> str:
    """'21-17, 15-21, 21-19' or '2-1', team A first."""
    if sport == "football":
        return f"{state['score']['a']}-{state['score']['b']}"
    played = [g for g in state["games"] if g["winner"] or g["a"] or g["b"]]
    return ", ".join(f"{g['a']}-{g['b']}" for g in played)


def result_text(sport: str, state: dict, names: dict[str, str]) -> str:
    """One line for a finished match, the winner's figure first."""
    how, winner = state["how"], state["winner"]
    if how == "abandoned":
        return "No result"
    if winner is None:
        return f"Match drawn {score_text(sport, state)}"
    loser = "b" if winner == "a" else "a"
    name = names[winner]
    if how == "walkover":
        return f"{name} won by walkover"
    if how == "retired":
        return f"{name} won, {names[loser]} retired"
    if sport == "football":
        if how == "penalties":
            kicks = state["kicks"]
            return f"{name} won {sum(kicks[winner])}-{sum(kicks[loser])} on penalties"
        after = " after extra time" if how == "extra_time" else ""
        return f"{name} won {state['score'][winner]}-{state['score'][loser]}{after}"
    if len(state["games"]) == 1:
        game = state["games"][0]
        return f"{name} won {game[winner]}-{game[loser]}"
    return f"{name} won {state['won'][winner]}-{state['won'][loser]}"
