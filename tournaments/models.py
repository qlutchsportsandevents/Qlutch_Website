from dataclasses import fields

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.models import SluggedModel, Sport, TimeStampedModel
from scoring import BallType, Rules, TieHandling
from scoring.mvp import MvpWeights
from scoring.standings import PointsSystem
from sports.presets import in_words

#: The engine's rule names. TournamentRules has a field with each of these names, so
#: adding a house rule to `scoring.rules.Rules` means adding one field here too (a test
#: fails until you do).
RULE_FIELDS: tuple[str, ...] = tuple(f.name for f in fields(Rules))
DEFAULT_RULES = Rules()


class Tournament(SluggedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REGISTRATION = "registration", "Registration open"
        LIVE = "live", "Live"
        COMPLETED = "completed", "Completed"

    class Format(models.TextChoices):
        ROUND_ROBIN = "round_robin", "Round robin"
        GROUPS_KNOCKOUT = "groups_knockout", "Groups + knockout"
        KNOCKOUT = "knockout", "Knockout"

    name = models.CharField(max_length=100)
    sport = models.CharField(max_length=20, choices=Sport.choices, default=Sport.CRICKET)
    #: Empty: Qlutch's own. PROTECT, so deleting an organiser can never turn their
    #: tournaments into Qlutch's.
    organiser = models.ForeignKey(
        "organisers.Organiser",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="tournaments",
        help_text="Empty: run by Qlutch.",
    )
    venue = models.CharField(max_length=120, blank=True)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    format = models.CharField(max_length=20, choices=Format.choices, default=Format.ROUND_ROBIN)
    entry_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    max_teams = models.PositiveIntegerField(null=True, blank=True)
    is_public = models.BooleanField(default=True)
    #: Groups + knockout: each approved captain spins for Group A or B before fixtures are
    #: made. `db_default` lets the older code keep writing while a deploy rolls out.
    captains_spin = models.BooleanField(default=True, db_default=True)

    class Meta:
        ordering = ["-starts_on", "name"]

    def __str__(self) -> str:
        return self.name

    def slug_source(self) -> str:
        return self.name

    @property
    def run_by(self) -> str:
        """Whose event it is, in words for captains."""
        return self.organiser.name if self.organiser_id else "Qlutch"

    @property
    def whatsapp(self) -> str:
        """The number captains message about this tournament."""
        return self.organiser.whatsapp if self.organiser_id else settings.QLUTCH_WHATSAPP

    @property
    def is_open_to_all(self) -> bool:
        """Anyone may see it: published, listed, and its organiser isn't suspended."""
        return (
            self.is_public
            and self.status != self.Status.DRAFT
            and (self.organiser is None or self.organiser.is_active)
        )

    @property
    def is_cricket(self) -> bool:
        return self.sport == Sport.CRICKET

    @property
    def status_words(self) -> str:
        """The status in staff's words: "Registration open" reads like a form."""
        return {
            self.Status.DRAFT: "Not published",
            self.Status.REGISTRATION: "Entries open",
            self.Status.LIVE: "Live",
            self.Status.COMPLETED: "Finished",
        }[self.status]

    @property
    def takes_entries(self) -> bool:
        """Captains can enter: published, and the fixtures aren't made yet."""
        return self.status == self.Status.REGISTRATION and not self.matches.exists()

    @property
    def has_leaders(self) -> bool:
        """The sports with figures for each player."""
        return self.sport in (Sport.CRICKET, Sport.FOOTBALL)

    @property
    def uses_spin(self) -> bool:
        """The spin is a ball bowled at two groups, so only cricket has it."""
        return self.is_cricket and self.captains_spin and self.format == self.Format.GROUPS_KNOCKOUT

    @property
    def rules_or_default(self) -> "TournamentRules":
        try:
            return self.rules
        except TournamentRules.DoesNotExist:
            return TournamentRules(tournament=self)


class TournamentRules(TimeStampedModel):
    """Match rules (mirroring `scoring.rules.Rules`), points, MVP weights and leaderboard
    minimums. Matches copy the match rules at the toss, so later edits never rewrite a
    completed match."""

    tournament = models.OneToOneField(Tournament, on_delete=models.CASCADE, related_name="rules")

    overs_per_innings = models.PositiveSmallIntegerField(
        default=DEFAULT_RULES.overs_per_innings, validators=[MinValueValidator(1)]
    )
    players_per_side = models.PositiveSmallIntegerField(
        default=DEFAULT_RULES.players_per_side, validators=[MinValueValidator(2)]
    )
    balls_per_over = models.PositiveSmallIntegerField(
        default=DEFAULT_RULES.balls_per_over, validators=[MinValueValidator(1)]
    )
    max_overs_per_bowler = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Empty means no limit."
    )
    allow_consecutive_overs = models.BooleanField(default=DEFAULT_RULES.allow_consecutive_overs)
    wide_runs = models.PositiveSmallIntegerField(default=DEFAULT_RULES.wide_runs)
    wide_rebowl = models.BooleanField(default=DEFAULT_RULES.wide_rebowl)
    no_ball_runs = models.PositiveSmallIntegerField(default=DEFAULT_RULES.no_ball_runs)
    no_ball_rebowl = models.BooleanField(default=DEFAULT_RULES.no_ball_rebowl)
    free_hit = models.BooleanField(default=DEFAULT_RULES.free_hit)
    last_batter_bats_alone = models.BooleanField(default=DEFAULT_RULES.last_batter_bats_alone)
    retire_at_runs = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Empty means batters never have to retire."
    )
    retired_may_return = models.BooleanField(default=DEFAULT_RULES.retired_may_return)
    tie_handling = models.CharField(
        max_length=20,
        choices=[(t.value, t.name.replace("_", " ").title()) for t in TieHandling],
        default=DEFAULT_RULES.tie_handling.value,
    )
    super_over_overs = models.PositiveSmallIntegerField(
        default=DEFAULT_RULES.super_over_overs, validators=[MinValueValidator(1)]
    )
    super_over_wickets = models.PositiveSmallIntegerField(
        default=DEFAULT_RULES.super_over_wickets, validators=[MinValueValidator(1)]
    )
    ball_type = models.CharField(
        max_length=10,
        choices=[(b.value, b.name.title()) for b in BallType],
        default=DEFAULT_RULES.ball_type.value,
    )

    points_win = models.PositiveSmallIntegerField(default=2)
    points_tie = models.PositiveSmallIntegerField(default=1)
    points_no_result = models.PositiveSmallIntegerField(default=1)
    points_loss = models.PositiveSmallIntegerField(default=0)

    sport_rules = models.JSONField(
        default=dict,
        blank=True,
        db_default=models.Value({}, models.JSONField()),
        help_text="Match rules for every sport but cricket: what differs from the sport's own.",
    )

    mvp_weights = models.JSONField(
        default=dict, blank=True, help_text="Overrides for the default MVP weights."
    )
    min_balls_for_strike_rate = models.PositiveSmallIntegerField(default=18)
    min_balls_for_economy = models.PositiveSmallIntegerField(default=18)

    class Meta:
        verbose_name_plural = "tournament rules"

    def __str__(self) -> str:
        return f"Rules for {self.tournament}"

    def to_rules(self) -> Rules:
        return Rules.from_dict({name: getattr(self, name) for name in RULE_FIELDS})

    @property
    def played_as(self) -> str:
        """The match rules in a few words, for staff and captains."""
        if self.tournament.is_cricket:
            return f"{self.overs_per_innings} overs · {self.players_per_side} a side"
        return in_words(self.tournament.sport, self.sport_rules)

    def points_system(self) -> PointsSystem:
        return PointsSystem(
            win=self.points_win,
            tie=self.points_tie,
            no_result=self.points_no_result,
            loss=self.points_loss,
        )

    def mvp(self) -> MvpWeights:
        return MvpWeights.from_dict(self.mvp_weights)

    def clean(self) -> None:
        try:
            self.to_rules()
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        try:
            self.mvp()
        except (ArithmeticError, ValueError, TypeError) as exc:
            raise ValidationError({"mvp_weights": f"Invalid MVP weights: {exc}"}) from exc


