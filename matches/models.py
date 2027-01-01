"""Matches and the ball log.

`Ball` rows are the source of truth. Everything else about a match's progress (innings,
status, result, stats) is derived by replaying them through `scoring` and is rebuilt by
`matches.services.recompute_match`. Balls belong to the match, not to an innings row,
because the engine decides where an innings ends: editing an early ball (say, turning a
wicket into a dot) can move that boundary.
"""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import Sport, TimeStampedModel
from scoring import End, EventKind, Extra, PenaltyTo, WicketType


def _choices(enum) -> list[tuple[str, str]]:
    return [(m.value, m.name.replace("_", " ").capitalize()) for m in enum]


class Match(TimeStampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        LIVE = "live", "Live"
        INNINGS_BREAK = "innings_break", "Innings break"
        COMPLETED = "completed", "Completed"
        ABANDONED = "abandoned", "Abandoned"

    class TossDecision(models.TextChoices):
        BAT = "bat", "Bat"
        BOWL = "bowl", "Bowl"

    class ResultType(models.TextChoices):
        WIN = "win", "Win"
        TIE = "tie", "Tie"
        NO_RESULT = "no_result", "No result"
        AWARDED = "awarded", "Awarded"

    class DecidedBy(models.TextChoices):
        NORMAL = "normal", "Normal"
        SUPER_OVER = "super_over", "Super over"
        BOWL_OUT = "bowl_out", "Bowl-out"
        EXTRA_TIME = "extra_time", "Extra time"
        PENALTIES = "penalties", "Penalties"
        RETIRED = "retired", "Retired"
        WALKOVER = "walkover", "Walkover"

    tournament = models.ForeignKey(
        "tournaments.Tournament",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="matches",
        help_text="Empty for a friendly.",
    )
    stage = models.ForeignKey(
        "tournaments.Stage",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="matches",
    )
    group = models.ForeignKey(
        "tournaments.Group",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="matches",
    )
    sport = models.CharField(max_length=20, choices=Sport.choices, default=Sport.CRICKET)
    number = models.PositiveSmallIntegerField(null=True, blank=True)
    code = models.CharField(max_length=10, blank=True, help_text="Knockout code, e.g. SF1")
    team_a = models.ForeignKey(
        "teams.Team", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    team_b = models.ForeignKey(
        "teams.Team", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    team_a_source = models.CharField(max_length=30, blank=True, help_text='e.g. "Winner SF1"')
    team_b_source = models.CharField(max_length=30, blank=True, help_text='e.g. "A1"')
    scheduled_at = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)

    toss_winner = models.ForeignKey(
        "teams.Team", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    toss_decision = models.CharField(max_length=4, choices=TossDecision.choices, blank=True)
    rules_override = models.JSONField(
        default=dict, blank=True, help_text="Per-match changes to the tournament rules."
    )
    rules_snapshot = models.JSONField(
        null=True, blank=True, editable=False, help_text="Frozen at the toss."
    )

    result_type = models.CharField(max_length=10, choices=ResultType.choices, blank=True)
    winner = models.ForeignKey(
        "teams.Team", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_by = models.CharField(max_length=10, choices=DecidedBy.choices, blank=True)
    result_text = models.CharField(max_length=120, blank=True)
    bowl_out_winner = models.ForeignKey(
        "teams.Team", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    player_of_match = models.ForeignKey(
        "accounts.PlayerProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    imported_scores = models.JSONField(
        null=True,
        blank=True,
        help_text="Final scores of a match scored somewhere else and imported, with no ball "
        'log: {"a": {"runs", "wickets", "balls", "all_out"}, "b": {...}, "source": url}. '
        "Team A batted first.",
    )
    #: Quick matches only: who made it, the id their phone gave it (so making it twice gives
    #: the same match back) and the code in its link. The code is the only way in.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    client_id = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    share_code = models.CharField(max_length=16, null=True, blank=True, unique=True, editable=False)
    hidden = models.BooleanField(
        default=False, db_default=False, help_text="Taken down: nobody but staff can open it."
    )
    #: Every sport but cricket: the score in words, rebuilt from the event log.
    summary = models.JSONField(null=True, blank=True, editable=False)
    #: {phone: number of its latest sync request}, so one that was held up on the way can't
    #: be applied after a newer one (matches/sync.py).
    sync_seen = models.JSONField(
        default=dict, blank=True, editable=False, db_default=models.Value({}, models.JSONField())
    )
    #: Bumped on every change to the ball log or result: drives polling ETags and the
    #: offline client's conflict checks.
    version = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        verbose_name_plural = "matches"
        ordering = ["scheduled_at", "number", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(team_a__isnull=True)
                | Q(team_b__isnull=True)
                | ~Q(team_a=models.F("team_b")),
                name="match_teams_differ",
            ),
        ]

    def __str__(self) -> str:
        a = self.team_a.name if self.team_a else (self.team_a_source or "TBD")
        b = self.team_b.name if self.team_b else (self.team_b_source or "TBD")
        label = f"{a} v {b}"
        return f"Match {self.number}: {label}" if self.number else label

    @property
    def is_cricket(self) -> bool:
        return self.sport == Sport.CRICKET

    @property
    def is_quick(self) -> bool:
        return self.share_code is not None

    @property
    def imported_innings(self) -> list[dict]:
        """The imported scores as display rows, batting order first; [] if not imported."""
        if not self.imported_scores:
            return []
        bpo = 6
        rows = []
        for key, team in (("a", self.team_a), ("b", self.team_b)):
            inn = self.imported_scores[key]
            balls = inn["balls"]
            rows.append(
                {
                    "team": team.name if team else "",
                    "score": f"{inn['runs']}/{inn['wickets']}",
                    "overs": f"{balls // bpo}.{balls % bpo}",
                    "winner": bool(team) and team.pk == self.winner_id,
                }
            )
        return rows

    @property
    def batting_first(self):
        """The team that bats first, from the toss."""
        if not self.toss_winner_id:
            return None
        other = self.team_b if self.toss_winner_id == self.team_a_id else self.team_a
        return self.toss_winner if self.toss_decision == self.TossDecision.BAT else other


class ScorerAssignment(TimeStampedModel):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="scorers")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scoring"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["match", "user"], name="one_assignment_per_scorer")
        ]

    def __str__(self) -> str:
        return f"{self.user} scores {self.match}"


class MatchSquad(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="squad")
    team = models.ForeignKey("teams.Team", on_delete=models.PROTECT, related_name="+")
    player = models.ForeignKey(
        "accounts.PlayerProfile", on_delete=models.PROTECT, related_name="match_squads"
    )
    is_playing = models.BooleanField(default=True, help_text="In the XI (otherwise bench).")
    batting_order = models.PositiveSmallIntegerField(null=True, blank=True)
    is_captain = models.BooleanField(default=False)
    is_keeper = models.BooleanField(default=False)

    class Meta:
        ordering = ["match", "team", "batting_order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["match", "player"], name="player_once_per_match"),
        ]

    def __str__(self) -> str:
        return f"{self.player} for {self.team}"


class Innings(models.Model):
    """Derived from the ball log; rebuilt by `recompute_match`. Never edit directly."""

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="innings")
    number = models.PositiveSmallIntegerField(help_text="1, 2; 3+ are super overs")
    is_super_over = models.BooleanField(default=False)
    batting_team = models.ForeignKey("teams.Team", on_delete=models.PROTECT, related_name="+")
    bowling_team = models.ForeignKey("teams.Team", on_delete=models.PROTECT, related_name="+")
    target = models.PositiveSmallIntegerField(null=True, blank=True)
    is_complete = models.BooleanField(default=False)
    end_reason = models.CharField(max_length=20, blank=True)

    class Meta:
        verbose_name_plural = "innings"
        ordering = ["match", "number"]
        constraints = [
            models.UniqueConstraint(fields=["match", "number"], name="unique_innings_number")
        ]

    def __str__(self) -> str:
        return f"{self.match} innings {self.number}"


class Ball(models.Model):
    """One event in the append-only match log (a delivery, retirement, timed out or
    penalty). Mirrors `scoring.BallEvent`; see `matches.engine_io` for the mapping."""

    id = models.UUIDField(
        primary_key=True, default=uuid.uuid4, help_text="Minted by the client: idempotency key."
    )
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="balls")
    seq = models.PositiveIntegerField(help_text="0-based position in the match log")
    kind = models.CharField(max_length=12, choices=_choices(EventKind), default=EventKind.DELIVERY)

    striker = models.ForeignKey(
        "accounts.PlayerProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    non_striker = models.ForeignKey(
        "accounts.PlayerProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    bowler = models.ForeignKey(
        "accounts.PlayerProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    runs = models.PositiveSmallIntegerField(default=0, help_text="Off the bat, overthrows included")
    is_boundary = models.BooleanField(default=False)
    extra = models.CharField(max_length=8, choices=_choices(Extra), default=Extra.NONE)
    extra_runs = models.PositiveSmallIntegerField(default=0)
    no_ball_extra = models.CharField(
        max_length=8,
        choices=_choices(Extra),
        default=Extra.BYE,
        help_text="On a no-ball: whether extra_runs are byes or leg-byes.",
    )
    wicket_type = models.CharField(max_length=20, choices=_choices(WicketType), blank=True)
    player_out = models.ForeignKey(
        "accounts.PlayerProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    fielder = models.ForeignKey(
        "accounts.PlayerProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    second_fielder = models.ForeignKey(
        "accounts.PlayerProfile",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Run-out assist.",
    )
    crease_end = models.CharField(max_length=12, choices=_choices(End), blank=True)
    penalty_runs = models.PositiveSmallIntegerField(default=0)
    penalty_to = models.CharField(
        max_length=8, choices=_choices(PenaltyTo), default=PenaltyTo.BATTING
    )
    bowler_replaced = models.BooleanField(default=False)

    # Filled by recompute_match from the engine (display only; null for non-deliveries).
    innings_number = models.PositiveSmallIntegerField(null=True, blank=True, editable=False)
    over_number = models.PositiveSmallIntegerField(null=True, blank=True, editable=False)
    ball_in_over = models.PositiveSmallIntegerField(null=True, blank=True, editable=False)
    mark = models.CharField(max_length=12, blank=True, editable=False)

    scored_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    client_recorded_at = models.DateTimeField(null=True, blank=True)
    server_recorded_at = models.DateTimeField(auto_now_add=True)
    edited = models.BooleanField(default=False)

    class Meta:
        ordering = ["match", "seq"]
        constraints = [
            # Deferred so inserting a missed ball can shift later seqs in one transaction.
            models.UniqueConstraint(
                fields=["match", "seq"],
                name="unique_ball_seq_per_match",
                deferrable=models.Deferrable.DEFERRED,
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        wicket_type="",
                        player_out__isnull=True,
                        fielder__isnull=True,
                        second_fielder__isnull=True,
                        crease_end="",
                    )
                    | (~Q(wicket_type="") & Q(player_out__isnull=False))
                ),
                name="ball_wicket_fields_consistent",
            ),
            models.CheckConstraint(
                condition=Q(second_fielder__isnull=True) | Q(fielder__isnull=False),
                name="ball_assist_needs_fielder",
            ),
            models.CheckConstraint(
                condition=Q(runs__lte=7) & Q(extra_runs__lte=7),
                name="ball_runs_in_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.match_id}#{self.seq} {self.mark or self.kind}"


class MatchEvent(models.Model):
    """One event in the log of a match in any sport but cricket (cricket has `Ball`).

    `data` is the event as the `sports` engine reads it. An undone event keeps its row, so a
    late copy of it is recognised and refused, and a dispute can be looked into.
    """

    id = models.UUIDField(primary_key=True, help_text="Minted by the phone: idempotency key.")
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="events")
    seq = models.PositiveIntegerField(help_text="0-based position in the match log")
    data = models.JSONField()
    scored_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    server_recorded_at = models.DateTimeField(auto_now_add=True)
    undone_at = models.DateTimeField(null=True, blank=True)
    undone_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["match", "seq"]
        constraints = [
            models.UniqueConstraint(
                fields=["match", "seq"],
                condition=Q(undone_at__isnull=True),
                name="unique_live_event_seq_per_match",
            )
        ]

    def __str__(self) -> str:
        return f"{self.match_id}#{self.seq} {self.data.get('kind', '')}"


class MatchReport(models.Model):
    """Somebody says a quick match shouldn't be up: a rude name, someone else's name..."""

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=500)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

    class Meta:
        ordering = ["handled", "-created_at"]

    def __str__(self) -> str:
        return f"{self.match}: {self.reason[:60]}"


class BallEditLog(models.Model):
    class Action(models.TextChoices):
        UNDO = "undo", "Undo"
        EDIT = "edit", "Edit"
        DELETE = "delete", "Delete"
        INSERT = "insert", "Insert"

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="ball_edits")
    ball_id = models.UUIDField(help_text="Kept as a plain id: the ball may have been deleted.")
    seq = models.PositiveIntegerField()
    editor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    action = models.CharField(max_length=8, choices=Action.choices)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.get_action_display()} ball {self.seq} of match {self.match_id}"
