"""Cached, derived numbers. Every row here can be deleted and rebuilt from the ball log
with `manage.py rebuild_stats`; nothing in this app is a source of truth."""

from decimal import Decimal

from django.db import models


class InningsSummary(models.Model):
    innings = models.OneToOneField(
        "matches.Innings", on_delete=models.CASCADE, related_name="summary"
    )
    runs = models.PositiveSmallIntegerField(default=0)
    wickets = models.PositiveSmallIntegerField(default=0)
    legal_balls = models.PositiveSmallIntegerField(default=0)
    extras = models.JSONField(default=dict)
    batting = models.JSONField(default=list, help_text="Batting card rows, in order")
    bowling = models.JSONField(default=list, help_text="Bowling card rows, in order")
    fall_of_wickets = models.JSONField(default=list)
    partnerships = models.JSONField(default=list)
    overs = models.JSONField(default=list, help_text="Over-by-over")

    class Meta:
        verbose_name_plural = "innings summaries"

    def __str__(self) -> str:
        return f"{self.innings}: {self.runs}/{self.wickets}"


class PlayerMatchStats(models.Model):
    """One player's regulation-innings figures in one match (super overs excluded)."""

    match = models.ForeignKey(
        "matches.Match", on_delete=models.CASCADE, related_name="player_stats"
    )
    player = models.ForeignKey(
        "accounts.PlayerProfile", on_delete=models.CASCADE, related_name="match_stats"
    )
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, related_name="+")
    tournament = models.ForeignKey(
        "tournaments.Tournament",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="player_stats",
        help_text="Copied from the match so leaderboards are one simple query.",
    )

    batted = models.BooleanField(default=False)
    batting_position = models.PositiveSmallIntegerField(null=True, blank=True)
    runs = models.PositiveSmallIntegerField(default=0)
    balls = models.PositiveSmallIntegerField(default=0)
    fours = models.PositiveSmallIntegerField(default=0)
    sixes = models.PositiveSmallIntegerField(default=0)
    out = models.BooleanField(default=False)
    dismissal_text = models.CharField(max_length=80, blank=True)

    legal_balls_bowled = models.PositiveSmallIntegerField(default=0)
    runs_conceded = models.PositiveSmallIntegerField(default=0)
    wickets = models.PositiveSmallIntegerField(default=0)
    dots = models.PositiveSmallIntegerField(default=0)
    maidens = models.PositiveSmallIntegerField(default=0)
    wides = models.PositiveSmallIntegerField(default=0)
    no_balls = models.PositiveSmallIntegerField(default=0)

    catches = models.PositiveSmallIntegerField(default=0)
    stumpings = models.PositiveSmallIntegerField(default=0)
    run_outs_direct = models.PositiveSmallIntegerField(default=0)
    run_outs_assist = models.PositiveSmallIntegerField(default=0)

    mvp_points = models.DecimalField(max_digits=6, decimal_places=1, default=Decimal(0))

    class Meta:
        verbose_name_plural = "player match stats"
        constraints = [
            models.UniqueConstraint(fields=["match", "player"], name="one_stats_row_per_player")
        ]

    def __str__(self) -> str:
        return f"{self.player} in {self.match}"


class TeamStanding(models.Model):
    group = models.ForeignKey(
        "tournaments.Group", on_delete=models.CASCADE, related_name="standings"
    )
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, related_name="+")
    position = models.PositiveSmallIntegerField()
    played = models.PositiveSmallIntegerField(default=0)
    won = models.PositiveSmallIntegerField(default=0)
    lost = models.PositiveSmallIntegerField(default=0)
    tied = models.PositiveSmallIntegerField(default=0)
    no_result = models.PositiveSmallIntegerField(default=0)
    points = models.PositiveSmallIntegerField(default=0)
    runs_for = models.PositiveIntegerField(default=0)
    balls_faced = models.PositiveIntegerField(default=0)
    runs_against = models.PositiveIntegerField(default=0)
    balls_bowled = models.PositiveIntegerField(default=0)
    # Every sport but cricket: goals or rally points, and games or sets won and lost.
    score_for = models.PositiveIntegerField(default=0, db_default=0)
    score_against = models.PositiveIntegerField(default=0, db_default=0)
    sets_for = models.PositiveIntegerField(default=0, db_default=0)
    sets_against = models.PositiveIntegerField(default=0, db_default=0)
    nrr = models.DecimalField(max_digits=7, decimal_places=3, default=Decimal(0))

    class Meta:
        ordering = ["group", "position"]
        constraints = [
            models.UniqueConstraint(fields=["group", "team"], name="one_standing_per_team")
        ]

    def __str__(self) -> str:
        return f"{self.position}. {self.team} ({self.points} pts)"