class Registration(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    class Payment(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"
        WAIVED = "waived", "Waived"

    class DrawnGroup(models.TextChoices):
        A = "A", "Group A"
        B = "B", "Group B"

    tournament = models.ForeignKey(
        Tournament, on_delete=models.CASCADE, related_name="registrations"
    )
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE, related_name="registrations")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(
        max_length=10, choices=Payment.choices, default=Payment.UNPAID
    )
    paid_marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    squad = models.ManyToManyField(
        "accounts.PlayerProfile", blank=True, related_name="registrations"
    )
    #: The group this team spun. Blank until then. Fixtures are made from it.
    drawn_group = models.CharField(
        max_length=1, choices=DrawnGroup.choices, blank=True, default="", db_default=""
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tournament", "team"], name="one_registration_per_team")
        ]

    def __str__(self) -> str:
        return f"{self.team} in {self.tournament}"


class Stage(TimeStampedModel):
    class Kind(models.TextChoices):
        LEAGUE = "league", "League"
        GROUP = "group", "Group stage"
        ROUND_OF_32 = "round_of_32", "Round of 32"
        ROUND_OF_16 = "round_of_16", "Pre-quarter-finals"
        QUARTER_FINAL = "quarter_final", "Quarter-finals"
        SEMI_FINAL = "semi_final", "Semi-finals"
        THIRD_PLACE = "third_place", "Third-place play-off"
        FINAL = "final", "Final"

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="stages")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    order = models.PositiveSmallIntegerField(default=0)
    name = models.CharField(max_length=60)

    class Meta:
        ordering = ["tournament", "order"]

    def __str__(self) -> str:
        return f"{self.tournament}: {self.name}"

    @property
    def has_table(self) -> bool:
        return self.kind in (self.Kind.LEAGUE, self.Kind.GROUP)


class Group(TimeStampedModel):
    """A points table. A plain league is a LEAGUE stage with a single group, so standings
    always hang off a group."""

    stage = models.ForeignKey(Stage, on_delete=models.CASCADE, related_name="groups")
    name = models.CharField(max_length=20)
    teams = models.ManyToManyField("teams.Team", through="GroupTeam", related_name="groups")
    manual_order = models.JSONField(
        default=list,
        blank=True,
        help_text="Team ids in order: the admin's decision when points, NRR and "
        "head-to-head cannot separate teams.",
    )

    class Meta:
        ordering = ["stage", "name"]
        constraints = [
            models.UniqueConstraint(fields=["stage", "name"], name="unique_group_name_per_stage")
        ]

    def __str__(self) -> str:
        return f"{self.stage.name} {self.name}"


class GroupTeam(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE)
    team = models.ForeignKey("teams.Team", on_delete=models.CASCADE)
    seed = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["group", "seed"]
        constraints = [
            models.UniqueConstraint(fields=["group", "team"], name="team_once_per_group")
        ]

    def __str__(self) -> str:
        return f"{self.team} in {self.group}"


class Award(TimeStampedModel):
    class Kind(models.TextChoices):
        PLAYER_OF_TOURNAMENT = "player_of_tournament", "Player of the Tournament"
        TOP_BATTER = "top_batter", "Top batter"
        TOP_BOWLER = "top_bowler", "Top bowler"
        BEST_FIELDER = "best_fielder", "Best fielder"

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="awards")
    kind = models.CharField(max_length=30, choices=Kind.choices)
    player = models.ForeignKey(
        "accounts.PlayerProfile", on_delete=models.PROTECT, related_name="awards"
    )
    computed_value = models.CharField(max_length=60, blank=True)
    is_override = models.BooleanField(default=False)
    override_reason = models.TextField(blank=True)
    awarded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tournament", "kind"], name="one_award_per_kind"),
            models.CheckConstraint(
                condition=~models.Q(is_override=True, override_reason=""),
                name="override_needs_reason",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.player}"


class TournamentScorer(TimeStampedModel):
    """Someone who may score every match in a tournament, including matches made later."""

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="scorers")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tournament_scoring"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "user"], name="one_tournament_scorer_per_user"
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} scores {self.tournament}"
