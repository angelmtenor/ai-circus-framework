"""Pydantic models mirroring `scenarios/*/scenario.yaml`.

`services/platform-registry` is the only service that parses these files directly
(at bootstrap/seed time) — every other service and `ui-react` resolve scenario
metadata through platform-registry's API (see `entitlements.py`), not the filesystem.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, Field, model_validator

from ai_circus_shared.business_rules import BusinessRules, DecisionPolicy
from ai_circus_shared.data_product import DataProductConfig
from ai_circus_shared.governance import MODEL_ADDRESS_SEPARATOR, GovernanceConfig


class NumericFeatureUI(BaseModel):
    """Declarative UI hint for a numeric feature: a bounded slider/number input."""

    type: Literal["numeric"] = "numeric"
    # Human-friendly display name (e.g. "Quadrature-axis current" for column `i_q`) —
    # both UIs render this instead of the raw column name everywhere a feature is shown.
    label: str
    # One-two sentence technical explanation, shown behind an info button rather than
    # inline, for a user who wants the precise (e.g. engineering/domain) meaning.
    info: str | None = None
    min: float
    max: float
    default: float
    step: float = 1.0


class CategoricalFeatureUI(BaseModel):
    """Declarative UI hint for a categorical feature: a fixed set of options."""

    type: Literal["categorical"] = "categorical"
    label: str
    info: str | None = None
    options: list[str]
    default: str


class TextFeatureUI(BaseModel):
    """Declarative UI hint for a free-text feature (e.g. an employee review): a textarea.

    Training vectorizes it with TF-IDF inside the model pipeline (see
    `ai_circus_shared.tabular_ml.TEXT_VECTORIZER_PARAMS`), so the model reads raw text at
    predict time and SHAP explains it word by word. Never a chart axis or a filter chip.
    """

    type: Literal["text"] = "text"
    label: str
    info: str | None = None
    default: str = ""
    # Hard cap on characters — etl-tabular truncates the dataset to it and prediction
    # rejects longer values, bounding TF-IDF/SHAP cost per record.
    max_length: int = Field(default=1000, ge=1, le=5000)
    placeholder: str | None = None


FeatureUI = Annotated[NumericFeatureUI | CategoricalFeatureUI | TextFeatureUI, Field(discriminator="type")]

# The *domain* a scenario belongs to — a second, orthogonal axis to `kind`
# (ML/RAG/form). Powers ui-react's "Domain" filter atop the scenario picker. Mostly
# industries, plus non-industry domains: `tutorial` (a didactic walkthrough of a
# classic dataset, e.g. `titanic`), `society_ethics` (social impact, fairness and
# ethics) and `private` (a scenario kept on one machine only, in a `scenarios/private_*/`
# folder that .gitignore leaves out of the repository; shown with its own chip and left
# out of every generated doc). The YAML/DB key is still `industry` (the field predates
# the broader meaning; renaming it would need a real DB migration for no behavioural gain).
# Closed set (not a free string) so a scenario.yaml typo fails fast at seed time
# rather than silently creating an unfiltered domain nobody meant to add.
Industry = Literal[
    "banking_finance",
    "insurance",
    "manufacturing_industry",
    "energy_utilities",
    "retail",
    "logistics",
    "public_sector",
    "healthcare",
    "general",
    "tutorial",
    "society_ethics",
    "private",
]


class ChartSpec(BaseModel):
    """One chart in a scenario's default "Data" dashboard combination.

    `x`/`y`/`z`/`color_by` name real dataset columns (feature, or the target — same
    columns `ui-react`'s Data tab already offers). `ui-react`'s chartBuilder.ts is the
    single place that interprets these per `type` (e.g. `bar` aggregates `y` by `x`
    using `agg` when both are given, or falls back to value-counts of `x` alone).
    """

    type: Literal["histogram", "bar", "line", "scatter", "scatter3d", "box", "pie", "heatmap"]
    x: str | None = None
    y: str | None = None
    z: str | None = None
    color_by: str | None = None
    agg: Literal["count", "sum", "mean", "min", "max"] = "count"


class TabularGraph(BaseModel):
    """A network shipped next to the rows (see network_graph.py for the file format):
    `seed_file` is the tracked JSON under the scenario directory, bootstrapped by
    etl-tabular into the tenant's `raw_object` like the dataset itself."""

    seed_file: str
    raw_object: str

    @model_validator(mode="after")
    def _json_paths_inside_the_scenario(self) -> TabularGraph:
        for path in (self.seed_file, self.raw_object):
            if not path.endswith(".json") or ".." in path.split("/") or path.startswith("/"):
                raise ValueError(f"dataset.graph path {path!r} must be a relative .json path without '..'.")
        return self


class TabularDataset(BaseModel):
    """Dataset config for a `tabular_ml` scenario."""

    bucket: str
    raw_object: str
    seed_file: str
    index_col: str
    target: str
    protected_features_excluded: list[str] = []
    feature_columns: list[str]
    # Drives ui-react's generic form renderer — keyed by `feature_columns` entries, in
    # the same order, so the UI needs no scenario-specific form code.
    feature_schema: dict[str, FeatureUI]
    # Seeds ui-react's Data tab dashboard on first load (still user-editable/addable
    # there) — optional; an empty list falls back to the UI's own generic default.
    default_charts: list[ChartSpec] = []
    # Descriptive columns (e.g. a passenger's `Name`) etl-tabular carries through to
    # the normalized dataset so the UI can show *who* a row is — never a model input
    # (training reads `feature_columns` only). Must be non-null in the raw data.
    display_columns: list[str] = []
    # Optional network between rows (and curated entities) — drawn by the
    # `network_explorer` extra tab; the model itself only ever reads feature_columns.
    graph: TabularGraph | None = None
    # Columns only `business_rules` read (e.g. "ID document provided: Yes/No") — kept
    # in the normalized dataset, accepted by /predict and drawn on the form, never a
    # model input. Keyed like feature_schema, in form order.
    rule_columns: dict[str, FeatureUI] = {}
    # Deterministic checks every record goes through before the model (see
    # ai_circus_shared.business_rules): rows a blocking rule stops are kept for analytics
    # but never trained on, and /predict returns the fired rules, gate and decision.
    business_rules: BusinessRules | None = None
    # A subset of protected_features_excluded kept in the normalized dataset for a
    # fairness audit only (outcome rates per group) — never a model input.
    audit_columns: list[str] = []
    # Language of the free-text features: picks TF-IDF's stop-word list (negations kept).
    text_language: Literal["en", "es"] = "en"

    @model_validator(mode="after")
    def _graph_has_its_own_raw_object(self) -> TabularDataset:
        if self.graph is not None and self.graph.raw_object == self.raw_object:
            raise ValueError("dataset.graph.raw_object must differ from dataset.raw_object.")
        return self

    @model_validator(mode="after")
    def _display_columns_are_not_model_inputs(self) -> TabularDataset:
        """A display column must never double as a feature/target, nor resurface a
        column the scenario explicitly excludes for Responsible AI reasons.
        """
        clashing = set(self.display_columns) & {*self.feature_columns, self.target, *self.protected_features_excluded}
        if clashing:
            raise ValueError(
                f"display_columns {sorted(clashing)} are also features/target/protected columns — "
                "a display column is shown to users only, never trained on or re-exposed."
            )
        return self

    @model_validator(mode="after")
    def _default_charts_reference_chartable_columns(self) -> TabularDataset:
        """A default chart must name real columns, and never a free-text one (a
        histogram of 4,000 unique reviews is noise, not a chart)."""
        for chart in self.default_charts:
            check_chart_columns(chart, self, "dataset.default_charts")
        return self

    def text_columns(self) -> list[str]:
        """The `type: text` feature columns, in feature order."""
        return [c for c in self.feature_columns if getattr(self.feature_schema.get(c), "type", None) == "text"]

    @model_validator(mode="after")
    def _rule_and_audit_columns_are_not_model_inputs(self) -> TabularDataset:
        """A rule-only column must never double as a feature/target/display column,
        and an audit column must be one the scenario explicitly keeps out of the model."""
        clashing = set(self.rule_columns) & {
            *self.feature_columns,
            self.target,
            *self.display_columns,
            *self.protected_features_excluded,
        }
        if clashing:
            raise ValueError(f"rule_columns {sorted(clashing)} are also features/target/display/protected columns.")
        not_protected = sorted(set(self.audit_columns) - set(self.protected_features_excluded))
        if not_protected:
            raise ValueError(f"audit_columns {not_protected} must be listed in protected_features_excluded.")
        return self

    @model_validator(mode="after")
    def _business_rules_reference_real_columns(self) -> TabularDataset:
        """Every rule reads a feature or rule column, `contains_any` only reads text,
        and a categorical comparison only names real options — a typo would otherwise
        make a rule silently never fire."""
        if self.business_rules is None:
            return self
        schema = {**self.feature_schema, **self.rule_columns}
        for rule in self.business_rules.rules:
            conditions = [rule, *([rule.when] if rule.when else [])]
            for condition in conditions:
                unknown = sorted(set(condition.fields()) - set(schema))
                if unknown:
                    raise ValueError(f"business rule {rule.key!r} reads unknown columns {unknown}.")
                spec = schema[condition.field]
                if condition.op == "contains_any" and spec.type != "text":
                    raise ValueError(f"business rule {rule.key!r}: contains_any needs a text column.")
                if condition.op in {"lt", "lte", "gt", "gte"} and spec.type != "numeric":
                    raise ValueError(f"business rule {rule.key!r}: {condition.op} needs a numeric column.")
                if spec.type == "categorical" and condition.value is not None and condition.op != "missing":
                    values = condition.value if isinstance(condition.value, list) else [condition.value]
                    bad = sorted(str(v) for v in values if str(v) not in spec.options)
                    if bad:
                        raise ValueError(f"business rule {rule.key!r}: {bad} are not {condition.field!r} options.")
        return self

    @model_validator(mode="after")
    def _protected_features_actually_excluded(self) -> TabularDataset:
        """Fail fast if a column listed as protected (Responsible AI) also appears in
        `feature_columns` — etl_tabular.core.etl.clean() trusts this list is accurate
        when it logs "dropped protected columns", so a scenario.yaml authoring mistake
        here must not silently ship a model trained on a column it claims to exclude.
        """
        leaked = set(self.protected_features_excluded) & set(self.feature_columns)
        if leaked:
            raise ValueError(
                f"protected_features_excluded columns {sorted(leaked)} also appear in "
                "feature_columns — they would not actually be excluded from training."
            )
        return self


def check_chart_columns(chart: ChartSpec, dataset: TabularDataset, where: str) -> None:
    """Raise if `chart` names a column that isn't a feature/target, or a text feature."""
    named = [c for c in (chart.x, chart.y, chart.z, chart.color_by) if c is not None]
    unknown = sorted(set(named) - {*dataset.feature_columns, dataset.target})
    if unknown:
        raise ValueError(f"{where}: chart columns {unknown} are unknown.")
    text = sorted(c for c in named if getattr(dataset.feature_schema.get(c), "type", None) == "text")
    if text:
        raise ValueError(f"{where}: chart columns {text} are free-text features and cannot be charted.")


class TextChallenger(BaseModel):
    """An opt-in second model for a scenario with a free-text feature: the same tabular
    features, but the text read by a *sentence-transformer* (dense embeddings) instead of
    TF-IDF, then `estimator`. Trained and scored next to the deployed model every run
    and served on demand (`/predict?model=challenger`) so the two can be compared on any
    input — never auto-promoted: the deployed model stays the Green Code winner of
    `candidates`, and the model card flags when the challenger would have won.

    Embeddings come from llm-gateway's `embedding_model` (no torch in training or
    prediction). The whole dataset is embedded once on the host GPU
    (`make k3s-text-embeddings` loads `hf_model_id` — the same weights the gateway
    serves) into a SeaweedFS cache that training reads.
    """

    embedding_model: str = "local-embed"  # an llm-gateway model_name (litellm_config.yaml)
    hf_model_id: str  # the sentence-transformers id llm-gateway serves as embedding_model
    label: str  # e.g. "voyage-4-nano sentence embeddings"
    estimator: str = "lightgbm_small_data"  # a training candidate name


class RollingFeature(BaseModel):
    """A rolling statistic of the target's own recent history, computed by the forecaster (never leaks)."""

    window: int = Field(gt=1, le=400)
    stat: Literal["mean", "std", "min", "max"] = "mean"


class ForecastBacktest(BaseModel):
    """Rolling-origin cross-validation: `windows` successive cut-offs, each `step` steps apart
    (None = the horizon), each scored on the `horizon` steps that follow it."""

    windows: int = Field(default=3, ge=1, le=10)
    step: int | None = Field(default=None, gt=0)


DateFeature = Literal["hour", "dayofweek", "day", "month", "dayofyear", "quarter"]

# How many steps make one season, per pandas offset alias (the prefix before any "-", e.g. "W-MON").
_SEASON_LENGTHS = {"min": 60, "h": 24, "D": 7, "B": 5, "W": 52, "MS": 12, "ME": 12, "M": 12, "QS": 4, "QE": 4}


class TimeSeriesConfig(BaseModel):
    """A `model.task_type: forecast` scenario's series layout (see docs/adr/0016-time-series-forecasting.md).

    The rows are observations of one or more series at a regular `frequency`: `time_column` orders
    them, `series_id_columns` (empty = one series) split them. The forecaster builds its own inputs
    from the target's history — `lags`, `rolling` statistics and `date_features` — so no hand-made
    lag column can ever leak the future. `static_features` are constant per series;
    `exogenous_features` change over time and must be known ahead: for the forecast window they are
    taken from one season earlier (`future_exogenous: seasonal_naive`) or the last value, and the UI's
    what-if levers shift them.
    """

    time_column: str
    series_id_columns: list[str] = []
    frequency: str = Field(pattern=r"^(\d+)?(min|h|D|B|W(-[A-Z]{3})?|MS|ME|M|QS|QE)$")
    horizon: int = Field(gt=0, le=366)
    # Steps per season for the seasonal baselines and the MASE scale — None = derived from frequency.
    season_length: int | None = Field(default=None, gt=1)
    lags: list[int] = Field(min_length=1)
    date_features: list[DateFeature] = []
    rolling: list[RollingFeature] = []
    static_features: list[str] = []
    exogenous_features: list[str] = []
    future_exogenous: Literal["seasonal_naive", "last_value"] = "seasonal_naive"
    backtest: ForecastBacktest = ForecastBacktest()
    prediction_intervals: list[int] = [80, 95]
    # The target's physical minimum (0 for energy or sales): forecasts and bands never go below it.
    target_min: float | None = None
    # `lightgbm_quantile` only (docs/adr/0030): the horizons, in days, it is trained for directly (one model per
    # horizon and quantile); the last one is `horizon`, and the days between are joined by straight lines.
    horizons: list[int] = []
    # A daily scenario with many series can need more rows than the default cap (ai_circus_shared.tabular_ml's
    # MAX_DATASET_ROWS) to keep its history; None = that cap. Bounded so a scenario cannot ask for unbounded memory.
    max_rows: int | None = Field(default=None, gt=0, le=250_000)

    @model_validator(mode="after")
    def _consistent(self) -> TimeSeriesConfig:
        if any(lag <= 0 for lag in self.lags) or len(set(self.lags)) != len(self.lags):
            raise ValueError("time_series.lags must be distinct positive integers.")
        if self.horizons:
            if self.horizons != sorted(set(self.horizons)) or self.horizons[0] <= 0:
                raise ValueError("time_series.horizons must be distinct positive integers in increasing order.")
            if self.horizons[-1] != self.horizon:
                raise ValueError("time_series.horizons must end at time_series.horizon.")
            if self.frequency != "D":
                raise ValueError("time_series.horizons (direct quantile forecasting) needs frequency 'D'.")
        if any(not 50 <= level <= 99 for level in self.prediction_intervals):
            raise ValueError("time_series.prediction_intervals must be levels between 50 and 99.")
        groups = [self.series_id_columns, self.static_features, self.exogenous_features]
        named = [c for group in groups for c in group]
        if len(named) != len(set(named)) or self.time_column in named:
            raise ValueError("time_series columns must be distinct (time, series ids, static, exogenous).")
        if self.future_exogenous == "seasonal_naive" and self.exogenous_features and self.resolved_season_length() < 2:
            raise ValueError("time_series.future_exogenous: seasonal_naive needs a season_length.")
        return self

    def resolved_season_length(self) -> int:
        """`season_length`, else the usual one for `frequency` (24 for hourly, 7 for daily, 52 for weekly, …)."""
        if self.season_length is not None:
            return self.season_length
        unit = self.frequency.lstrip("0123456789").split("-")[0]
        return _SEASON_LENGTHS.get(unit, 1)


# The forecast candidates training knows (training/core/forecasting.py), simplest first — the Green
# Code rule keeps the simplest whose MASE is within accuracy_gain_threshold_for_complexity of the best.
# `lightgbm_lags`: LightGBM on the lags/rolling/calendar/exogenous features of ai_circus_shared.forecasting,
# forecast recursively.
#
# `lightgbm_quantile` (docs/adr/0030) is a different kind of candidate and runs alone: a direct multi-horizon quantile
# forecast (p10/p50/p90 at `time_series.horizons`, one LightGBM per horizon and quantile, pooled over the series),
# backtested by year against persistence and seasonal climatology. It needs `time_series.horizons`.
FORECAST_CANDIDATES = ("seasonal_naive", "auto_ets", "lightgbm_lags", "lightgbm_quantile")
QUANTILE_CANDIDATE = "lightgbm_quantile"
# The recommendation candidates training knows (training/core/recommender.py), simplest first:
# association rules ranked by confidence, then item factors learned from the baskets (truncated SVD).
RECOMMENDER_CANDIDATES = ("association_rules", "item_factors")


class RecommenderConfig(BaseModel):
    """A `model.task_type: recommendation`'s layout: rows are (basket, item) pairs, and it answers
    "what goes with this item?" from what is bought together. Every candidate is served, side by side.
    """

    basket_column: str
    item_column: str
    label_column: str  # the item's name, shown instead of its id
    top_k: int = Field(default=8, ge=1, le=20)
    # A rule needs this many baskets with both items: one coincidence must not top a list.
    min_baskets: int = Field(default=3, ge=1)
    factors: int = Field(default=48, ge=2, le=200)


class TabularModel(BaseModel):
    """Model-selection config for a `tabular_ml` scenario (Green Code policy)."""

    # `forecast` = a time-series model over `time_series` (see TimeSeriesConfig) instead of one
    # prediction per independent row.
    # `recommendation` = what goes with an item, from baskets (see RecommenderConfig).
    task_type: Literal["classification", "regression", "forecast", "recommendation"]
    candidates: list[str]
    accuracy_gain_threshold_for_complexity: float
    # What the Green Code comparison ranks candidates by — None = the task's default
    # (accuracy for classification, R² for regression). `roc_auc` ranks a classifier
    # by how well it *orders* risk, independent of any 0.5 threshold.
    # Forecast: `mase` (default — error relative to a seasonal naive forecast, comparable across
    # series), `smape` or `rmse`, all lower-is-better.
    # Recommendation: `hit_rate` (default — how often a hidden basket item is in the top list).
    selection_metric: Literal["accuracy", "roc_auc", "r2", "mase", "smape", "rmse", "hit_rate"] | None = None
    # 0 = score each candidate once on the 20% hold-out (fast; the default). >= 2 =
    # stratified k-fold cross-validation on the 80% training split instead — a far
    # less noisy comparison on small datasets, where one hold-out of a few hundred
    # rows can swing a metric by several points. The hold-out is still reported.
    cv_folds: int = Field(default=0, ge=0, le=10)
    explainability: Literal["shap"] = "shap"
    # Display-only unit for a regression target (e.g. "days") — None for classification.
    target_units: str | None = None
    # Human-friendly name for the target column (e.g. "Customer churned" for `Exited`)
    # — both UIs render this instead of the raw target column name.
    target_label: str
    # One-sentence plain-language explanation of what the model predicts, shown
    # alongside target_label (e.g. behind an info button).
    target_description: str | None = None
    # Classification only — maps each raw class value (stringified, e.g. "0"/"1") to a
    # friendly label (e.g. {"0": "Stayed", "1": "Churned"}) so the UI never shows a
    # bare 0/1 for the target's real-world meaning. None for regression (no classes).
    target_value_labels: dict[str, str] | None = None
    # Free-text scenarios only — see TextChallenger.
    text_challenger: TextChallenger | None = None
    # Classification only: also score every row with a copy of the selected model that
    # never saw that row's label (k-fold cross-fitting, k = cv_folds or 5), served by
    # prediction's GET /model/{slug}/out-of-fold — with SHAP contributions per row up to
    # tabular_ml.MAX_OUT_OF_FOLD_EXPLAINED_ROWS rows, probabilities only above. The
    # deployed model is refit on every row, so its own scores of those rows are
    # optimistic (on a few hundred rows, close to memorised) — a view that reveals the
    # real outcome next to the scores (network_explorer, shipment_globe) must use these.
    out_of_fold_scores: bool = False
    # Classification only: the probability of the (favourable) positive class becomes
    # an approve / manual review / deny proposal (see business_rules.DecisionPolicy).
    decision_policy: DecisionPolicy | None = None

    @model_validator(mode="after")
    def _selection_settings_match_task(self) -> TabularModel:
        if self.cv_folds == 1:
            raise ValueError("model.cv_folds must be 0 (single hold-out) or >= 2.")
        if self.decision_policy is not None and self.task_type != "classification":
            raise ValueError("model.decision_policy is only available for classification.")
        if self.out_of_fold_scores and self.task_type != "classification":
            raise ValueError("model.out_of_fold_scores is only available for classification.")
        allowed = {
            "classification": {"accuracy", "roc_auc"},
            "regression": {"r2"},
            "forecast": {"mase", "smape", "rmse"},
            "recommendation": {"hit_rate"},
        }[self.task_type]
        if self.selection_metric is not None and self.selection_metric not in allowed:
            raise ValueError(f"model.selection_metric {self.selection_metric!r} is not valid for {self.task_type}.")
        if self.task_type == "forecast":
            unknown = sorted(set(self.candidates) - set(FORECAST_CANDIDATES))
            if unknown or not self.candidates:
                raise ValueError(
                    f"forecast model.candidates must be among {list(FORECAST_CANDIDATES)} (got {unknown})."
                )
            if QUANTILE_CANDIDATE in self.candidates and self.candidates != [QUANTILE_CANDIDATE]:
                raise ValueError(f"model.candidates: {QUANTILE_CANDIDATE!r} runs alone (it has its own baselines).")
            if self.text_challenger is not None:
                raise ValueError("model.text_challenger is not available for forecast.")
        elif set(self.candidates) & set(FORECAST_CANDIDATES):
            raise ValueError("forecast candidates need model.task_type: forecast.")
        recommending = self.task_type == "recommendation"
        if recommending and (not self.candidates or set(self.candidates) - set(RECOMMENDER_CANDIDATES)):
            raise ValueError(f"recommendation model.candidates must be among {list(RECOMMENDER_CANDIDATES)}.")
        if not recommending and set(self.candidates) & set(RECOMMENDER_CANDIDATES):
            raise ValueError("recommendation candidates need model.task_type: recommendation.")
        return self


# Tools a tabular_ml assistant already has (its prediction tools and ui-react's
# generative-UI ones) — a scenario's `documents.tool.name` must not shadow any of them.
TABULAR_ASSISTANT_TOOL_NAMES = frozenset(
    {
        "get_dataset_sample",
        "get_predictions_vs_actuals",
        "predict_records",
        "render_chart",
        "render_table",
        "get_forecast",
        "get_forecast_backtest",
    }
)


class TabularServices(BaseModel):
    """Names of the services that implement a `tabular_ml` scenario."""

    etl: str
    training: str
    prediction: str
    assistant: str


class MapRegion(BaseModel):
    """One bubble on a `RegionMapExtra` map: a real-world point plus the categorical
    value (matching one of `group_by`'s `feature_schema` options) it represents.

    `feature_overrides` fixes any other `feature_columns` entry to this region's own
    real value (e.g. its population or an industrial-intensity index) instead of the
    one shared, user-adjustable value ui-react's RegionMapView applies to every
    region for the rest of the form — generic key-value, not tied to any one
    scenario's feature names, so a region-map scenario can pin as many or as few
    region-specific features as its dataset actually has.
    """

    key: str  # must match one of group_by's feature_schema categorical `options`
    label: str  # display name, e.g. "Andalucía"
    lat: float
    lon: float
    feature_overrides: dict[str, float | str] = {}


class RegionMapLevel(BaseModel):
    """One selectable aggregation granularity on a `RegionMapExtra` map (e.g. "region"
    vs "province") — its own `group_by` categorical feature and its own set of
    bubbles. Every level scores against the exact same trained model; a finer level
    is only meaningful if its `regions` entries' `feature_overrides` supply real,
    differentiated values for that granularity (not just a copy of the coarser
    level's numbers) — otherwise its predictions/SHAP would be indistinguishable
    from the coarser level's, which defeats the point of offering it.
    """

    key: str  # stable id for this level, e.g. "region" — used by the UI's selector
    label: str  # display name, e.g. "Comunidad Autónoma" / "Provincia"
    # A categorical entry in dataset.feature_columns whose value ui-react's
    # RegionMapView sets to each bubble's own `key` when building that bubble's
    # /predict request. None when this level has no dedicated trained feature of
    # its own (e.g. a coarser level whose bubbles are fully specified through
    # `feature_overrides` instead — see `luznova_regional_demand`'s "region" level,
    # which reuses `province`'s trained signal rather than training a second,
    # perfectly-collinear "region" feature).
    group_by: str | None = None
    regions: list[MapRegion]


class RegionMapExtra(BaseModel):
    """Opt-in 5th workspace tab: a geographic bubble map of batched predictions,
    grouped by one of `levels`' `group_by` categorical features (see ui-react's
    RegionMapView.tsx — the single generic renderer for this `kind`, reused by any
    `tabular_ml` scenario that sets this block; not scenario-specific UI code). At
    least one level; more than one lets the user switch aggregation granularity
    (e.g. region vs. province) without leaving the tab.
    """

    kind: Literal["region_map"] = "region_map"
    value_label: str  # e.g. "Predicted demand (MWh)"
    levels: list[RegionMapLevel] = Field(min_length=1)


class LivePlantExtra(BaseModel):
    """Opt-in 5th workspace tab: a fictional live plant floor of `machine_count`
    simulated machines, ticking client-side every `tick_seconds`, each scored by this
    scenario's own `/predict/{slug}` on every tick (see ui-react's LivePlantView.tsx —
    the single generic renderer for this `kind`). Simulation and "shut down"/
    "maintenance"/"replace" controls are client-side only — no real telemetry
    ingestion, no real actuation.
    """

    kind: Literal["live_plant"] = "live_plant"
    machine_count: int = 6
    tick_seconds: int = 7
    machine_label_prefix: str = "Machine"
    # How much simulated time one tick represents — the displayed clock advances by
    # this many minutes every `tick_seconds`, so a short real-time session can still
    # show a machine aging meaningfully (see `wear_feature`).
    sim_minutes_per_tick: int = 5
    # A numeric feature_columns entry that accumulates by `sim_minutes_per_tick` each
    # tick while a machine is running (e.g. "Tool wear [min]") — its own real
    # min/max from feature_schema bounds the ramp, and it resets on
    # maintenance/replace. None falls back to a generic bounded random walk with no
    # forced aging trend, for a live_plant scenario with no such feature.
    wear_feature: str | None = None


class FleetHealthMeasure(BaseModel):
    """What "healthy" means on a `FleetHealthExtra`: the model's `score` (a classifier's probability,
    or a regressor's prediction when the target is itself a health measure, like remaining life), or
    the `residual` = actual - predicted (when the target is not: a real value straying from what the
    model expects is the signal)."""

    value: Literal["score", "residual"] = "score"
    # `absolute` reads the size of a residual in either direction.
    direction: Literal["lower_is_worse", "higher_is_worse", "absolute"] = "higher_is_worse"
    warn_at: float
    critical_at: float
    label: str
    unit: str = ""

    @model_validator(mode="after")
    def _thresholds_follow_the_direction(self) -> FleetHealthMeasure:
        if self.direction == "absolute" and self.value != "residual":
            raise ValueError("fleet_health direction 'absolute' only applies to value: residual.")
        if self.direction == "absolute" and self.warn_at <= 0:
            raise ValueError("fleet_health direction 'absolute' needs warn_at > 0.")
        worse = (
            self.critical_at < self.warn_at if self.direction == "lower_is_worse" else self.critical_at > self.warn_at
        )
        if not worse:
            raise ValueError(f"fleet_health critical_at must be worse than warn_at for {self.direction}.")
        return self


class FleetHealthExtra(BaseModel):
    """Opt-in 5th workspace tab: a fleet of units replaying *real* rows of the dataset, every unit's
    current row scored by the deployed model at each tick (see ui-react's FleetHealthView.tsx — DOM
    and CSS transitions, no frame loop). `group_column` makes each of its largest values a unit, in
    `order_column` order when set; without it the rows are dealt out to `unit_count` units in turn,
    for data with no natural unit. No simulated readings, no real telemetry, no actuation.
    """

    kind: Literal["fleet_health"] = "fleet_health"
    tab_label: str = "Fleet health"
    title: str
    subtitle: str | None = None
    unit_noun: str = "unit"  # singular, e.g. "engine"
    group_column: str | None = None
    order_column: str | None = None
    unit_count: int = Field(default=12, ge=2, le=40)
    tick_seconds: int = Field(default=3, ge=1, le=60)
    rows_per_tick: int = Field(default=1, ge=1, le=50)
    health: FleetHealthMeasure
    # What the replay is and is not, for this scenario's data (e.g. a sample losing the time order).
    replay_note: str | None = None


class CycleTimeModel(BaseModel):
    """How long one unit of product takes on a `ProcessOptimizerExtra` line, as a
    function of the recipe: `minutes_per_unit = fixed_minutes + work_per_unit /
    (rate_scale * product(rate_features))`. The product-of-features form is the
    standard machining "material removal rate" (cutting speed x feed x depth of
    cut), but it's just as valid for any process whose throughput scales with a few
    multiplied setpoints (line speed x lanes, flow x concentration) — with an empty
    `rate_features`, cycle time is simply the constant `fixed_minutes`.
    """

    fixed_minutes: float = Field(ge=0)  # load/unload/approach time the recipe can't change
    work_per_unit: float = Field(gt=0)  # e.g. mm^3 of stock to remove per part
    rate_features: list[str] = []  # numeric feature_columns whose product is the processing rate
    rate_scale: float = 1.0  # unit conversion so work_per_unit / (scale * product) is in minutes
    rate_label: str = "Processing rate"  # display only, e.g. "Material removal rate"
    rate_units: str = ""  # display only, e.g. "mm³/min"


class ToolLifeModel(BaseModel):
    """Optional consumable-tool economics for a `ProcessOptimizerExtra`, via Taylor's
    tool-life equation `V * T^n = C` — i.e. life at setpoint `v` is
    `reference_life_minutes * (reference_value / v) ** (1 / taylor_n)`. `feature` is
    the numeric setpoint that drives wear (cutting speed in turning), so the
    optimizer is charged a per-unit consumable + changeover cost that rises steeply
    with speed — the classic productivity-vs-tooling trade-off. When the scenario
    also names a `wear_feature`, the live-line simulation ages that feature by
    `cutting_minutes * (v / reference_value) ** (1 / taylor_n)` scaled so a tool at
    the reference setpoint reaches the feature's max after exactly
    `reference_life_minutes` of cutting — one consistent physical story for both.
    """

    feature: str
    reference_value: float = Field(gt=0)
    reference_life_minutes: float = Field(gt=0)
    taylor_n: float = Field(default=0.25, gt=0, le=1)
    cost_per_edge: float = Field(ge=0)  # consumable cost per tool change
    change_minutes: float = Field(default=0, ge=0)  # line downtime per tool change


class OptimizerEconomics(BaseModel):
    """The (fictional, per-scenario) cost model a `ProcessOptimizerExtra` scores
    every candidate recipe with — margin per unit = `unit_value` minus machine
    time (`machine_rate_per_hour` x cycle time), tooling (see `tool_life`), and the
    expected out-of-spec cost (`reject_cost` x the model's own probability that
    this recipe misses the chosen spec, from its prediction interval). Every figure
    is display-labelled with `currency`; none is real pricing data.
    """

    currency: str = "€"
    unit_value: float = Field(gt=0)  # revenue attributable to this operation per in-spec unit
    reject_cost: float = Field(ge=0)  # rework/scrap cost per out-of-spec unit
    machine_rate_per_hour: float = Field(ge=0)
    batch_size: int = Field(default=500, gt=0)  # the batch the KPI strip extrapolates to
    cycle_time: CycleTimeModel
    tool_life: ToolLifeModel | None = None


class SpecOption(BaseModel):
    """One selectable quality limit for a `ProcessOptimizerExtra` (e.g. an ISO 1302
    roughness grade): the target must stay <= `value` (objective "minimize") or
    >= `value` ("maximize") for a unit to count as in-spec.
    """

    label: str
    value: float


class ProcessOptimizerExtra(BaseModel):
    """Opt-in 5th workspace tab: a "take action" stage after prediction for a
    regression scenario whose target is a process-quality outcome — the optimizer
    searches the `controllable` setpoints (batched candidate recipes scored by this
    scenario's own, unmodified `/predict/{slug}`, coarse round then a refinement
    round around the best), scores each with `economics`, and recommends the recipe
    that maximizes the chosen objective while keeping the predicted target within
    the selected spec; the user (or an "auto-pilot") can then apply it. A client-side
    live-line simulation ages `wear_feature` with real cutting time so the model's
    own predicted drift, re-optimization, and tool changes play out over a short demo
    session, side by side with a static-recipe baseline. See ui-react's
    ProcessOptimizerView.tsx — the single generic renderer for this `kind`; the
    demo's economics/timing are all data here, never scenario-specific UI code.
    """

    kind: Literal["process_optimizer"] = "process_optimizer"
    # Numeric feature_columns the optimizer may change — the "recipe". Every other
    # feature is fixed context (the customer's material, the current tool wear).
    controllable: list[str] = Field(min_length=1)
    # A controllable feature only orderable at these values (e.g. standard insert
    # nose radii) — searched as a discrete choice instead of a continuous range.
    discrete_values: dict[str, list[float]] = {}
    # Which direction is "better" for the target — minimize (roughness, energy,
    # scrap) or maximize (yield, strength).
    objective: Literal["minimize", "maximize"] = "minimize"
    spec_options: list[SpecOption] = Field(min_length=1)
    spec_default: float
    # A numeric feature that accumulates with cutting time in the live-line
    # simulation and resets on a tool change — needs `economics.tool_life` to know
    # how fast. None disables the aging story (recipes still optimize/apply).
    wear_feature: str | None = None
    tick_seconds: int = Field(default=3, ge=1)
    sim_minutes_per_tick: int = Field(default=5, ge=1)
    economics: OptimizerEconomics


class TriageLane(BaseModel):
    """One care-pathway lane on a `TriageBoardExtra` board: every predicted class in
    `labels` (keys from `deep_learning.labels`) is routed here when the model is
    confident enough (see `TriageBoardExtra.confidence_threshold`).
    """

    key: str
    label: str  # display name, e.g. "Urgent — same-day clinician"
    description: str | None = None
    labels: list[str] = Field(min_length=1)
    # Visual severity only — ui-react maps it to a color, never to routing logic.
    tone: Literal["critical", "warning", "info", "ok"] = "info"


class TriageBoardExtra(BaseModel):
    """Opt-in 5th workspace tab for a `deep_learning` scenario (text or image): a live
    board where incoming items (the held-out test split, replayed client-side every
    `tick_seconds`) are routed by the model's top prediction into `lanes`; anything
    below `confidence_threshold` goes to a human-review lane instead (selective
    prediction) — a patient-message triage board, or a visual-inspection line's
    pass / reject / manual-inspection split. See ui-react's TriageBoardView.tsx — the
    single generic renderer; the wording fields below are its only domain vocabulary.
    """

    kind: Literal["triage_board"] = "triage_board"
    lanes: list[TriageLane] = Field(min_length=1)
    review_lane_label: str = "Human review"
    confidence_threshold: float = Field(default=0.6, ge=0, le=1)
    tick_seconds: int = Field(default=4, ge=1)
    tab_label: str = "Triage Board"
    title: str = "Live triage board"
    item_noun: str = "item"  # singular, e.g. "patient message" / "part" ("s" appended for plurals)
    reviewer_noun: str = "human reviewer"  # who decides the review lane, e.g. "clinician" / "inspector"
    critical_kpi_label: str = "Critical caught"  # KPI for the `tone: critical` lane, if any
    note: str | None = None  # shown under the title, e.g. "Illustrative routing only — not clinical guidance."


class SourceLibraryExtra(BaseModel):
    """Opt-in tab of a `conversational_rag` scenario: browse the documents its assistant really searches,
    read back passage by passage from the tenant's collection (rag-agent's GET /documents/{slug}). See
    ui-react's SourceLibraryView.tsx: DOM only, and a document's passages load when it is opened.
    """

    kind: Literal["source_library"] = "source_library"
    chat_tab_label: str = "Chat"
    tab_label: str = "Sources"
    title: str = "What the assistant can read"


class CaseTrackerExtra(BaseModel):
    """Opt-in second tab of an `assisted_form` scenario: the signed-in user's own filed cases, with
    their receipt, values and filed PDF (form-agent's GET /submissions/{slug}). See ui-react's
    CaseTrackerView.tsx. There is no case workflow behind a filing, so it shows no invented status.
    """

    kind: Literal["case_tracker"] = "case_tracker"
    form_tab_label: str = "Form"
    tab_label: str = "My cases"
    title: str = "Your filed cases"
    empty_text: str = "Nothing filed yet. A case appears here once you submit the form."
    filed_label: str = "Filed"
    receipt_label: str = "Verification code"
    open_pdf_label: str = "Filed PDF"
    details_label: str = "Values"
    truncated_text: str = "Older cases are not listed."


class RowTriageExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary `tabular_ml` scenario whose positive class means "a person
    must look at this": rows arrive one by one and go to the review lane or the automatic one by a
    threshold the reader moves, with the real workload and misses. Scores and SHAP are the precomputed
    `model.out_of_fold_scores`, so the numbers are honest and a tick calls nothing. See ui-react's
    RowTriageView.tsx: DOM only, no frame loop, a capped number of cards per lane.
    """

    kind: Literal["row_triage"] = "row_triage"
    tab_label: str = "Triage"
    title: str
    subtitle: str | None = None
    item_noun: str = "item"  # singular, e.g. "plate"
    reviewer_noun: str = "reviewer"  # e.g. "inspector"
    auto_lane_label: str = "Automatic"
    review_lane_label: str = "Human review"
    review_at: float = Field(default=0.5, gt=0, lt=1)  # the starting threshold on P(needs review)
    tick_seconds: int = Field(default=2, ge=1, le=60)


class MessageField(BaseModel):
    """One block of a `MessageScreeningExtra` message: a tag (e.g. ":32A:") and the columns it shows."""

    tag: str = Field(min_length=1, max_length=12)  # e.g. ":50K:"
    label: str = Field(min_length=1, max_length=60)  # e.g. "Ordering customer"
    columns: list[str] = Field(min_length=1, max_length=6)


class MessageScreeningExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary `tabular_ml` scenario whose rows are *messages* with a
    free-text field (e.g. a credit transfer's remittance information) and whose positive class means
    "escalate to an analyst": an inbox of every message sorted by its out-of-fold score; the selected
    one drawn as a message, each field tinted by its SHAP push and the free text word by word; the
    deployed model, the text challenger and (when the scenario has a `rubric_check`) an LLM reading
    of the same message side by side; then the real outcome and its `typology_column`. See ui-react's
    MessageScreeningView.tsx — DOM only, no frame loop, a capped inbox.
    """

    kind: Literal["message_screening"] = "message_screening"
    tab_label: str = "Message screening"
    title: str
    subtitle: str | None = None
    item_noun: str = "message"
    reviewer_noun: str = "analyst"
    format_label: str = Field(default="Message", max_length=40)  # e.g. "MT103 / pacs.008"
    text_feature: str  # a `type: text` feature, drawn word by word
    text_tag: str = Field(default="Text", max_length=12)  # e.g. ":70:"
    fields: list[MessageField] = Field(min_length=1, max_length=12)
    typology_column: str | None = None  # a display column revealed with the real outcome
    review_at: float = Field(default=0.5, gt=0, lt=1)
    release_label: str = Field(default="Release", max_length=30)
    escalate_label: str = Field(default="Escalate", max_length=30)


class ReadingRoomExtra(BaseModel):
    """Opt-in 5th workspace tab for an image `deep_learning` scenario: a simulated
    reading-room worklist of held-out studies, prioritized by the model's probability
    of `positive_label` (vs. first-in-first-out), with a viewer (window/level, zoom,
    explanation overlay) and reader confirm/override actions. The time-to-read KPI
    replays the same worklist through both orderings with `minutes_per_read` per study
    and one arrival every `arrival_minutes`. See ui-react's ReadingRoomView.tsx.
    """

    kind: Literal["reading_room"] = "reading_room"
    positive_label: str  # a key from deep_learning.labels, e.g. "1" (pneumonia)
    priority_threshold: float = Field(default=0.5, ge=0, le=1)
    minutes_per_read: float = Field(default=4.0, gt=0)
    arrival_minutes: float = Field(default=2.0, gt=0)
    worklist_size: int = Field(default=40, ge=5, le=200)


class CameraWallExtra(BaseModel):
    """Opt-in 5th workspace tab for an image `deep_learning` scenario whose source is
    `http_frame_sequences`: a wall with one live tile per held-out camera. All feeds advance
    on one clock (`tick_ms` per frame); each tick every tile's current frame is scored by the
    deployed model, and an alert is raised once `consecutive_frames_to_alert` frames in a row
    reach `alert_threshold` for `positive_label`. Alerts are timed against the recording's
    ground-truth event (frame offset 0). See ui-react's CameraWallView.tsx.
    """

    kind: Literal["camera_wall"] = "camera_wall"
    positive_label: str  # a key from deep_learning.labels, e.g. "1" (smoke)
    event_noun: str = "event"  # singular, used in alerts: "smoke plume"
    alert_threshold: float = Field(default=0.5, gt=0, lt=1)
    consecutive_frames_to_alert: int = Field(default=2, ge=1, le=10)
    tick_ms: int = Field(default=700, ge=100, le=5000)
    # The recording's "event at offset 0" is when an annotator first saw it, so a plume can be there
    # minutes earlier. An alert up to `early_grace_seconds` before offset 0 is an *early detection*,
    # not a false alarm; and a no-event control stops `control_margin_seconds` before offset 0 so it
    # never reaches footage where the event has already begun.
    early_grace_seconds: int = Field(default=300, ge=0, le=1800)
    control_margin_seconds: int = Field(default=900, ge=0, le=2400)
    # The wall shows `wall_size` of the held-out cameras at once; the viewer can swap which ones
    # (a pool bigger than the wall, fires and no-fire controls alike). `default_cameras` (camera
    # names, in tile order) is what it opens with; empty = the first `wall_size`.
    wall_size: int = Field(default=6, ge=2, le=9)
    default_cameras: list[str] = []
    tab_label: str = "Watch Wall"
    title: str = "Live watch wall"
    note: str | None = None


class ExampleRecord(BaseModel):
    """A named, complete input record (every `feature_columns` entry) — a preset the
    UI scores live against `/predict/{slug}`, e.g. the notebook's "Boy, 3rd class" or
    a what-if persona. Validated against `feature_schema` at seed time.
    """

    label: str
    description: str | None = None
    record: dict[str, float | str]


class VoyageZone(BaseModel):
    """One berth zone on a `VoyageExplorerExtra` vessel — every row whose `zone_by`
    value equals `key` is drawn inside it."""

    key: str  # one of zone_by's categorical `options`
    label: str  # e.g. "First class"
    description: str | None = None  # e.g. "Staterooms on decks A-C, near the lifeboats"


class VoyageExplorerExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary-classification `tabular_ml` scenario whose
    rows are *people aboard a vessel*: every real row is drawn as one person inside an
    illustrated cross-section (`scene`), berthed by `zone_by` (top deck = first zone),
    coloured by the model's predicted probability of the positive class — or, once
    "revealed", by the real outcome. Filters on `filters` (categorical) and
    `range_filters` (numeric) highlight a cohort with its real vs predicted rate;
    clicking a person shows their SHAP-explained probability, and any row (or a
    `personas` preset) can be edited as a what-if. See ui-react's VoyageView.tsx — the
    single generic renderer; the wording fields are its only domain vocabulary.
    """

    kind: Literal["voyage_explorer"] = "voyage_explorer"
    # The built-in illustration: `ocean_liner` (a ship's decks — titanic) or
    # `office_tower` (an office building's floors — toxic_leadership).
    scene: Literal["ocean_liner", "office_tower"] = "ocean_liner"
    tab_label: str = "Voyage"
    title: str
    subtitle: str | None = None
    person_noun: str = "passenger"
    zone_by: str  # a categorical feature_columns entry, e.g. "Pclass"
    zones: list[VoyageZone] = Field(min_length=1)
    filters: list[str] = []  # categorical feature_columns offered as filter chips
    range_filters: list[str] = []  # numeric feature_columns offered as min-max sliders
    name_column: str | None = None  # a dataset.display_columns entry naming each person
    personas: list[ExampleRecord] = []
    # Colour the positive class as the bad outcome (red) — e.g. "bad leadership" —
    # instead of the good one (titanic's "survived").
    positive_is_adverse: bool = False


class WatchlistTier(BaseModel):
    """One supervisory tier of a `RiskWatchlistExtra`: every entity whose predicted
    probability of the (adverse) positive class is >= `min_probability`, up to the
    next tier's threshold."""

    label: str  # e.g. "Early intervention"
    min_probability: float = Field(ge=0.0, lt=1.0)
    description: str | None = None


class WatchlistPillar(BaseModel):
    """A named group of features (e.g. CAMELS' "Capital") whose SHAP contributions the
    watchlist sums into one axis of an entity's risk profile."""

    label: str
    features: list[str] = Field(min_length=1)


class WatchlistMap(BaseModel):
    """Where each entity sits on a map — two numeric `display_columns`."""

    lat_column: str
    lon_column: str
    scope: Literal["usa", "europe", "world"] = "world"


class NextBestOffer(BaseModel):
    """What to offer the watchlist's selected entity, from two other models of the same scenario
    (`extra_models` ids, so one entitlement covers all three): `propensity_model` scores the same
    record (same feature columns) for buying anything more, with its SHAP drivers; `recommender`
    (a basket recommender whose baskets are what each entity holds) ranks the products that go
    with the ones the entity holds, leaving out what it already has. `holdings` maps each
    0/1 numeric feature (1 = holds it) to the recommender's item id. See ui-react's
    NextBestOfferPanel.tsx."""

    propensity_model: str = Field(pattern=r"^[a-z0-9_]+$", max_length=40)
    recommender: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$", max_length=40)
    holdings: dict[str, str] = Field(min_length=1)
    title: str = Field(default="Next best offer", max_length=60)
    score_label: str = Field(default="Propensity to buy", max_length=40)
    top_k: int = Field(default=3, ge=1, le=8)
    # Shown when the selected entity sits above the first tier, e.g. "bundle it with a retention call".
    at_risk_note: str | None = Field(default=None, max_length=160)


class RiskWatchlistExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary-classification `tabular_ml` scenario whose
    rows are *entities under supervision* (banks, suppliers, borrowers) and whose
    positive class is the adverse outcome: every row is scored, sorted into `tiers`,
    plotted on a map (`map`) and on a two-ratio "risk landscape" (`landscape_x`/
    `landscape_y`), and listed in a searchable watchlist. Selecting an entity shows its
    SHAP drivers rolled up into `pillars` (a radar) next to its ratios' percentile
    among its peers; the real outcome can be revealed as a backtest. See ui-react's
    RiskWatchlistView.tsx — the single generic renderer; the wording fields are its only
    domain vocabulary.
    """

    kind: Literal["risk_watchlist"] = "risk_watchlist"
    tab_label: str = "Watchlist"
    title: str
    subtitle: str | None = None
    entity_noun: str = "entity"  # singular, e.g. "bank"
    # A dataset.display_columns entry. None = each row is known by its id alone — for rows that are
    # people with no name a watchlist should show (a pseudonymous key, an excluded surname).
    name_column: str | None = None
    detail_columns: list[str] = []  # display_columns shown under the name, e.g. city, state
    size_feature: str | None = None  # numeric feature sizing each dot (e.g. total assets)
    landscape_x: str  # numeric feature
    landscape_y: str  # numeric feature
    map: WatchlistMap | None = None
    tiers: list[WatchlistTier] = Field(min_length=2)
    pillars: list[WatchlistPillar] = []
    # The real outcome's wording for the backtest reveal, e.g. "Failed 2009-10".
    outcome_label: str = "Adverse outcome"
    # False when the positive class is good news (a likely buyer): the tiers and pushes take the
    # blue ramp instead of the red one.
    positive_is_adverse: bool = True
    score_label: str = "P(fail)"  # the score column's heading
    outcome_past: str = "failed"  # "the banks that <failed>"
    push_up: str = "failure"  # a SHAP push raising the score is "towards <failure>"
    push_down: str = "survival"
    next_best_offer: NextBestOffer | None = None


class NetworkEvent(BaseModel):
    """A dated milestone pinned on the network explorer's timeline."""

    # "YYYY-MM" or "YYYY-MM-DD" — a string, not a date: platform-registry stores
    # ui_extras as JSON (model_dump(), not mode="json").
    date: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?$")
    label: str = Field(max_length=80)
    description: str | None = None
    url: str | None = None  # a public source for the event


class NetworkTieFeatures(BaseModel):
    """Which numeric features of a `network_explorer` scenario are *made of* a row's
    ties — the Investigate view lets an analyst invent a new individual, pick who they
    would be connected to, and scores them with the deployed model; these features
    are then derived from those ties instead of asked for. Every field is optional
    (a feature left out is simply set by hand) and names a numeric feature column."""

    contacts: str | None = None  # how many distinct two-way contacts
    sent: str | None = None  # flow volume the row sent (the picked volumes, half each way)
    received: str | None = None  # flow volume the row received
    clustering: str | None = None  # share of the contacts that are also tied to each other (0-1)
    centrality: str | None = None  # 0-100 percentile, estimated as the volume-weighted mean of the contacts' own


class NetworkExplorerExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary-classification `tabular_ml` scenario that
    ships a network (`dataset.graph`): every row is scored and drawn as a node of an
    interactive force-directed graph — coloured by risk tier, sized by `size_feature` —
    together with the graph's curated entities and unscored context nodes. Edges of
    `flow_edge_kind` carry a per-period `series` the timeline replays (with `events`
    pinned on it); every other edge kind is drawn as a relation. Selecting a node
    explains it (SHAP rolled into `pillars`), lists its strongest links and the
    percentile of its `facts` among its peers; the real outcome can be revealed as a
    backtest. See ui-react's NetworkExplorerView.tsx — the single generic renderer; the
    wording fields are its only domain vocabulary.
    """

    kind: Literal["network_explorer"] = "network_explorer"
    tab_label: str = "Network"
    title: str
    subtitle: str | None = None
    entity_noun: str = "person"  # singular, what a row is
    name_column: str  # a dataset.display_columns entry
    detail_columns: list[str] = []  # display_columns shown under the name, e.g. role
    size_feature: str | None = None  # numeric feature sizing each row's node
    tiers: list[WatchlistTier] = Field(min_length=2)
    pillars: list[WatchlistPillar] = []
    # Numeric features listed in the dossier with their percentile among all rows.
    facts: list[str] = []
    outcome_label: str = "Adverse outcome"
    # What the reveal shows, e.g. "investigation" — None = "public record".
    record_label: str | None = Field(default=None, max_length=40)
    # The tier (label) from which a row counts as "flagged" in the backtest reveal —
    # None = the top tier only.
    flag_from_tier: str | None = None
    flow_edge_kind: str = "email"  # the graph edge kind with a per-period series
    link_noun: str = "links"  # plural wording of one flow edge's weight, e.g. "e-mails"
    group_label: str = "Community"  # wording of the graph nodes' `group`
    entity_label: str = "entity"  # wording of the graph's curated `entity` nodes
    context_label: str = "unscored contact"  # wording of its `context` nodes
    events: list[NetworkEvent] = Field(default=[], max_length=30)
    # Enables "new individual" in the Investigate view: which features come from ties.
    tie_features: NetworkTieFeatures | None = None
    # Shown on the tab — e.g. what a high score does and does not mean.
    disclaimer: str | None = None


class DispatchHub(BaseModel):
    """One origin hub of a `DispatchTowerExtra` network — an option of its
    `hub_feature`, pinned on the map at a real place."""

    key: str  # one of hub_feature's categorical `options`
    label: str | None = None  # display name; defaults to `key`
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class DispatchTowerExtra(BaseModel):
    """Opt-in 5th workspace tab for a *regression* `tabular_ml` scenario that predicts
    how long a shipment takes (an ETA) from where it leaves (`hub_feature`), where it
    goes — an east-west / north-south offset from that hub (`offset_x_feature`,
    `offset_y_feature`) — and what the shipper chooses (`choice_features`, e.g. carrier
    and service level). Three linked views, all scored by the scenario's own
    `/predict/{slug}`: a network map of the hubs with their real shipments in flight;
    an "ETA landscape" around the selected hub (a `grid_size`² grid of destinations
    scored at once and drawn as filled isochrones); and, for a destination the user
    pins, a race of every combination of the choices (their cartesian product), each
    with its 90% prediction interval — the fastest option and the safest promise date.
    Every other feature is shared context the user sets once. See ui-react's
    DispatchTowerView.tsx — the single generic renderer; the wording fields are its
    only domain vocabulary.
    """

    kind: Literal["dispatch_tower"] = "dispatch_tower"
    tab_label: str = "Dispatch Tower"
    title: str
    subtitle: str | None = None
    shipment_noun: str = "shipment"  # singular
    hub_feature: str  # a categorical feature_columns entry, e.g. "ShippingOrigin"
    hubs: list[DispatchHub] = Field(min_length=1)
    # Map of the hubs: `usa` draws the contiguous states (Albers), `world` the globe.
    map_scope: Literal["usa", "world"] = "usa"
    offset_x_feature: str  # numeric, east (+) / west (-) of the hub
    offset_y_feature: str  # numeric, north (+) / south (-) of the hub
    offset_units: str = "units"  # display only, e.g. "grid units"
    # Categorical features the shipper picks — the race runs every combination of
    # their options (at most 2 features, so the race stays readable).
    choice_features: list[str] = Field(min_length=1, max_length=2)
    # Optional glyph hint per option of a choice feature (e.g. Air -> plane) — ui-react
    # draws a generic parcel for anything unlisted.
    choice_icons: dict[str, Literal["plane", "truck", "van", "ship", "bolt", "rail"]] = {}
    grid_size: int = Field(default=33, ge=9, le=61)


class ShipmentLever(BaseModel):
    """One re-planning option a `ShipmentGlobeExtra` offers for a selected shipment:
    a categorical feature switched to each of `options` (default: all of its options),
    or a numeric one shifted by each of `deltas` — every alternative scored live."""

    feature: str
    label: str | None = None  # e.g. "Ship by" / "Plan earlier"
    options: list[str] | None = None
    deltas: list[float] | None = None
    delta_units: str = ""  # display only, e.g. "days"

    @model_validator(mode="after")
    def _options_or_deltas(self) -> ShipmentLever:
        if self.options is not None and self.deltas is not None:
            raise ValueError(f"lever {self.feature!r}: set options (categorical) or deltas (numeric), not both.")
        if self.deltas is not None and (not self.deltas or 0 in self.deltas):
            raise ValueError(f"lever {self.feature!r}: deltas must be non-empty and non-zero.")
        return self


class ShipmentGlobeExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary-classification `tabular_ml` scenario whose
    rows are *shipments* from an origin to a destination (coordinates in
    `display_columns`) and whose positive class is the adverse outcome (late, lost,
    damaged): every row is scored out-of-fold (`model.out_of_fold_scores`) and drawn as
    an arc on a rotating globe, coloured by risk tier and replayed month by month along
    `date_column`, next to a departures board of the shipments in the replay window.
    Selecting a shipment explains it and re-plans it with the deployed model (SHAP;
    every `levers` alternative scored live, best first); the real outcome can be
    revealed as a backtest. See ui-react's ShipmentGlobeView.tsx —
    the single generic renderer; the wording fields are its only domain vocabulary.
    """

    kind: Literal["shipment_globe"] = "shipment_globe"
    tab_label: str = "Globe"
    title: str
    subtitle: str | None = None
    shipment_noun: str = "shipment"  # singular
    name_column: str  # a display_column naming the shipment (e.g. the item shipped)
    detail_columns: list[str] = []  # display_columns shown under the name
    origin_lat_column: str
    origin_lon_column: str
    origin_label_column: str  # display_column, e.g. the origin city
    destination_lat_column: str
    destination_lon_column: str
    destination_label_column: str  # a display_column or categorical feature, e.g. the country
    date_column: str  # display_column, "YYYY-MM-DD" — the replay timeline
    mode_feature: str | None = None  # categorical feature drawn as each arc's vehicle
    mode_icons: dict[str, Literal["plane", "truck", "van", "ship", "rail"]] = {}
    size_feature: str | None = None  # numeric feature weighting each arc (e.g. value)
    tiers: list[WatchlistTier] = Field(min_length=2)
    # The tier (label) from which a shipment counts as "flagged" — None = the top tier.
    flag_from_tier: str | None = None
    levers: list[ShipmentLever] = []
    outcome_label: str = "Adverse outcome"
    # Display column quantifying the real outcome, shown on reveal (e.g. days late).
    outcome_detail_column: str | None = None
    outcome_detail_units: str = ""
    disclaimer: str | None = None


class MoneyTrailCountry(BaseModel):
    """Where one country's banks sit on a `money_trail` world map: `key` is the value of
    the graph nodes' `group` (and of a bank's `type`) that belongs to it."""

    key: str
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class MoneyTrailFlow(BaseModel):
    """One payment format of a `money_trail`: the graph edge `kind` that carries it."""

    kind: str = Field(pattern=r"^[a-z][a-z0-9_]{0,31}$")
    label: str  # e.g. "ACH transfer"


class MoneyTrailExtra(BaseModel):
    """Opt-in 5th workspace tab for a binary-classification `tabular_ml` scenario whose
    rows are *account holders* (people and legal entities) of a set of banks and whose
    positive class is involvement in laundering. It reads the scenario's network
    (`dataset.graph`): entity nodes are banks (`type` = country), row/context nodes are
    holders (`group` = country), `holding_edge_kind` edges tie a holder to its banks, and
    each of `flows` is an edge kind whose per-period `series` (the amount moved) the tab
    replays hour by hour as money hopping between banks on a world map. Every row is
    scored out-of-fold (`model.out_of_fold_scores`); selecting a holder opens a case board
    of its flows and a dossier (SHAP rolled into `pillars`, `facts` as percentiles), and
    the real outcome can be revealed — with, per `outcome_detail_column`, the typology of
    the laundering scheme it belongs to. See ui-react's MoneyTrailView.tsx — the single
    generic renderer; the wording fields are its only domain vocabulary.
    """

    kind: Literal["money_trail"] = "money_trail"
    tab_label: str = "Money Trail"
    title: str
    subtitle: str | None = None
    entity_noun: str = "holder"  # singular, what a row is
    name_column: str  # a dataset.display_columns entry
    detail_columns: list[str] = []  # display_columns shown under the name, e.g. home bank
    # A categorical feature: which holders are natural persons (drawn as a person, the
    # rest as a company) — `person_types` are its options that are.
    holder_type_feature: str
    person_types: list[str] = []
    size_feature: str | None = None  # numeric feature sizing each holder's node
    flows: list[MoneyTrailFlow] = Field(min_length=1)
    holding_edge_kind: str = "holds"
    countries: list[MoneyTrailCountry] = Field(min_length=1)
    amount_units: str = "USD"  # display only
    tiers: list[WatchlistTier] = Field(min_length=2)
    pillars: list[WatchlistPillar] = []
    facts: list[str] = []  # numeric features listed in the dossier with their percentile
    outcome_label: str = "Adverse outcome"
    flag_from_tier: str | None = None  # None = the top tier only
    # display_column naming the scheme a positive row belongs to (shown on reveal, and
    # the typology gallery groups by it) / the case it belongs to (its members are linked).
    outcome_detail_column: str | None = None
    case_column: str | None = None
    disclaimer: str | None = None


# A live, data-backed block a tutorial step can embed (see ui-react's TutorialView.tsx):
# dataset_preview = the first rows; class_balance = the target's class split;
# model_card = the training leaderboard + selection protocol; roc_curve /
# confusion_matrix = the selected model on the untouched hold-out; feature_importance
# = global mean(|SHAP|); examples = `tutorial.examples` scored and explained live;
# top_terms = the words/phrases of a text feature that push predictions up vs down
# (the model card's `text_term_importance`; needs a `type: text` feature).
TutorialWidget = Literal[
    "dataset_preview",
    "class_balance",
    "model_card",
    "roc_curve",
    "confusion_matrix",
    "feature_importance",
    "examples",
    "top_terms",
]


class TutorialStep(BaseModel):
    """One chapter of a scenario's Tutorial tab: markdown prose plus optional live
    charts (same ChartSpec as `default_charts`) and widgets."""

    title: str
    body: str  # markdown (headers, bold, code, lists, pipe tables, links)
    takeaway: str | None = None  # one-sentence "key insight" callout
    charts: list[ChartSpec] = []
    widgets: list[TutorialWidget] = []


class TutorialConfig(BaseModel):
    """A guided, data-backed walkthrough of the whole ML workflow for this scenario —
    rendered as its own "Tutorial" tab (tabular_ml only for now: its widgets read the
    prediction service's dataset/model endpoints). Pure content: adding a tutorial to
    another scenario is YAML, never UI code.
    """

    tab_label: str = "Tutorial"
    intro: str  # markdown
    steps: list[TutorialStep] = Field(min_length=1)
    examples: list[ExampleRecord] = []
    # See VoyageExplorerExtra.positive_is_adverse.
    positive_is_adverse: bool = False


class RubricBehaviour(BaseModel):
    """One observable behaviour of a `RubricCheckConfig` rubric."""

    key: str  # stable id the LLM must answer with, e.g. "credit_taking"
    name: str  # e.g. "Self-promotion & credit-taking"
    description: str  # what it looks like in practice — the LLM's definition


class RubricExample(BaseModel):
    """A ready-made description the user can load into the rubric check."""

    label: str
    text: str


class RubricCheckConfig(BaseModel):
    """An LLM-assessed rubric over a free-text *description of behaviour* (tabular_ml
    scenarios with a text feature): the user describes what someone does, `assistant`
    asks the active LLM (via llm-gateway) which `positive` / `negative` behaviours the
    description shows — quoting it as evidence — and ui-react shows that next to the
    trained model(s) scoring the same text as `text_feature`. It assesses the behaviour
    described, never a named person: `guidance` carries the scenario's own guardrails.
    """

    title: str  # e.g. "Leadership check"
    # Who reads the description, as the prompt's opening sentence — None keeps the leadership coach.
    # e.g. "You are an experienced financial-crime analyst. You assess a payment message against …"
    reviewer_role: str | None = Field(default=None, max_length=600)
    intro: str  # markdown shown above the input
    input_label: str
    placeholder: str | None = None
    max_chars: int = Field(default=1500, ge=100, le=4000)
    text_feature: str  # the dataset text feature the description is also scored as
    subject_noun: str = "person"  # e.g. "leader"
    positive_label: str  # verdict wording, e.g. "Great leadership"
    negative_label: str  # e.g. "Toxic management"
    positive: list[RubricBehaviour] = Field(min_length=1)
    negative: list[RubricBehaviour] = Field(min_length=1)
    guidance: str  # extra instructions for the LLM (tone, caveats, what not to do)
    examples: list[RubricExample] = []


class KnowledgeGraphClass(BaseModel):
    """How one ontology class — a node `type` of the scenario's knowledge graph — is
    drawn. Colour carries the class's *role* (only three hues validate for a spatial
    graph where any two nodes can touch, plus a recessive grey for source documents);
    the glyph `shape` tells the classes of one role apart, so colour is never alone."""

    key: str  # the node `type`, e.g. "ObligedEntity"
    label: str  # e.g. "Obliged entity"
    role: Literal["actor", "action", "condition", "document"] = "action"
    shape: Literal["circle", "square", "diamond", "triangle", "hexagon", "pill"] = "circle"


class KnowledgeGraphExtra(BaseModel):
    """Opt-in knowledge-graph panel for a `conversational_rag` scenario whose documents
    ship a knowledge graph (`documents.knowledge_graph`): ui-react's RagView shows the
    graph next to the chat and lights up, per answer, the subgraph rag-agent's
    `graph_search` / `graph_path` tools actually retrieved (the `knowledge_graph_trace`
    AG-UI event). See ui-react's KnowledgeGraphView.tsx.
    """

    kind: Literal["knowledge_graph"] = "knowledge_graph"
    title: str
    subtitle: str | None = None
    classes: list[KnowledgeGraphClass] = []  # legend order; unlisted types follow as found
    disclaimer: str | None = None


class CaseDeskSection(BaseModel):
    """One band of a `CaseDeskExtra` application sheet: its boxes, in order (numbered
    consecutively across the whole sheet, like an official form's casillas)."""

    title: str
    fields: list[str] = Field(min_length=1)  # feature_columns / rule_columns entries


class CaseDeskSample(BaseModel):
    """A fictional scanned application (`file` in the scenario's `sample_uploads/`
    folder, served entitlement-checked by the scenario's assistant) the desk can read
    with OCR + LLM extraction, one click."""

    file: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")
    label: str
    description: str | None = None


class CaseDeskPersona(BaseModel):
    """A named application preset: every feature, plus any rule columns (missing rule
    columns are left blank on the form)."""

    label: str
    description: str | None = None
    record: dict[str, float | str]


class CaseDeskComputedField(BaseModel):
    """A numeric box the desk fills itself: `numerator / denominator / divisor` (e.g.
    income per head in IPREM units), recomputed whenever either input changes, so a
    form can never carry a ratio that contradicts its own boxes."""

    field: str
    numerator: str
    denominator: str
    divisor: float = Field(default=1.0, gt=0)
    decimals: int = Field(default=2, ge=0, le=6)


class CaseDeskExtra(BaseModel):
    """Opt-in 5th workspace tab for a `tabular_ml` scenario whose rows are
    *applications* decided by business rules + a binary model + a decision policy
    (`dataset.business_rules`, `model.decision_policy`): every application flows
    through the rules gate into the model and its three proposal trays (out-of-fold
    scores, live threshold sliders); one opens as an official paper sheet with its rule
    checklist, per-box SHAP heat and highlighted words; a scanned sample can be read
    into the sheet (OCR + LLM extraction); and outcome rates are audited per
    `equity_columns` group. See ui-react's CaseDeskView.tsx — the single generic
    renderer; the wording fields below are its only domain vocabulary.
    """

    kind: Literal["case_desk"] = "case_desk"
    tab_label: str = "Case desk"
    title: str
    subtitle: str | None = None
    # The desk's own wording ("Casilla", "Reglas", "Modelo"...) and number formats.
    locale: Literal["en", "es"] = "en"
    case_noun: str = "application"
    case_noun_plural: str = "applications"
    reviewer_noun: str = "caseworker"
    authority: str  # e.g. "Ayuntamiento de Villaclara" (a fictional body)
    authority_unit: str | None = None
    form_title: str
    form_code: str | None = None
    name_column: str | None = None  # a dataset.display_columns entry
    sections: list[CaseDeskSection] = Field(min_length=1)
    equity_columns: list[str] = []  # dataset.audit_columns entries
    sample_uploads: list[CaseDeskSample] = []
    personas: list[CaseDeskPersona] = []
    computed_fields: list[CaseDeskComputedField] = []
    note: str | None = None  # e.g. "Synthetic data — proposals only, a person decides."


class ForecastLever(BaseModel):
    """A what-if slider on the forecast board: shifts one exogenous feature over the whole forecast
    window by an amount in [min_shift, max_shift] (e.g. "outdoor temperature -8 to +8 °C")."""

    feature: str
    label: str
    min_shift: float
    max_shift: float
    step: float = Field(default=1.0, gt=0)
    unit: str = ""

    @model_validator(mode="after")
    def _range(self) -> ForecastLever:
        if not self.min_shift < 0 < self.max_shift:
            raise ValueError(f"forecast lever {self.feature!r}: min_shift < 0 < max_shift.")
        return self


class ForecastMapSite(BaseModel):
    """One series on the board's map: a point, and the group series it belongs to (e.g. its supply system)."""

    series: str
    x: float
    y: float
    group: str | None = None
    label: Literal["right", "left", "above", "below"] = "right"  # where its name sits, so close sites do not collide


class ForecastBoardMap(BaseModel):
    """A schematic map of the board's series on a plain x/y plane (x right, y up, any unit), with optional lines
    such as rivers and a coast. No projection and no real place needed: a fictional site plan works as well."""

    caption: str = ""
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    lines: list[list[tuple[float, float]]] = Field(default=[], max_length=50)
    sites: list[ForecastMapSite] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _inside(self) -> ForecastBoardMap:
        points = [(s.x, s.y) for s in self.sites] + [p for line in self.lines for p in line]
        outside = [p for p in points if not (0 <= p[0] <= self.width and 0 <= p[1] <= self.height)]
        if outside:
            raise ValueError(f"forecast_board map: points outside {self.width} x {self.height}: {outside[:3]}.")
        if any(len(line) < 2 for line in self.lines):
            raise ValueError("forecast_board map: a line needs at least two points.")
        return self


class ForecastBoardExtra(BaseModel):
    """`forecast` scenarios only — the forecast board tab (ForecastBoardView.tsx): every series as a
    sparkline tile (one series = a single focus view), the focus series' history + forecast with its
    prediction bands and the last backtest, the peak ahead, and what-if `levers` re-forecasting live."""

    kind: Literal["forecast_board"]
    tab_label: str = "Forecast board"
    title: str
    subtitle: str | None = None
    levers: list[ForecastLever] = []
    peak_label: str = "Peak"  # what the forecast's maximum is called, e.g. "Peak hour"
    # The second tile: "total" sums the window (a flow such as energy use); "change" is the end of the window
    # minus the last observation (a level such as storage %, where a sum means nothing).
    summary: Literal["total", "change"] = "total"
    series_labels: dict[str, str] = {}  # series id -> the name the board shows (default: the id, made readable)
    map: ForecastBoardMap | None = None  # sites to click instead of (as well as) the series list


class ArchitectureMapExtra(BaseModel):
    """conversational_rag only: a tab with the platform's architecture map, drawn from the architecture catalog
    (ai_circus_shared.architecture) — every component by layer, what each does and the request flows — next to a
    chat that answers from the repository's own documentation. Used by the architecture tutorial."""

    kind: Literal["architecture_map"]
    tab_label: str = Field(default="Architecture", max_length=40)


UiExtras = Annotated[
    RegionMapExtra
    | ForecastBoardExtra
    | LivePlantExtra
    | ProcessOptimizerExtra
    | VoyageExplorerExtra
    | RiskWatchlistExtra
    | FleetHealthExtra
    | RowTriageExtra
    | MessageScreeningExtra
    | CaseTrackerExtra
    | SourceLibraryExtra
    | NetworkExplorerExtra
    | DispatchTowerExtra
    | ShipmentGlobeExtra
    | MoneyTrailExtra
    | CaseDeskExtra
    | TriageBoardExtra
    | ReadingRoomExtra
    | CameraWallExtra
    | KnowledgeGraphExtra
    | ArchitectureMapExtra,
    Field(discriminator="kind"),
]

# ui_extras kinds meant for each scenario kind — a tabular renderer given a
# deep_learning scenario (or vice versa) would have none of the data it needs.
_TABULAR_UI_EXTRAS = (
    FleetHealthExtra,
    RowTriageExtra,
    MessageScreeningExtra,
    RegionMapExtra,
    LivePlantExtra,
    ProcessOptimizerExtra,
    VoyageExplorerExtra,
    RiskWatchlistExtra,
    NetworkExplorerExtra,
    DispatchTowerExtra,
    ShipmentGlobeExtra,
    MoneyTrailExtra,
    CaseDeskExtra,
    ForecastBoardExtra,
)
# A forecast scenario has no single-row model to drive the row-based tabs.
_FORECAST_UI_EXTRAS = (ForecastBoardExtra,)
_DEEP_LEARNING_UI_EXTRAS = (TriageBoardExtra, ReadingRoomExtra, CameraWallExtra)
_RAG_UI_EXTRAS = (KnowledgeGraphExtra, SourceLibraryExtra, ArchitectureMapExtra)
_FORM_UI_EXTRAS = (CaseTrackerExtra,)


class HuggingFaceFilesSource(BaseModel):
    """Raw data fetched from a public Hugging Face Hub *dataset* repo at a pinned
    commit, file by file, each checked against its SHA-256 — so a re-download can never
    silently train on different data than the one reviewed. Text: JSON Lines rows with
    `text_field`. Images: Parquet rows whose `image_field` is the Hub's standard Image
    feature (`{bytes, path}`), optionally with a ground-truth defect `mask_field` of the
    same shape — the layout almost every image dataset on the Hub already uses.
    """

    type: Literal["huggingface_files"] = "huggingface_files"
    repo: str  # e.g. "gretelai/symptom_to_diagnosis"
    revision: str  # full commit sha
    # split name ("train"/"validation"/"test") -> file name within the repo. A
    # missing "validation" split is carved out of "train" (DlTraining.val_fraction).
    files: dict[str, str]
    sha256: dict[str, str]  # file name -> expected hex digest
    format: Literal["jsonl", "parquet"] = "jsonl"
    text_field: str | None = None
    image_field: str | None = None
    mask_field: str | None = None  # image only: per-pixel ground truth (anomaly localization)
    label_field: str
    # Raw label value (stringified) -> label key, `"*"` = every other value — e.g. to merge a
    # source's graded classes into two. Empty = the raw values are the label keys.
    label_map: dict[str, str] = {}

    @model_validator(mode="after")
    def _splits_and_checksums(self) -> HuggingFaceFilesSource:
        if not {"train", "test"} <= set(self.files):
            raise ValueError("huggingface_files source needs at least 'train' and 'test' files.")
        missing = set(self.files.values()) - set(self.sha256)
        if missing:
            raise ValueError(f"huggingface_files source has no sha256 for {sorted(missing)}.")
        if (self.text_field is None) == (self.image_field is None):
            raise ValueError("huggingface_files source needs exactly one of text_field / image_field.")
        if self.image_field is not None and self.format != "parquet":
            raise ValueError("huggingface_files image sources must be format='parquet'.")
        if self.mask_field is not None and self.image_field is None:
            raise ValueError("huggingface_files mask_field needs an image_field.")
        return self


class HuggingFaceImageFolderSource(BaseModel):
    """Images stored one file each in a public Hugging Face Hub *dataset* repo, in the
    class-per-subfolder layout (`<folder>/<class>/<name>.png`, e.g. MVTec AD's
    `images/train/screw/good/000.png`), at a pinned commit. `folders` names each split's
    folder; its subfolders are the classes, mapped to label keys by `label_map` (`"*"` =
    every other subfolder, e.g. all defect types -> "1"). Optional ground-truth defect
    masks live under `mask_folders` with the same class subfolders, named
    `<stem><mask_suffix>.<ext>`.

    Hundreds of files can't each carry a digest in YAML: `manifest_sha256` pins the
    SHA-256 of the sorted, newline-terminated `"<path> <sha256>"` lines of every file used, so one value
    covers them all (dl-training's core/data.py builds and checks it).
    """

    type: Literal["huggingface_image_folder"] = "huggingface_image_folder"
    repo: str
    revision: str  # full commit sha
    folders: dict[str, str]  # split name -> folder within the repo
    mask_folders: dict[str, str] = {}  # split name -> folder of ground-truth masks
    mask_suffix: str = "_mask"
    label_map: dict[str, str] = Field(min_length=1)  # class subfolder (or "*") -> label key
    manifest_sha256: str

    @model_validator(mode="after")
    def _splits(self) -> HuggingFaceImageFolderSource:
        if not {"train", "test"} <= set(self.folders):
            raise ValueError("huggingface_image_folder source needs at least 'train' and 'test' folders.")
        unknown = set(self.mask_folders) - set(self.folders)
        if unknown:
            raise ValueError(f"huggingface_image_folder mask_folders for unknown splits: {sorted(unknown)}.")
        return self


class NpzImagesSource(BaseModel):
    """Raw image data as one public `.npz` archive in the MedMNIST layout
    (`{split}_images` uint8 arrays + `{split}_labels` integer arrays for
    train/val/test), checked against its MD5 (the digest MedMNIST itself publishes).
    """

    type: Literal["npz_images"] = "npz_images"
    url: str
    md5: str


class FrameSequenceArchive(BaseModel):
    """One camera's recording inside an `http_frame_sequences` source: a `.tgz` of JPEG frames."""

    file: str  # file name under the source's base_url, e.g. "20170708_Whittier_syp-n-mobo-c.tgz"
    split: Literal["train", "validation", "test"]
    camera: str = Field(min_length=1, max_length=40)  # tile/feed name; unique per archive
    # A no-event control: only the frames *before* the event are used (all negative) — a feed in
    # which any alert is a false alarm. Test split only; a camera wall shows it without a marker.
    clear_only: bool = False


class HttpFrameSequencesSource(BaseModel):
    """Fixed-camera recordings published as one `.tgz` per sequence of JPEG frames named
    `<unix_ts>_<signed offset seconds>.jpg` — offset 0 is the instant the event becomes
    visible (HPWREN FIgLib: 81 frames, one a minute, 40 min either side of a fire ignition).
    Frame-level ground truth is therefore free: offset >= `positive_from_offset` is the
    event (`positive_label`), earlier frames are clear (`negative_label`). Splits are
    assigned per *camera archive*, so train / validation / test never share a camera and the
    test score means "a camera the model has never seen".

    The first minutes after the event are ambiguous (a plume of a few pixels): frames in
    `[positive_from_offset, positive_from_offset + ambiguous_seconds)` are left out of
    train and validation — they would teach the model to see the event where nothing is
    visible — but stay in the test split, so a camera wall replays the whole recording and
    the detection delay it reports is honest.

    Every archive carries its own SHA-256 (a changed file fails loudly, never silently).
    """

    type: Literal["http_frame_sequences"] = "http_frame_sequences"
    base_url: str = Field(pattern=r"^https://")
    archives: list[FrameSequenceArchive] = Field(min_length=3)
    sha256: dict[str, str]  # archive file -> expected hex digest
    positive_from_offset: int = 0
    ambiguous_seconds: int = Field(default=0, ge=0)
    negative_label: str
    positive_label: str

    @model_validator(mode="after")
    def _archives_and_checksums(self) -> HttpFrameSequencesSource:
        files = [a.file for a in self.archives]
        if len(set(files)) != len(files):
            raise ValueError("http_frame_sequences archives must be unique files.")
        cameras = [a.camera for a in self.archives]
        if len(set(cameras)) != len(cameras):
            raise ValueError("http_frame_sequences cameras must be unique (one feed per archive).")
        if not {"train", "test"} <= {a.split for a in self.archives}:
            raise ValueError("http_frame_sequences source needs at least one 'train' and one 'test' archive.")
        if missing := set(files) - set(self.sha256):
            raise ValueError(f"http_frame_sequences source has no sha256 for {sorted(missing)}.")
        if self.negative_label == self.positive_label:
            raise ValueError("http_frame_sequences negative_label and positive_label must differ.")
        if any(a.clear_only and a.split != "test" for a in self.archives):
            raise ValueError("http_frame_sequences clear_only archives must be in the 'test' split.")
        return self


DlDataSource = Annotated[
    HuggingFaceFilesSource | HuggingFaceImageFolderSource | NpzImagesSource | HttpFrameSequencesSource,
    Field(discriminator="type"),
]


class DlLabel(BaseModel):
    """One output class, in model output order. `key` is the raw value in the source
    data (a diagnosis string, or a stringified integer class id)."""

    key: str
    label: str
    description: str | None = None


class DlTrainBudget(BaseModel):
    """Training hyper-parameters for one device class. `max_train_samples` (None =
    all) and `trainable_layers` (None = full fine-tune, N = only the top N encoder
    blocks plus the classification head) are the knobs that keep a CPU run tractable.

    `task: classification` needs `epochs` + `learning_rate` (gradient fine-tuning);
    `task: anomaly_detection` trains nothing — it needs `memory_bank_size` instead (how
    many normal patch features the greedy coreset keeps; see DlAnomalyDetection).
    """

    epochs: int | None = Field(default=None, ge=1)
    batch_size: int = Field(ge=1)
    learning_rate: float | None = Field(default=None, gt=0)
    max_train_samples: int | None = Field(default=None, ge=1)
    trainable_layers: int | None = Field(default=None, ge=0)
    memory_bank_size: int | None = Field(default=None, ge=16)


class DlTraining(BaseModel):
    """`gpu` is used when dl-training finds CUDA, `cpu` otherwise — both explicit here
    so an admin sees what a CPU run will actually do before triggering it."""

    gpu: DlTrainBudget
    cpu: DlTrainBudget
    val_fraction: float = Field(default=0.1, gt=0, lt=0.5)
    seed: int = 42
    # Inverse-frequency class weights in the loss — for imbalanced sources.
    class_weighted_loss: bool = False
    # Soft targets (1 - eps on the true class): stops a fine-tune from driving logits to
    # +/-infinity on an easy dataset, i.e. from answering "100%" for everything.
    # dl-training additionally fits a temperature on the validation split after
    # training (post-hoc calibration) — see its core/calibration.py.
    label_smoothing: float = Field(default=0.1, ge=0, lt=0.5)
    # 0 = fit the calibration temperature on the validation split. > 0 = hold out this
    # stratified fraction of the *test* pool instead ("local calibration" on data from the
    # deployment distribution) and evaluate/publish only the untouched rest — for sources
    # whose test set is shifted from the train/val pool (e.g. MedMNIST's PneumoniaMNIST).
    calibration_holdout_fraction: float = Field(default=0.0, ge=0, lt=0.9)


class DlAnomalyDetection(BaseModel):
    """`task: anomaly_detection` (image only): one-class visual anomaly detection that
    learns from *normal* samples only — how industrial inspection is set up, since
    defects are rare, varied and mostly unseen at training time. dl-training runs no
    gradient step: a frozen self-supervised backbone (e.g. DINOv2) embeds every
    14x14-pixel patch of the normal training images, a greedy k-center coreset keeps
    `memory_bank_size` of them (PatchCore, Roth et al. CVPR 2022), and a patch's anomaly
    score is its cosine distance to the nearest normal patch (AnomalyDINO, Damm et al.
    WACV 2025). The image score is the mean of the top `top_k_fraction` patch scores,
    mapped to P(anomaly) by a logistic fit on the calibration hold-out. The whole thing
    — backbone, memory bank, kNN, map — is one ONNX graph, so dl-inference serves it
    with no extra code, and its anomaly map *is* the explanation (no occlusion passes).
    """

    normal_label: str  # key of the defect-free class in `labels`; the other one is "anomalous"
    top_k_fraction: float = Field(default=0.01, gt=0, le=1)


class DeepLearningConfig(BaseModel):
    """Everything dl-training/dl-inference need for a `deep_learning` scenario: where
    the public data comes from, the Hugging Face base model it is fine-tuned from
    (pinned revision), its output classes, and the training budgets.
    """

    modality: Literal["text", "image"]
    # classification = supervised fine-tune (every class has labelled training data);
    # anomaly_detection = learn "normal" only, flag anything else (DlAnomalyDetection).
    task: Literal["classification", "anomaly_detection"] = "classification"
    anomaly: DlAnomalyDetection | None = None
    # Shown on the scenario tab, e.g. "Not a medical device …" — None = no disclaimer.
    disclaimer: str | None = None
    bucket: str
    source: DlDataSource
    labels: list[DlLabel] = Field(min_length=2)
    base_model: str  # Hugging Face model repo id
    base_model_revision: str  # full commit sha
    base_model_params: str  # display only, e.g. "150M"
    input_label: str  # display only, e.g. "Patient's own description of symptoms"
    target_label: str
    target_description: str | None = None
    # text only
    max_length: int = Field(default=128, ge=8, le=1024)
    input_examples: list[str] = []
    # image only — square input side in pixels, and the occlusion grid (N x N patches)
    # dl-inference uses for its explanation heatmap.
    image_size: int = Field(default=224, ge=32, le=512)
    occlusion_grid: int = Field(default=8, ge=2, le=16)
    # int8 dynamic quantization of the exported ONNX model — mainly for the large text
    # encoders; metrics are always measured on the artifact actually deployed.
    quantize: bool = False
    training: DlTraining
    # How many held-out test samples are published for the UI (gallery / worklist /
    # triage stream) and how many training samples are indexed for similar-case search.
    gallery_size: int = Field(default=200, ge=1, le=2000)
    reference_size: int = Field(default=600, ge=1, le=5000)

    @model_validator(mode="after")
    def _modality_matches_source(self) -> DeepLearningConfig:
        source = self.source
        if self.modality == "text":
            ok = isinstance(source, HuggingFaceFilesSource) and source.text_field is not None
            expected = "a huggingface_files source with text_field"
        else:
            ok = (
                isinstance(source, NpzImagesSource | HuggingFaceImageFolderSource | HttpFrameSequencesSource)
                or source.image_field is not None
            )
            expected = (
                "an npz_images, huggingface_image_folder or http_frame_sequences source, "
                "or huggingface_files with image_field"
            )
        if not ok:
            raise ValueError(f"modality={self.modality!r} needs {expected}.")
        keys = [label.key for label in self.labels]
        if len(set(keys)) != len(keys):
            raise ValueError("deep_learning.labels keys must be unique.")
        if isinstance(source, HuggingFaceImageFolderSource | HuggingFaceFilesSource):
            unknown = set(source.label_map.values()) - set(keys)
            if unknown:
                raise ValueError(f"{source.type} label_map values {sorted(unknown)} are not label keys.")
        if isinstance(source, HttpFrameSequencesSource):
            unknown = {source.negative_label, source.positive_label} - set(keys)
            if unknown:
                raise ValueError(f"http_frame_sequences labels {sorted(unknown)} are not label keys.")
        return self

    @model_validator(mode="after")
    def _task_settings(self) -> DeepLearningConfig:
        """Each task gets exactly the knobs it uses — an anomaly detector has no epochs,
        a fine-tune has no memory bank — so a typo'd scenario fails at seed time, not
        halfway through a GPU run.
        """
        budgets = {"gpu": self.training.gpu, "cpu": self.training.cpu}
        if self.task == "classification":
            if self.anomaly is not None:
                raise ValueError("deep_learning.anomaly is only for task='anomaly_detection'.")
            for name, budget in budgets.items():
                if budget.epochs is None or budget.learning_rate is None:
                    raise ValueError(f"training.{name} needs epochs and learning_rate for task='classification'.")
            return self
        if self.modality != "image" or self.anomaly is None:
            raise ValueError("task='anomaly_detection' needs modality='image' and an `anomaly` block.")
        if len(self.labels) != 2:
            raise ValueError("task='anomaly_detection' needs exactly two labels (normal, anomalous).")
        if self.anomaly.normal_label not in {label.key for label in self.labels}:
            raise ValueError(f"anomaly.normal_label {self.anomaly.normal_label!r} is not a label key.")
        if not self.training.calibration_holdout_fraction:
            # The training (and validation) data are normal-only: P(anomaly) can only be
            # fitted on a slice of the labelled test pool.
            raise ValueError("task='anomaly_detection' needs training.calibration_holdout_fraction > 0.")
        for name, budget in budgets.items():
            if budget.memory_bank_size is None:
                raise ValueError(f"training.{name} needs memory_bank_size for task='anomaly_detection'.")
        return self


class DeepLearningServices(BaseModel):
    """Names of the services that implement a `deep_learning` scenario."""

    training: str
    inference: str


class DataProductServices(BaseModel):
    """Names of the services that implement a `data_product` scenario."""

    ingest: str
    transform: str
    api: str
    assistant: str


class DocumentChunking(BaseModel):
    """Chunking config for a `conversational_rag` scenario."""

    strategy: str
    chunk_size: int
    chunk_overlap: int


class DocumentEmbedding(BaseModel):
    """Embedding model config for a `conversational_rag` scenario."""

    model: str


class GithubDocsSource(BaseModel):
    """Fetch seed documents straight from a public GitHub repo folder at bootstrap
    time, instead of a locally tracked `seed_prefix` folder — for reference docs that
    should stay in sync with an upstream repo rather than being copy-pasted into this one.
    """

    repo: str  # "owner/name"
    path: str  # folder path within the repo, e.g. "reference"
    ref: str = "main"


# Where a tenant's knowledge graph lives in the scenario's bucket (next to raw_prefix).
KNOWLEDGE_GRAPH_KEY = "kg/graph.json"
# Edge kinds a knowledge graph's retrieval treats as structure, never as citable facts:
# concept -> the document node it was extracted from, and the synonymy edges etl-vectorize
# infers between near-identical concepts (HippoRAG 2) so relevance flows across wordings.
KNOWLEDGE_GRAPH_DOCUMENT_KIND = "cited_in"
KNOWLEDGE_GRAPH_SYNONYM_KIND = "similar_to"


class KnowledgeGraphConfig(BaseModel):
    """A knowledge graph shipped with a `conversational_rag` scenario's documents: a
    `network_graph.NetworkGraph` JSON (`seed_file`, relative to the scenario directory)
    whose entity nodes are typed concepts (`type` = ontology class) and whose edges are
    relations with a `citation` and a verbatim `evidence` quote — plus one node per source
    document (`citation` = its file name under `raw_prefix`), which every concept extracted
    from it points at with a `cited_in` edge (HippoRAG 2's passage nodes). etl-vectorize
    bootstraps it into the tenant's bucket (`KNOWLEDGE_GRAPH_KEY`) and indexes its nodes
    and relations in `kg_collection_name`; rag-agent then answers through graph retrieval
    (seed linking + Personalized PageRank) instead of plain top-k chunks. The bounds keep
    each tool result — the prompt the LLM pays for — small.
    """

    seed_file: str
    max_triples: int = Field(default=30, ge=5, le=80)  # relations per graph_search result
    max_passages: int = Field(default=2, ge=0, le=5)  # document chunks per graph_search result
    hops: int = Field(default=2, ge=1, le=3)  # radius around the seed concepts


class DocumentToolConfig(BaseModel):
    """The document search a `tabular_ml` scenario's assistant gets as one more tool, next
    to its dataset/prediction tools — e.g. the regulations an application is judged by.

    `name`/`description` are what the model sees (so they say *when* to call it, in the
    scenario's language); `label` is how ui-react names the source of an answer that used
    it; `sample_questions` are the chat's suggestions in its documents-only mode, where the
    assistant is given this tool alone. `max_calls_per_run` bounds the prompt each answer
    pays for (every result is re-sent on each following model call).
    """

    name: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    label: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=20, max_length=800)
    sample_questions: list[str] = Field(default_factory=list, max_length=20)
    max_calls_per_run: int = Field(default=3, ge=1, le=4)


class DocumentsConfig(BaseModel):
    """Source-document config for a `conversational_rag` scenario (or the document tool of
    an `assisted_form`/`tabular_ml` one — see `tool`).

    At least one of `seed_prefix` (a tracked local folder, relative to the scenario's
    directory) or `github_source` (a public GitHub repo folder) must provide the demo
    bootstrap documents — see `etl_vectorize.core.vectorize.ensure_raw_docs`. When both
    are set, `github_source` is tried first and `seed_prefix` is the offline/rate-limit
    fallback if that fetch fails, so upstream stays the source of truth without a
    GitHub outage or unauthenticated-rate-limit hit taking the scenario's RAG index
    down entirely.
    """

    bucket: str
    raw_prefix: str
    seed_prefix: str | None = None
    github_source: GithubDocsSource | None = None
    chunking: DocumentChunking
    embedding: DocumentEmbedding
    knowledge_graph: KnowledgeGraphConfig | None = None
    # tabular_ml only (required there): the assistant tool that searches these documents.
    tool: DocumentToolConfig | None = None

    @model_validator(mode="after")
    def _at_least_one_seed_source(self) -> DocumentsConfig:
        if self.seed_prefix is None and self.github_source is None:
            raise ValueError("DocumentsConfig requires at least one of seed_prefix or github_source.")
        return self


class VectorStoreConfig(BaseModel):
    """Vector store config for a `conversational_rag` scenario."""

    backend: Literal["qdrant"]
    collection_prefix: str
    top_k: int


# The tools each kind's MCP door can expose (docs/adr/0019): rag-agent's read-only document tools,
# and data-api's governed data tools (the same operations as its REST routes and the assistant's).
MCP_DOCUMENT_TOOLS = ("list_sources", "search_documents", "read_document")
MCP_DATA_TOOLS = ("list_metrics", "query_metric", "search_records", "get_record", "data_health", "run_sql")
# tabular_ml (docs/adr/0031): the assistant's door. The model tools fit any tabular scenario (score_record: a classifier
# or a regressor, not a forecast or a recommender); the drought tools need `analysis_toolset: drought_watch`.
MCP_MODEL_TOOLS = ("describe_model", "score_record")
MCP_DROUGHT_TOOLS = (
    "drought_state",
    "storage_forecast",
    "what_if",
    "least_restrictive_measures",
    "search_drought_plan",
    "data_quality",
    "weekly_bulletin",
)
MCP_TOOLS_BY_KIND: dict[str, tuple[str, ...]] = {
    "conversational_rag": MCP_DOCUMENT_TOOLS,
    "data_product": MCP_DATA_TOOLS,
    "tabular_ml": MCP_MODEL_TOOLS + MCP_DROUGHT_TOOLS,
}


class McpConfig(BaseModel):
    """Opts a scenario into MCP (docs/adr/0019):

    - `expose`: the tools its kind's door serves at `/mcp/{scenario_slug}` (`MCP_TOOLS_BY_KIND`):
      rag-agent's read-only document tools over the caller's own tenant's indexed documents,
      data-api's governed data tools under the data product's access policy, or the assistant's
      model and drought tools for a tabular scenario (docs/adr/0031).
    - `consume` (conversational_rag only): scenarios whose MCP doors this scenario's chat may use
      when the user picks "via MCP". Only doors on the same rag-agent instance, so this list is the
      allow-list.

    Absent = no MCP; the scenario behaves as before.
    """

    expose: list[str] = Field(default=[], max_length=len(MCP_MODEL_TOOLS) + len(MCP_DROUGHT_TOOLS))
    consume: list[str] = Field(default=[], max_length=5)

    @model_validator(mode="after")
    def _a_door_or_a_consumer(self) -> McpConfig:
        if not self.expose and not self.consume:
            raise ValueError("mcp needs expose and/or consume.")
        if len(set(self.expose)) != len(self.expose):
            raise ValueError("mcp.expose lists a tool twice.")
        if len(set(self.consume)) != len(self.consume):
            raise ValueError("mcp.consume lists a scenario twice.")
        for slug in self.consume:
            if not _MCP_SLUG.match(slug):
                raise ValueError(f"mcp.consume entry {slug!r} is not a scenario slug.")
        return self


_MCP_SLUG = re.compile(r"^[a-z0-9_]+\Z")


_SAFE_ORG_ID = re.compile(r"^[A-Za-z0-9_-]+\Z")  # same alphabet as storage.py / cache.py


def _checked_org_id(org_id: str) -> str:
    if not _SAFE_ORG_ID.match(org_id):
        raise ValueError(f"Invalid org id {org_id!r}: must match {_SAFE_ORG_ID.pattern}.")
    return org_id


def qdrant_collection_name(vector_store: VectorStoreConfig, org_id: str) -> str:
    """Per-tenant Qdrant collection name: '{collection_prefix}__{org_id}' — the single
    source of truth etl-vectorize (writer) and rag-agent (reader) both call, so the
    two can't drift out of sync on where a tenant's vectors live.
    """
    return f"{vector_store.collection_prefix}__{_checked_org_id(org_id)}"


def kg_collection_name(vector_store: VectorStoreConfig, org_id: str) -> str:
    """Per-tenant Qdrant collection of a knowledge graph's nodes and relations (see
    `KnowledgeGraphConfig`) — shared by etl-vectorize (writer) and rag-agent (reader)."""
    return f"{vector_store.collection_prefix}_kg__{_checked_org_id(org_id)}"


class RagServices(BaseModel):
    """Names of the services that implement a `conversational_rag` scenario."""

    etl: str
    agent: str


class RequiredIf(BaseModel):
    """Generic conditional-requirement rule for a `FormFieldSpec`: the field becomes
    required only when *another* field (any field, not necessarily the scenario's
    classification field) currently holds one of `in_values`. Kept generic — not tied
    to classification — so a future `assisted_form` scenario can condition any field
    on any other field without a shared-schema change.
    """

    field: str
    in_values: list[str]


class FormFieldSpec(BaseModel):
    """One field in an `assisted_form` scenario's form — drives ui-react's generic
    form renderer the same way `FeatureUI` drives the tabular_ml prediction form.

    `validation` is a small set of reusable primitives — `pattern`/`min_length`
    supply the scenario-specific detail as plain data. The two checksum primitives
    are published algorithms a scenario opts into per field, never applied
    implicitly: `iban` (ISO 13616 mod-97, international) and `es_nif` (the Spanish
    DNI/NIE control letter, mod-23) — an OCR or typing slip in a document number is
    caught at the form, not days later by a clerk.

    Every value travels as a string: a `checkbox` is "true" when ticked (anything
    else is unticked), `number`/`currency` are plain decimals ("1234.56", a comma
    decimal separator is accepted too), `date` is ISO "YYYY-MM-DD".

    `casilla`/`section`/`span` only matter to a form with `sections` (the official,
    paper-like layout): the printed box number, the section the box sits in, and
    its width on a 12-column grid.
    """

    id: str
    label: str
    type: Literal["text", "textarea", "email", "tel", "select", "date", "checkbox", "number", "currency"]
    required: bool = False
    required_if: RequiredIf | None = None
    options: list[str] | None = None  # for type="select"
    validation: Literal["none", "email", "phone", "pattern", "min_length", "iban", "es_nif"] = "none"
    pattern: str | None = None  # for validation="pattern"
    min_length: int | None = None  # for validation="min_length"
    helper_text: str | None = None
    casilla: str | None = None  # printed box number, e.g. "01"
    section: str | None = None  # a FormSection id (required once the form has sections)
    span: int | None = Field(default=None, ge=1, le=12)  # grid columns; None = the type's default width

    @model_validator(mode="after")
    def _validation_params_present(self) -> FormFieldSpec:
        if self.validation == "pattern" and not self.pattern:
            raise ValueError(f"field {self.id!r}: validation='pattern' requires `pattern`.")
        if self.validation == "min_length" and self.min_length is None:
            raise ValueError(f"field {self.id!r}: validation='min_length' requires `min_length`.")
        if self.type == "select" and not self.options:
            raise ValueError(f"field {self.id!r}: type='select' requires `options`.")
        return self


class FormSection(BaseModel):
    """A numbered band of an official-layout form ("1 · Datos del solicitante").

    Sections are numbered by the renderer in display order, so a specific model's
    sections continue the numbering of the shared ones. A shared section is drawn
    `before` the selected variant's own sections (identification, representative) or
    `after` them (place, date and signature).
    """

    id: str
    title: str
    note: str | None = None  # small print under the band, e.g. "Marque con una X"
    placement: Literal["before", "after"] = "before"


class FormVariant(BaseModel):
    """One specific model of a multi-model form — selected when the form's
    `classification_field` holds `key`. Its `fields` exist (and are validated) only
    while it is selected, on top of the form's shared fields, so the general form
    and every specific form share one identification block but each prints its own
    model code, title and boxes.
    """

    key: str  # one of FormConfig.classification_options
    code: str  # e.g. "Modelo DC-30"
    title: str  # e.g. "Declaración de cambio de domicilio fiscal"
    summary: str | None = None  # one line on when to use it (UI + prompt)
    sections: list[FormSection] = []
    fields: list[FormFieldSpec] = []


class SampleUpload(BaseModel):
    """A fictional document a user can drop into the chat with one click (e.g. a
    specimen ID card) — `file` lives in the scenario's `sample_uploads/` folder and is
    served, entitlement-checked, by the scenario's form agent."""

    file: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")
    label: str
    description: str | None = None


class FormConfig(BaseModel):
    """Form config for an `assisted_form` scenario.

    `classification_field`/`classification_options` are optional: set them only when
    the scenario wants the assistant to categorize the request via RAG (see
    `documents`/`vector_store`, reused as-is from `conversational_rag`) — a scenario
    with no such concept (a plain contact/intake form) simply omits both, and its
    agent runs with no retrieval tool at all.

    A form with `sections` renders as an official, paper-like sheet (numbered bands
    and boxes); one with `variants` is a family of models — a general one plus
    specific ones — sharing `fields`, with `general_variant` as the fallback when no
    specific model fits the request. `locale` picks the language of the validation
    messages and of the sheet's/PDF's own wording ("Casilla", "Firma"...).
    """

    title: str
    fields: list[FormFieldSpec]
    classification_field: str | None = None
    classification_options: list[str] | None = None
    locale: Literal["en", "es"] = "en"
    issuer: str | None = None  # e.g. "Agencia Tributaria de Villaclara" (a fictional body)
    issuer_unit: str | None = None  # e.g. "Sede electrónica · Oficina virtual"
    code: str | None = None  # model code printed when no variant is selected
    sections: list[FormSection] = []
    variants: list[FormVariant] = []
    general_variant: str | None = None
    sample_uploads: list[SampleUpload] = []
    # Shared field ids whose values, joined, name the applicant on the filing receipt
    # and the signature line (e.g. [nombre, primer_apellido, segundo_apellido, nif]).
    applicant_fields: list[str] = []

    @model_validator(mode="after")
    def _classification_field_is_a_real_field(self) -> FormConfig:
        if self.classification_field is None:
            return self
        if self.classification_field not in {f.id for f in self.fields}:
            raise ValueError(f"classification_field {self.classification_field!r} is not among `fields`.")
        if not self.classification_options:
            raise ValueError("classification_field is set but classification_options is empty.")
        return self

    @model_validator(mode="after")
    def _variants_and_sections_are_consistent(self) -> FormConfig:
        """Fail fast on a layout the renderer/validator can't place: a field in no (or
        an unknown) section, a variant keyed to no classification option, a duplicated
        field id or box number within one printable model."""
        if self.variants:
            if self.classification_field is None or not self.classification_options:
                raise ValueError("form.variants requires classification_field/classification_options.")
            keys = [v.key for v in self.variants]
            if len(keys) != len(set(keys)) or set(keys) - set(self.classification_options):
                raise ValueError(f"form.variants keys {keys} must be unique classification_options.")
            if not self.sections:
                raise ValueError("form.variants requires shared `sections` (the official layout).")
        if self.general_variant is not None and self.general_variant not in {v.key for v in self.variants}:
            raise ValueError(f"form.general_variant {self.general_variant!r} is not a variant key.")

        all_ids = [f.id for f in self.fields] + [f.id for v in self.variants for f in v.fields]
        duplicated = sorted({i for i in all_ids if all_ids.count(i) > 1})
        if duplicated:
            raise ValueError(f"form field ids must be unique across shared fields and variants: {duplicated}.")

        shared_sections = {s.id for s in self.sections}
        for variant in (None, *self.variants):
            fields = self.fields if variant is None else self.fields + variant.fields
            allowed = shared_sections | ({s.id for s in variant.sections} if variant else set())
            where = "form" if variant is None else f"form variant {variant.key!r}"
            for spec in fields if self.sections else ():
                # The classification field is drawn as the model switcher, not a box.
                if spec.id != self.classification_field and spec.section not in allowed:
                    raise ValueError(
                        f"{where}: field {spec.id!r} section {spec.section!r} is not one of {sorted(allowed)}."
                    )
            boxes = [f.casilla for f in fields if f.casilla is not None]
            if len(boxes) != len(set(boxes)):
                raise ValueError(f"{where}: casilla numbers must be unique, got {boxes}.")
        if not self.sections and any(f.section for f in self.fields):
            raise ValueError("a form field sets `section` but the form defines no `sections`.")
        unknown = sorted(set(self.applicant_fields) - {f.id for f in self.fields})
        if unknown:
            raise ValueError(f"form.applicant_fields {unknown} are not shared field ids.")
        return self

    def variant_for(self, values: dict[str, str]) -> FormVariant | None:
        """The variant the current values select (None: no variants, or none chosen yet)."""
        if self.classification_field is None:
            return None
        key = values.get(self.classification_field, "")
        return next((v for v in self.variants if v.key == key), None)

    def active_fields(self, values: dict[str, str]) -> list[FormFieldSpec]:
        """Shared fields plus the selected variant's own — what is validated, printed
        and submitted for these values."""
        variant = self.variant_for(values)
        return self.fields + (variant.fields if variant else [])


class FormServices(BaseModel):
    """Names of the services that implement an `assisted_form` scenario."""

    etl: str
    agent: str


class ChatConfig(BaseModel):
    """Personalizes the scenario's chat assistant, regardless of `kind`.

    `context` grounds the system prompt for `assistant` (tabular_ml) and, for
    `rag-agent` (conversational_rag), also grounds its judgment of whether a
    question is in-domain enough to call the retrieval tool at all. `sample_questions`
    is surfaced as clickable suggestions in `ui-react`.
    """

    context: str
    sample_questions: list[str] = []


class DatasetCredits(BaseModel):
    """Attribution for a scenario's real-world dataset — surfaced to the end user
    (`ui-react`'s Data tab) alongside `description`, not just left in a YAML comment.
    `None` for a scenario whose content is original (e.g. `ai_circus_reference`),
    rather than ported from a public dataset.
    """

    source: str  # e.g. "Kaggle", "AWS Supply Chain Workshop", "UCI Machine Learning Repository"
    url: str
    note: str | None = None


def base_scenario_slug(address: str) -> str:
    """The scenario a model address (`slug` or `slug~id`, see ExtraModel) belongs to."""
    return address.split(MODEL_ADDRESS_SEPARATOR, 1)[0]


class StoryFlowStep(BaseModel):
    """One box of a scenario story's flow diagram, read left to right: where the data comes from, what
    checks it, what the model does, what is decided and by whom. `tab` (see `StoryConfig`) makes the box a
    link to the workspace tab that shows that step."""

    title: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=300)
    kind: Literal["source", "quality", "rules", "model", "decision", "person", "output", "assistant"]
    tab: str | None = None


class StoryDataSource(BaseModel):
    """Where one input of the scenario comes from, shown on its Overview so provenance is never hidden.

    `origin`: `synthetic` (generated for this repository; `provider` names the generator), `public` (a published
    dataset; `url` and `license` say whose), `official` (official texts such as a regulation)."""

    name: str = Field(min_length=1, max_length=60)
    kind: Literal["table", "series", "stream", "messages", "network", "documents", "images"]
    origin: Literal["synthetic", "public", "official"]
    provider: str = Field(min_length=1, max_length=200)
    feeds: str = Field(min_length=1, max_length=300)
    url: str | None = None
    license: str | None = Field(default=None, max_length=120)
    period: str | None = Field(default=None, max_length=60)
    size: str | None = Field(default=None, max_length=80)


class StoryValue(BaseModel):
    """One headline figure of what the scenario changes (`value` short, e.g. "180 days")."""

    label: str = Field(min_length=1, max_length=60)
    value: str = Field(min_length=1, max_length=24)
    note: str | None = Field(default=None, max_length=160)


class StoryModel(BaseModel):
    """The business question one model of the scenario answers: `model` is `main` or an `extra_models` id."""

    model: str
    question: str = Field(min_length=1, max_length=200)
    used_by: str | None = Field(default=None, max_length=120)


class StoryDemoStep(BaseModel):
    """One step of the presenter's script: the tab to open (on a model tab, `section` picks Predictions or
    Insights), what to point at, what to say, and optionally a question to ask the assistant there."""

    title: str = Field(min_length=1, max_length=60)
    tab: str
    section: Literal["predictions", "insights"] | None = None
    show: str = Field(min_length=1, max_length=400)
    say: str = Field(min_length=1, max_length=500)
    ask: str | None = Field(default=None, max_length=200)


class StoryDemo(BaseModel):
    """A guided demo of the scenario, run from its Overview: a stepper walks the tabs in this order."""

    minutes: int = Field(ge=1, le=60)
    steps: list[StoryDemoStep] = Field(min_length=2, max_length=12)


class StoryFieldNote(BaseModel):
    """Where a fictional scenario comes from in its author's own work, shown on its Overview ("From the field").

    Pure attribution, always anonymised: `role` and `sector` are generic ("Process engineer", "a photovoltaic cell
    manufacturer"), never an employer, client or person's name; every number in the scenario stays synthetic."""

    author: str = Field(min_length=1, max_length=80)
    role: str = Field(min_length=1, max_length=80)
    sector: str = Field(min_length=1, max_length=120)
    years: str | None = Field(default=None, max_length=20)  # e.g. "2005-2008"
    text: str = Field(min_length=1, max_length=400)


class StoryConfig(BaseModel):
    """The scenario told for someone with no context — rendered as its Overview tab, for every kind.

    Pure content, like `tutorial`: the problem and who decides, today against with this, a flow diagram whose
    boxes link to the tabs, where every input comes from, the question each model answers, and a presenter's
    demo script. Tabs depend on the kind (`ScenarioDefinition.story_tabs`): tabular_ml has `overview`, `data`,
    `assistant` (opens the chat), `tutorial`, `model` / `extra` (the main model and its `ui_extras` tab) and
    `model:<id>` / `extra:<id>`; conversational_rag `assistant` (the chat), `library`, `architecture`;
    assisted_form `assistant` (the form and its chat), `cases`; deep_learning `data`, `predict`, `insights`,
    `extra`; data_product `tour`, `data`, `flow`, `dashboards`, `explore`, `quality`, `insights`, `shop`,
    `assistant`; any kind with an MCP door `mcp`.
    """

    headline: str = Field(min_length=1, max_length=120)
    problem: str = Field(min_length=1, max_length=600)
    audience: list[str] = Field(default=[], max_length=4)
    today: str | None = Field(default=None, max_length=400)
    with_ai: str | None = Field(default=None, max_length=400)
    value: list[StoryValue] = Field(default=[], max_length=4)
    flow: list[StoryFlowStep] = Field(min_length=3, max_length=7)
    data_sources: list[StoryDataSource] = Field(min_length=1, max_length=8)
    models: list[StoryModel] = Field(default=[], max_length=6)
    demo: StoryDemo | None = None
    # Optional "From the field" attribution of a fictional scenario to its author's experience (StoryFieldNote).
    field_note: StoryFieldNote | None = None


class ExtraModel(BaseModel):
    """One more model of a `tabular_ml` scenario, next to its main `model:` (docs/adr/0018).

    Addressed as `slug~id`. Its own bucket keeps its data and artifacts apart from the
    scenario's other models; every rule of its task type holds through `model_views()`.
    """

    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")
    title: str = Field(min_length=1, max_length=40)
    dataset: TabularDataset
    model: TabularModel
    time_series: TimeSeriesConfig | None = None
    recommender: RecommenderConfig | None = None
    ui_extras: UiExtras | None = None


class ScenarioDefinition(BaseModel):
    """Full scenario.yaml schema, discriminated by `kind`."""

    slug: str
    kind: Literal["tabular_ml", "conversational_rag", "assisted_form", "deep_learning", "data_product"]
    title: str
    description: str
    role_required: str
    icon: str
    industry: Industry
    chat: ChatConfig
    credits: DatasetCredits | None = None
    # Optional, owner-declared AI-system metadata for external governance tooling (see
    # ai_circus_shared.governance); absent = nothing declared, behaviour unchanged.
    governance: GovernanceConfig | None = None

    dataset: TabularDataset | None = None
    model: TabularModel | None = None
    # tabular_ml with model.task_type: forecast only — the series layout (see TimeSeriesConfig).
    time_series: TimeSeriesConfig | None = None
    # tabular_ml with model.task_type: recommendation only — see RecommenderConfig.
    recommender: RecommenderConfig | None = None
    # tabular_ml only — more models in this scenario (see ExtraModel, docs/adr/0018).
    extra_models: list[ExtraModel] = []
    # The main model's tab name when there are extra models (None = "ML model").
    main_model_title: str | None = Field(default=None, max_length=40)
    # Set only on a view from model_views(): which of the scenario's extra models it is.
    model_id: str | None = None
    documents: DocumentsConfig | None = None
    vector_store: VectorStoreConfig | None = None
    form: FormConfig | None = None
    deep_learning: DeepLearningConfig | None = None
    # data_product only — sources, contracts, transforms, serving and access of a governed
    # data product (see ai_circus_shared.data_product and docs/data-platform/).
    data_product: DataProductConfig | None = None
    # tabular_ml / deep_learning — opts this scenario into one of ui-react's generic 5th
    # workspace tabs (see UiExtras above); conversational_rag — the knowledge-graph panel.
    # None (the common case) means the plain workspace every scenario of that kind gets.
    ui_extras: UiExtras | None = None
    # tabular_ml only — a named toolset the assistant adds to the model tools, reading the scenario's own committed
    # artifacts (public data, identical for every tenant; the entitlement check still gates the chat). The names are a
    # closed list the assistant implements, never a path or a module a scenario file can point at.
    analysis_toolset: Literal["drought_watch"] | None = None
    # tabular_ml only — adds a guided "Tutorial" tab (see TutorialConfig).
    tutorial: TutorialConfig | None = None
    # Any kind — the scenario told for someone with no context: its Overview tab (StoryConfig, `story_tabs`).
    story: StoryConfig | None = None
    # tabular_ml with a text feature only — an LLM rubric check (see RubricCheckConfig).
    rubric_check: RubricCheckConfig | None = None
    # conversational_rag only — its MCP door and the doors its chat may use (see McpConfig).
    mcp: McpConfig | None = None
    services: TabularServices | RagServices | FormServices | DeepLearningServices | DataProductServices

    @model_validator(mode="after")
    def _deep_learning_block_matches_kind(self) -> ScenarioDefinition:
        """`deep_learning` is required for (and only for) kind=deep_learning, and each
        ui_extras renderer only ever receives the kind of scenario it was written for.
        """
        is_dl = self.kind == "deep_learning"
        if is_dl != (self.deep_learning is not None):
            raise ValueError("kind='deep_learning' requires a `deep_learning` block (and only that kind may set one).")
        if is_dl and not isinstance(self.services, DeepLearningServices):
            raise ValueError("kind='deep_learning' requires services: {training, inference}.")
        is_data = self.kind == "data_product"
        if is_data != (self.data_product is not None):
            raise ValueError("kind='data_product' requires a `data_product` block (and only that kind may set one).")
        if is_data and not isinstance(self.services, DataProductServices):
            raise ValueError("kind='data_product' requires services: {ingest, transform, api, assistant}.")
        if is_data and (self.dataset is not None or self.model is not None or self.form is not None):
            raise ValueError("kind='data_product' does not take dataset/model/form blocks.")
        if self.ui_extras is None:
            return self
        if is_data:
            raise ValueError("ui_extras is not available for kind='data_product' (DataProductView is its renderer).")
        allowed = {
            "deep_learning": _DEEP_LEARNING_UI_EXTRAS,
            "conversational_rag": _RAG_UI_EXTRAS,
            "assisted_form": _FORM_UI_EXTRAS,
        }.get(self.kind, _TABULAR_UI_EXTRAS)
        if not isinstance(self.ui_extras, allowed):
            raise ValueError(f"ui_extras kind {self.ui_extras.kind!r} is not available for kind={self.kind!r}.")
        if isinstance(self.ui_extras, KnowledgeGraphExtra) and (
            self.documents is None or self.documents.knowledge_graph is None
        ):
            raise ValueError("ui_extras.knowledge_graph requires documents.knowledge_graph.")
        return self

    @model_validator(mode="after")
    def _time_series_matches_forecast(self) -> ScenarioDefinition:
        """`time_series` is required for (and only for) `model.task_type: forecast`; its columns are
        exactly the scenario's features (series ids + static + exogenous) and the time column is
        neither a feature nor the target; nothing that scores independent rows applies to it.
        """
        forecast = self.model is not None and self.model.task_type == "forecast"
        if forecast != (self.time_series is not None):
            raise ValueError("`time_series` is required for (and only for) model.task_type: forecast.")
        if isinstance(self.ui_extras, ForecastBoardExtra) and not forecast:
            raise ValueError("ui_extras.forecast_board requires model.task_type: forecast.")
        if not forecast or self.dataset is None or self.time_series is None:
            return self
        ts, ds = self.time_series, self.dataset
        if (QUANTILE_CANDIDATE in self.model.candidates) != bool(ts.horizons):  # type: ignore[union-attr]
            raise ValueError(
                f"time_series.horizons is required for (and only for) the {QUANTILE_CANDIDATE!r} candidate."
            )
        if ts.horizons and (ts.prediction_intervals != [80] or len(ts.series_id_columns) != 1):
            raise ValueError(
                f"{QUANTILE_CANDIDATE!r} gives the p10-p90 band: prediction_intervals must be [80], "
                "and the series are identified by exactly one column."
            )
        expected = [*ts.series_id_columns, *ts.static_features, *ts.exogenous_features]
        if set(ds.feature_columns) != set(expected):
            raise ValueError(
                "a forecast scenario's dataset.feature_columns must be exactly time_series' series ids + "
                f"static + exogenous features (missing {sorted(set(expected) - set(ds.feature_columns))}, "
                f"extra {sorted(set(ds.feature_columns) - set(expected))})."
            )
        if ts.time_column in {ds.target, *ds.feature_columns}:
            raise ValueError("time_series.time_column must be neither the target nor a feature.")
        not_numeric = [c for c in ts.exogenous_features if ds.feature_schema[c].type != "numeric"]
        if not_numeric:
            raise ValueError(f"time_series.exogenous_features must be numeric: {not_numeric}.")
        if ds.business_rules is not None or ds.graph is not None or ds.text_columns():
            raise ValueError("business_rules, graph and free-text features are not available for forecast.")
        if self.ui_extras is not None and not isinstance(self.ui_extras, _FORECAST_UI_EXTRAS):
            raise ValueError(f"ui_extras kind {self.ui_extras.kind!r} is not available for a forecast scenario.")
        if isinstance(self.ui_extras, ForecastBoardExtra):
            unknown = sorted({lever.feature for lever in self.ui_extras.levers} - set(ts.exogenous_features))
            if unknown:
                raise ValueError(f"ui_extras.forecast_board levers must shift exogenous features, not {unknown}.")
            series = ds.feature_schema.get(ts.series_id_columns[0]) if ts.series_id_columns else None
            known = set(getattr(series, "options", None) or [])
            board_map = self.ui_extras.map
            named = set(self.ui_extras.series_labels)
            if board_map is not None:
                named |= {s.series for s in board_map.sites} | {s.group for s in board_map.sites if s.group}
            if known and named - known:
                raise ValueError(
                    "ui_extras.forecast_board names series that are not in the series options: "
                    f"{sorted(named - known)}."
                )
        if self.tutorial is not None:
            raise ValueError("tutorial is not available for a forecast scenario yet.")
        return self

    @model_validator(mode="after")
    def _recommender_matches_recommendation(self) -> ScenarioDefinition:
        """`recommender` is required for (and only for) `model.task_type: recommendation`, reads real
        columns, and nothing that scores independent rows applies to it."""
        recommending = self.model is not None and self.model.task_type == "recommendation"
        if recommending != (self.recommender is not None):
            raise ValueError("`recommender` is required for (and only for) model.task_type: recommendation.")
        if self.recommender is None or self.dataset is None:
            return self
        config, ds = self.recommender, self.dataset
        unknown = {config.basket_column, config.item_column, config.label_column} - set(ds.feature_columns)
        if unknown:
            raise ValueError(f"recommender columns must be dataset.feature_columns (got {sorted(unknown)}).")
        if self.ui_extras is not None or self.tutorial is not None or ds.business_rules is not None:
            raise ValueError("ui_extras, tutorial and business_rules are not available for a recommendation.")
        return self

    @model_validator(mode="after")
    def _extra_models_are_valid_views(self) -> ScenarioDefinition:
        """Extra models belong to a tabular_ml scenario, each in its own bucket, and each one
        passes every rule above as a scenario of its own (a forecast has no row-scoring tab, ...).
        """
        if self.model_id is None and MODEL_ADDRESS_SEPARATOR in self.slug:
            raise ValueError(f"slug must not contain {MODEL_ADDRESS_SEPARATOR!r}: it separates a model's address.")
        if self.model_id is None:  # a view has no extra_models: its offers were checked on the scenario
            self._check_next_best_offers()
        if not self.extra_models:
            return self
        if self.kind != "tabular_ml":
            raise ValueError("extra_models is only available for kind='tabular_ml'.")
        ids = [extra.id for extra in self.extra_models]
        if len(ids) != len(set(ids)):
            raise ValueError(f"extra_models ids must be distinct (got {ids}).")
        assert self.dataset is not None
        buckets = [self.dataset.bucket, *(extra.dataset.bucket for extra in self.extra_models)]
        if len(buckets) != len(set(buckets)):
            raise ValueError(f"every model needs its own dataset.bucket (got {buckets}).")
        for extra in self.extra_models:
            if isinstance(extra.ui_extras, CaseDeskExtra):
                raise ValueError("ui_extras.case_desk calls the assistant by scenario: main model only.")
        self.model_views()
        return self

    def _check_next_best_offers(self) -> None:
        """A `next_best_offer` names models of this scenario: a classifier over the same features
        as the watchlist's own model, and a recommender."""
        by_id = {extra.id: extra for extra in self.extra_models}
        watchlists = [(self.dataset, self.ui_extras), *((e.dataset, e.ui_extras) for e in self.extra_models)]
        for dataset, extras in watchlists:
            if not isinstance(extras, RiskWatchlistExtra) or extras.next_best_offer is None or dataset is None:
                continue
            offer, where = extras.next_best_offer, "ui_extras.risk_watchlist.next_best_offer"
            propensity = by_id.get(offer.propensity_model)
            if propensity is None or propensity.model.task_type != "classification":
                raise ValueError(
                    f"{where}.propensity_model must be a classification extra model, got {offer.propensity_model!r}."
                )
            if propensity.dataset.feature_columns != dataset.feature_columns:
                raise ValueError(f"{where}.propensity_model must read the same feature_columns as the watchlist model.")
            if offer.recommender is not None:
                recommender = by_id.get(offer.recommender)
                if recommender is None or recommender.model.task_type != "recommendation":
                    raise ValueError(
                        f"{where}.recommender must be a recommendation extra model, got {offer.recommender!r}."
                    )

    def model_views(self) -> dict[str, ScenarioDefinition]:
        """Every model of this scenario by address, as a complete definition: the main model is the
        scenario itself, an extra one the scenario with that model's blocks in place of the main ones.
        Tutorials, stories, MCP doors, rubric checks and documents belong to the scenario, so a view has none.
        """
        views: dict[str, ScenarioDefinition] = {self.slug: self}
        fields = {name: getattr(self, name) for name in type(self).model_fields}
        for extra in self.extra_models:
            address = f"{self.slug}{MODEL_ADDRESS_SEPARATOR}{extra.id}"
            views[address] = ScenarioDefinition.model_validate(
                {
                    **fields,
                    "slug": address,
                    "model_id": extra.id,
                    "title": extra.title,
                    "dataset": extra.dataset,
                    "model": extra.model,
                    "time_series": extra.time_series,
                    "recommender": extra.recommender,
                    "ui_extras": extra.ui_extras,
                    "extra_models": [],
                    "tutorial": None,
                    "story": None,
                    "mcp": None,
                    "rubric_check": None,
                    "documents": None,
                    "vector_store": None,
                }
            )
        return views

    @model_validator(mode="after")
    def _deep_learning_ui_extras_reference_real_labels(self) -> ScenarioDefinition:
        """Fail fast if a triage lane / reading-room positive label names a class the
        model doesn't have, or a class is routed to no lane (or to two) — the board
        would silently drop those messages.
        """
        dl, extras = self.deep_learning, self.ui_extras
        if dl is None or extras is None:
            return self
        keys = [label.key for label in dl.labels]
        if isinstance(extras, TriageBoardExtra):
            routed = [key for lane in extras.lanes for key in lane.labels]
            unknown = set(routed) - set(keys)
            if unknown:
                raise ValueError(f"ui_extras.triage_board lanes name unknown labels {sorted(unknown)}.")
            duplicated = sorted({key for key in routed if routed.count(key) > 1})
            unrouted = sorted(set(keys) - set(routed))
            if duplicated or unrouted:
                raise ValueError(
                    f"ui_extras.triage_board must route every label to exactly one lane "
                    f"(duplicated={duplicated}, unrouted={unrouted})."
                )
        if isinstance(extras, ReadingRoomExtra):
            if dl.modality != "image":
                raise ValueError("ui_extras.reading_room requires modality='image'.")
            if extras.positive_label not in keys:
                raise ValueError(f"ui_extras.reading_room positive_label {extras.positive_label!r} is not a label key.")
        if isinstance(extras, CameraWallExtra):
            if not isinstance(dl.source, HttpFrameSequencesSource):
                raise ValueError("ui_extras.camera_wall requires an http_frame_sequences source.")
            if extras.positive_label != dl.source.positive_label:
                raise ValueError("ui_extras.camera_wall positive_label must be the source's positive_label.")
            test_cameras = [a.camera for a in dl.source.archives if a.split == "test"]
            if len(test_cameras) < 2:
                raise ValueError("ui_extras.camera_wall needs at least two held-out 'test' camera archives.")
            unknown = [c for c in extras.default_cameras if c not in test_cameras]
            if unknown or len(set(extras.default_cameras)) != len(extras.default_cameras):
                raise ValueError(f"ui_extras.camera_wall default_cameras must be distinct test cameras: {unknown}")
            if len(extras.default_cameras) > extras.wall_size:
                raise ValueError("ui_extras.camera_wall default_cameras is longer than wall_size.")
        return self

    @model_validator(mode="after")
    def _region_map_columns_are_real_features(self) -> ScenarioDefinition:
        """Fail fast if a level's `group_by` or a region's `feature_overrides` key
        doesn't name a real feature — ui-react's RegionMapView would otherwise
        silently send `undefined`/an ignored extra key for that region.
        """
        if not isinstance(self.ui_extras, RegionMapExtra) or self.dataset is None:
            return self
        known = set(self.dataset.feature_columns)
        for level in self.ui_extras.levels:
            if level.group_by is not None and level.group_by not in known:
                raise ValueError(
                    f"ui_extras level {level.key!r}: group_by {level.group_by!r} is not among dataset.feature_columns."
                )
            for region in level.regions:
                unknown = set(region.feature_overrides) - known
                if unknown:
                    raise ValueError(
                        f"ui_extras level {level.key!r} region {region.key!r} "
                        f"feature_overrides {sorted(unknown)} not in dataset.feature_columns."
                    )
        return self

    @model_validator(mode="after")
    def _live_plant_wear_feature_is_real_and_numeric(self) -> ScenarioDefinition:
        """Fail fast if `ui_extras.wear_feature` doesn't name a real numeric
        feature — ui-react's LivePlantView would otherwise silently no-op the aging
        ramp (or crash trying to increment a categorical value).
        """
        if (
            not isinstance(self.ui_extras, LivePlantExtra)
            or self.ui_extras.wear_feature is None
            or self.dataset is None
        ):
            return self
        spec = self.dataset.feature_schema.get(self.ui_extras.wear_feature)
        if spec is None:
            raise ValueError(
                f"ui_extras.wear_feature {self.ui_extras.wear_feature!r} is not among dataset.feature_columns."
            )
        if spec.type != "numeric":
            raise ValueError(
                f"ui_extras.wear_feature {self.ui_extras.wear_feature!r} must be a numeric feature, got {spec.type!r}."
            )
        return self

    @model_validator(mode="after")
    def _process_optimizer_features_are_real_and_numeric(self) -> ScenarioDefinition:
        """Fail fast if a `process_optimizer` block names a feature that isn't a real
        numeric feature, offers a default spec that isn't among its options, or is set
        on a classification scenario — ui-react's ProcessOptimizerView would otherwise
        search over a categorical value, treat a probability as a physical quantity,
        or render a spec selector with no selected entry.
        """
        extras = self.ui_extras
        if not isinstance(extras, ProcessOptimizerExtra) or self.dataset is None:
            return self
        if self.model is not None and self.model.task_type != "regression":
            raise ValueError(
                "ui_extras.process_optimizer requires a regression model (a physical target to keep in spec)."
            )

        def _numeric(feature: str, where: str) -> None:
            spec = self.dataset.feature_schema.get(feature) if self.dataset else None
            if spec is None:
                raise ValueError(f"ui_extras.{where} {feature!r} is not among dataset.feature_columns.")
            if spec.type != "numeric":
                raise ValueError(f"ui_extras.{where} {feature!r} must be a numeric feature, got {spec.type!r}.")

        for feature in extras.controllable:
            _numeric(feature, "controllable")
        for feature in extras.discrete_values:
            if feature not in extras.controllable:
                raise ValueError(f"ui_extras.discrete_values key {feature!r} is not among controllable.")
        for feature in extras.economics.cycle_time.rate_features:
            _numeric(feature, "economics.cycle_time.rate_features")
        if extras.economics.tool_life is not None:
            _numeric(extras.economics.tool_life.feature, "economics.tool_life.feature")
        if extras.wear_feature is not None:
            _numeric(extras.wear_feature, "wear_feature")
            if extras.economics.tool_life is None:
                raise ValueError(
                    "ui_extras.wear_feature is set but economics.tool_life is missing — nothing defines its aging rate."
                )
        if extras.spec_default not in {o.value for o in extras.spec_options}:
            raise ValueError(f"ui_extras.spec_default {extras.spec_default!r} is not among spec_options values.")
        return self

    def _check_example(self, example: ExampleRecord, where: str) -> None:
        """An example record must set every feature, each to a value the form could
        produce — otherwise /predict would 422 (missing column) or score a category
        the model never saw."""
        assert self.dataset is not None
        schema = self.dataset.feature_schema
        missing = [f for f in self.dataset.feature_columns if f not in example.record]
        unknown = sorted(set(example.record) - set(self.dataset.feature_columns))
        if missing or unknown:
            raise ValueError(f"{where} {example.label!r}: missing features {missing}, unknown features {unknown}.")
        for feature, value in example.record.items():
            spec = schema[feature]
            if spec.type == "text" and (not isinstance(value, str) or len(value) > spec.max_length):
                raise ValueError(
                    f"{where} {example.label!r}: {feature} must be text of at most {spec.max_length} chars."
                )
            if spec.type == "categorical" and value not in spec.options:
                raise ValueError(f"{where} {example.label!r}: {feature}={value!r} is not among its options.")
            if spec.type == "numeric" and (isinstance(value, str) or not spec.min <= value <= spec.max):
                raise ValueError(f"{where} {example.label!r}: {feature}={value!r} is outside [{spec.min}, {spec.max}].")

    def _feature_of_type(self, feature: str, expected: str, where: str) -> None:
        assert self.dataset is not None
        spec = self.dataset.feature_schema.get(feature)
        if spec is None:
            raise ValueError(f"{where} {feature!r} is not among dataset.feature_columns.")
        if spec.type != expected:
            raise ValueError(f"{where} {feature!r} must be a {expected} feature, got {spec.type!r}.")

    @model_validator(mode="after")
    def _voyage_explorer_references_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `voyage_explorer` block would leave a person un-berthed (a
        `zone_by` option with no zone), filter on a column that doesn't exist, or run
        on a scenario with no probability to colour people by."""
        extras = self.ui_extras
        if not isinstance(extras, VoyageExplorerExtra) or self.dataset is None:
            return self
        if self.model is None or self.model.task_type != "classification":
            raise ValueError("ui_extras.voyage_explorer requires a classification model (a probability per person).")
        self._feature_of_type(extras.zone_by, "categorical", "ui_extras.voyage_explorer zone_by")
        zone_spec = self.dataset.feature_schema[extras.zone_by]
        assert isinstance(zone_spec, CategoricalFeatureUI)
        zone_keys = [zone.key for zone in extras.zones]
        if sorted(zone_keys) != sorted(zone_spec.options):
            raise ValueError(
                f"ui_extras.voyage_explorer zones {zone_keys} must list each {extras.zone_by!r} option "
                f"{zone_spec.options} exactly once."
            )
        for feature in extras.filters:
            self._feature_of_type(feature, "categorical", "ui_extras.voyage_explorer filters")
        for feature in extras.range_filters:
            self._feature_of_type(feature, "numeric", "ui_extras.voyage_explorer range_filters")
        if extras.name_column is not None and extras.name_column not in self.dataset.display_columns:
            raise ValueError(f"ui_extras.voyage_explorer name_column {extras.name_column!r} is not a display_column.")
        for persona in extras.personas:
            self._check_example(persona, "ui_extras.voyage_explorer persona")
        return self

    @model_validator(mode="after")
    def _risk_watchlist_references_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `risk_watchlist` block would plot a column that isn't there
        (or isn't numeric), roll a feature into two pillars, or leave a probability
        band with no tier — ui-react's RiskWatchlistView would otherwise draw an
        empty axis or silently drop part of an entity's explanation."""
        extras = self.ui_extras
        if not isinstance(extras, RiskWatchlistExtra) or self.dataset is None:
            return self
        if self.model is None or self.model.task_type != "classification":
            raise ValueError("ui_extras.risk_watchlist requires a classification model (a probability per entity).")
        where = "ui_extras.risk_watchlist"
        for feature in (extras.landscape_x, extras.landscape_y, extras.size_feature):
            if feature is not None:
                self._feature_of_type(feature, "numeric", where)
        display = set(self.dataset.display_columns)
        named = [*extras.detail_columns]
        if extras.name_column is not None:
            named.append(extras.name_column)
        if extras.map is not None:
            named += [extras.map.lat_column, extras.map.lon_column]
        unknown = sorted(set(named) - display)
        if unknown:
            raise ValueError(f"{where} columns {unknown} are not dataset.display_columns.")
        self._check_tiers_and_pillars(extras.tiers, extras.pillars, where)
        offer = extras.next_best_offer
        if offer is not None:
            for feature in offer.holdings:
                self._feature_of_type(feature, "numeric", f"{where}.next_best_offer.holdings")
        return self

    def _check_tiers_and_pillars(self, tiers: list[WatchlistTier], pillars: list[WatchlistPillar], where: str) -> None:
        """Tiers must cover every probability (start at 0, strictly increase); a
        pillar may only roll up real features, each into one pillar."""
        assert self.dataset is not None
        thresholds = [tier.min_probability for tier in tiers]
        if thresholds[0] != 0.0 or thresholds != sorted(set(thresholds)):
            raise ValueError(f"{where} tiers must start at 0.0 and strictly increase, got {thresholds}.")
        pillar_features = [f for pillar in pillars for f in pillar.features]
        unknown = sorted(set(pillar_features) - set(self.dataset.feature_columns))
        duplicated = sorted({f for f in pillar_features if pillar_features.count(f) > 1})
        if unknown or duplicated:
            raise ValueError(f"{where} pillars: unknown features {unknown}, features in two pillars {duplicated}.")

    @model_validator(mode="after")
    def _row_triage_has_honest_scores(self) -> ScenarioDefinition:
        """`row_triage` shows real outcomes next to scores, and never calls the model per tick."""
        if not isinstance(self.ui_extras, RowTriageExtra) or self.model is None:
            return self
        if self.model.task_type != "classification" or not self.model.out_of_fold_scores:
            raise ValueError("ui_extras.row_triage requires a classification model with model.out_of_fold_scores.")
        return self

    @model_validator(mode="after")
    def _message_screening_reads_real_columns(self) -> ScenarioDefinition:
        """`message_screening` reveals real outcomes next to scores and draws named columns: fail fast
        on a dishonest score, a missing column or a text field that is not free text."""
        extras = self.ui_extras
        if not isinstance(extras, MessageScreeningExtra) or self.dataset is None or self.model is None:
            return self
        where = "ui_extras.message_screening"
        if self.model.task_type != "classification" or not self.model.out_of_fold_scores:
            raise ValueError(f"{where} requires a classification model with model.out_of_fold_scores.")
        if extras.text_feature not in self.dataset.text_columns():
            raise ValueError(f"{where} text_feature {extras.text_feature!r} must be a `type: text` feature.")
        known = {self.dataset.index_col, *self.dataset.display_columns, *self.dataset.feature_columns}
        unknown = sorted({c for f in extras.fields for c in f.columns} - known)
        if unknown:
            raise ValueError(
                f"{where} fields name columns {unknown} that are not the index, a display column or a feature."
            )
        if extras.typology_column is not None and extras.typology_column not in self.dataset.display_columns:
            raise ValueError(f"{where} typology_column must be a display column (never a model input).")
        return self

    @model_validator(mode="after")
    def _fleet_health_reads_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `fleet_health` block names a column the dataset sample will not carry, or
        asks for a residual a probability cannot give."""
        extras = self.ui_extras
        if not isinstance(extras, FleetHealthExtra) or self.dataset is None or self.model is None:
            return self
        where = "ui_extras.fleet_health"
        if self.model.task_type == "forecast":
            raise ValueError(f"{where} is not available for a forecast scenario.")
        if extras.health.value == "residual" and self.model.task_type != "regression":
            raise ValueError(f"{where} health.value: residual requires a regression model.")
        known = {self.dataset.index_col, *self.dataset.display_columns, *self.dataset.feature_columns}
        for column in (extras.group_column, extras.order_column):
            if column is not None and column not in known:
                raise ValueError(f"{where} column {column!r} is not the index, a display column or a feature.")
        if extras.order_column is not None and extras.group_column is None:
            raise ValueError(f"{where} order_column needs a group_column: it orders the rows within a unit.")
        return self

    @model_validator(mode="after")
    def _network_explorer_has_a_graph_and_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `network_explorer` block has no network to draw, names a
        column that isn't there (or isn't numeric), or leaves a probability band with
        no tier — ui-react's NetworkExplorerView would otherwise render an empty stage
        or silently drop part of a node's explanation."""
        extras = self.ui_extras
        if not isinstance(extras, NetworkExplorerExtra) or self.dataset is None:
            return self
        where = "ui_extras.network_explorer"
        if self.dataset.graph is None:
            raise ValueError(f"{where} requires a `dataset.graph` (the network to draw).")
        if self.model is None or self.model.task_type != "classification":
            raise ValueError(f"{where} requires a classification model (a probability per node).")
        if not self.model.out_of_fold_scores:
            raise ValueError(
                f"{where} requires model.out_of_fold_scores: it reveals every row's real outcome next to its "
                "score, which is only honest for scores from models that never saw that row."
            )
        tie_features = [] if extras.tie_features is None else list(extras.tie_features.model_dump().values())
        for feature in (extras.size_feature, *extras.facts, *tie_features):
            if feature is not None:
                self._feature_of_type(feature, "numeric", where)
        unknown = sorted({extras.name_column, *extras.detail_columns} - set(self.dataset.display_columns))
        if unknown:
            raise ValueError(f"{where} columns {unknown} are not dataset.display_columns.")
        self._check_tiers_and_pillars(extras.tiers, extras.pillars, where)
        if extras.flag_from_tier is not None and extras.flag_from_tier not in {t.label for t in extras.tiers}:
            raise ValueError(f"{where} flag_from_tier {extras.flag_from_tier!r} is not one of the tiers' labels.")
        return self

    @model_validator(mode="after")
    def _dispatch_tower_references_real_features(self) -> ScenarioDefinition:
        """Fail fast if a `dispatch_tower` block would pin a hub the model has never
        seen, move a destination along a feature that isn't numeric, or race a choice
        that isn't a categorical feature — ui-react's DispatchTowerView would otherwise
        score records the model can't read or draw an empty race."""
        extras = self.ui_extras
        if not isinstance(extras, DispatchTowerExtra) or self.dataset is None:
            return self
        where = "ui_extras.dispatch_tower"
        if self.model is None or self.model.task_type != "regression":
            raise ValueError(f"{where} requires a regression model (a predicted duration per shipment).")
        self._feature_of_type(extras.hub_feature, "categorical", f"{where} hub_feature")
        self._feature_of_type(extras.offset_x_feature, "numeric", f"{where} offset_x_feature")
        self._feature_of_type(extras.offset_y_feature, "numeric", f"{where} offset_y_feature")
        for feature in extras.choice_features:
            self._feature_of_type(feature, "categorical", f"{where} choice_features")
        named = [extras.hub_feature, extras.offset_x_feature, extras.offset_y_feature, *extras.choice_features]
        if len(named) != len(set(named)):
            raise ValueError(f"{where}: hub, offset and choice features must all be different features.")
        hub_spec = self.dataset.feature_schema[extras.hub_feature]
        assert isinstance(hub_spec, CategoricalFeatureUI)
        hub_keys = [hub.key for hub in extras.hubs]
        if len(hub_keys) != len(set(hub_keys)) or not set(hub_keys) <= set(hub_spec.options):
            raise ValueError(
                f"{where} hubs {hub_keys} must be distinct {extras.hub_feature!r} options {hub_spec.options}."
            )
        choice_options = {
            option
            for feature in extras.choice_features
            for option in getattr(self.dataset.feature_schema[feature], "options", [])
        }
        unknown_icons = sorted(set(extras.choice_icons) - choice_options)
        if unknown_icons:
            raise ValueError(f"{where} choice_icons {unknown_icons} are not options of the choice features.")
        return self

    @model_validator(mode="after")
    def _case_desk_references_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `case_desk` block has no rules or policy to show, would leave a
        form field off the sheet (or draw one twice), or audits a column the dataset
        doesn't keep — ui-react's CaseDeskView would otherwise render a sheet the
        model can't score."""
        extras = self.ui_extras
        if not isinstance(extras, CaseDeskExtra) or self.dataset is None:
            return self
        where = "ui_extras.case_desk"
        if self.model is None or self.model.task_type != "classification" or self.model.decision_policy is None:
            raise ValueError(f"{where} requires a classification model with a model.decision_policy.")
        if not self.model.out_of_fold_scores:
            raise ValueError(
                f"{where} requires model.out_of_fold_scores: it reveals every application's real resolution next "
                "to its score, which is only honest for scores from models that never saw that row."
            )
        if self.dataset.business_rules is None:
            raise ValueError(f"{where} requires dataset.business_rules (the gate before the model).")
        on_sheet = [f for section in extras.sections for f in section.fields]
        expected = [*self.dataset.feature_columns, *self.dataset.rule_columns]
        duplicated = sorted({f for f in on_sheet if on_sheet.count(f) > 1})
        missing = sorted(set(expected) - set(on_sheet))
        unknown = sorted(set(on_sheet) - set(expected))
        if duplicated or missing or unknown:
            raise ValueError(
                f"{where} sections must list every feature and rule column once: duplicated {duplicated}, "
                f"missing {missing}, unknown {unknown}."
            )
        if extras.name_column is not None and extras.name_column not in self.dataset.display_columns:
            raise ValueError(f"{where} name_column {extras.name_column!r} is not a display_column.")
        not_audited = sorted(set(extras.equity_columns) - set(self.dataset.audit_columns))
        if not_audited:
            raise ValueError(f"{where} equity_columns {not_audited} are not dataset.audit_columns.")
        for computed in extras.computed_fields:
            for feature in (computed.field, computed.numerator, computed.denominator):
                self._feature_of_type(feature, "numeric", f"{where} computed_fields")
        rule_schema = self.dataset.rule_columns
        for persona in extras.personas:
            features = {k: v for k, v in persona.record.items() if k not in rule_schema}
            self._check_example(ExampleRecord(label=persona.label, record=features), f"{where} persona")
            for column, value in persona.record.items():
                spec = rule_schema.get(column)
                if spec is not None and spec.type == "categorical" and value not in spec.options:
                    raise ValueError(f"{where} persona {persona.label!r}: {column}={value!r} is not an option.")
        return self

    @model_validator(mode="after")
    def _money_trail_references_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `money_trail` block has no network to draw, names a column that
        isn't there, treats a non-option as a person type, or repeats a payment format or
        country — ui-react's MoneyTrailView would otherwise render an empty map."""
        extras = self.ui_extras
        if not isinstance(extras, MoneyTrailExtra) or self.dataset is None:
            return self
        where = "ui_extras.money_trail"
        if self.dataset.graph is None:
            raise ValueError(f"{where} requires a `dataset.graph` (the flows to replay).")
        if self.model is None or self.model.task_type != "classification":
            raise ValueError(f"{where} requires a classification model (a probability per holder).")
        if not self.model.out_of_fold_scores:
            raise ValueError(
                f"{where} requires model.out_of_fold_scores: it reveals every row's real outcome next to its "
                "score, which is only honest for scores from models that never saw that row."
            )
        self._feature_of_type(extras.holder_type_feature, "categorical", f"{where} holder_type_feature")
        type_spec = self.dataset.feature_schema[extras.holder_type_feature]
        assert isinstance(type_spec, CategoricalFeatureUI)
        unknown_types = sorted(set(extras.person_types) - set(type_spec.options))
        if unknown_types:
            raise ValueError(f"{where} person_types {unknown_types} are not {extras.holder_type_feature!r} options.")
        for feature in (extras.size_feature, *extras.facts):
            if feature is not None:
                self._feature_of_type(feature, "numeric", where)
        named = {extras.name_column, *extras.detail_columns}
        named |= {c for c in (extras.outcome_detail_column, extras.case_column) if c is not None}
        unknown = sorted(named - set(self.dataset.display_columns))
        if unknown:
            raise ValueError(f"{where} columns {unknown} are not dataset.display_columns.")
        kinds = [flow.kind for flow in extras.flows]
        countries = [country.key for country in extras.countries]
        if len(kinds) != len(set(kinds)) or extras.holding_edge_kind in kinds:
            raise ValueError(f"{where} flows {kinds} must be distinct and differ from the holding edge kind.")
        if len(countries) != len(set(countries)):
            raise ValueError(f"{where} countries {countries} must be distinct.")
        self._check_tiers_and_pillars(extras.tiers, extras.pillars, where)
        if extras.flag_from_tier is not None and extras.flag_from_tier not in {t.label for t in extras.tiers}:
            raise ValueError(f"{where} flag_from_tier {extras.flag_from_tier!r} is not one of the tiers' labels.")
        return self

    @model_validator(mode="after")
    def _shipment_globe_references_real_columns(self) -> ScenarioDefinition:
        """Fail fast if a `shipment_globe` block would draw an arc from a column that
        isn't there, re-plan a feature the model doesn't read (or with an option it has
        never seen), or leave a probability band with no tier."""
        extras = self.ui_extras
        if not isinstance(extras, ShipmentGlobeExtra) or self.dataset is None:
            return self
        where = "ui_extras.shipment_globe"
        if self.model is None or self.model.task_type != "classification":
            raise ValueError(f"{where} requires a classification model (a probability per shipment).")
        if not self.model.out_of_fold_scores:
            raise ValueError(
                f"{where} requires model.out_of_fold_scores: it reveals every row's real outcome next to its "
                "score, which is only honest for scores from models that never saw that row."
            )
        display = set(self.dataset.display_columns)
        named = [
            extras.name_column,
            *extras.detail_columns,
            extras.origin_lat_column,
            extras.origin_lon_column,
            extras.origin_label_column,
            extras.destination_lat_column,
            extras.destination_lon_column,
            extras.date_column,
        ]
        if extras.outcome_detail_column is not None:
            named.append(extras.outcome_detail_column)
        unknown = sorted(set(named) - display)
        if unknown:
            raise ValueError(f"{where} columns {unknown} are not dataset.display_columns.")
        if extras.destination_label_column not in display | set(self.dataset.feature_columns):
            raise ValueError(f"{where} destination_label_column {extras.destination_label_column!r} is not a column.")
        if extras.mode_feature is not None:
            self._feature_of_type(extras.mode_feature, "categorical", f"{where} mode_feature")
            mode_spec = self.dataset.feature_schema[extras.mode_feature]
            assert isinstance(mode_spec, CategoricalFeatureUI)
            unknown_icons = sorted(set(extras.mode_icons) - set(mode_spec.options))
            if unknown_icons:
                raise ValueError(f"{where} mode_icons {unknown_icons} are not {extras.mode_feature!r} options.")
        elif extras.mode_icons:
            raise ValueError(f"{where} mode_icons needs a mode_feature.")
        if extras.size_feature is not None:
            self._feature_of_type(extras.size_feature, "numeric", f"{where} size_feature")
        self._check_tiers_and_pillars(extras.tiers, [], where)
        if extras.flag_from_tier is not None and extras.flag_from_tier not in {t.label for t in extras.tiers}:
            raise ValueError(f"{where} flag_from_tier {extras.flag_from_tier!r} is not one of the tiers' labels.")
        for lever in extras.levers:
            spec = self.dataset.feature_schema.get(lever.feature)
            if spec is None:
                raise ValueError(f"{where} lever {lever.feature!r} is not among dataset.feature_columns.")
            if lever.deltas is not None and spec.type != "numeric":
                raise ValueError(f"{where} lever {lever.feature!r} has deltas but is not a numeric feature.")
            if lever.deltas is None and not isinstance(spec, CategoricalFeatureUI):
                raise ValueError(f"{where} lever {lever.feature!r} needs deltas (it is not categorical).")
            if lever.options is not None and isinstance(spec, CategoricalFeatureUI):
                unknown_options = sorted(set(lever.options) - set(spec.options))
                if unknown_options:
                    raise ValueError(
                        f"{where} lever {lever.feature!r} options {unknown_options} are not feature options."
                    )
        return self

    @model_validator(mode="after")
    def _rubric_check_scores_a_real_text_feature(self) -> ScenarioDefinition:
        """The rubric check also runs the description through the model as its text
        feature — so that must be a real `type: text` feature, and keys must be unique."""
        check = self.rubric_check
        if check is None:
            return self
        if self.kind != "tabular_ml" or self.dataset is None or check.text_feature not in self.dataset.text_columns():
            raise ValueError("rubric_check.text_feature must be a `type: text` feature of a tabular_ml scenario.")
        keys = [b.key for b in (*check.positive, *check.negative)]
        if len(keys) != len(set(keys)):
            raise ValueError("rubric_check behaviour keys must be unique across positive and negative.")
        return self

    @model_validator(mode="after")
    def _text_challenger_needs_a_text_feature(self) -> ScenarioDefinition:
        """A sentence-embedding challenger only makes sense with free text to embed."""
        if self.model is None or self.model.text_challenger is None:
            return self
        if self.dataset is None or not self.dataset.text_columns():
            raise ValueError("model.text_challenger requires a `type: text` feature in dataset.feature_schema.")
        return self

    def story_tabs(self) -> set[str]:
        """The tab names a story may link to in this scenario's workspace (see StoryConfig), by kind."""
        tabs = {"overview"}
        if self.kind == "tabular_ml":
            tabs |= {"data", "assistant", "model"}
            if self.tutorial is not None:
                tabs.add("tutorial")
            if self.ui_extras is not None:
                tabs.add("extra")
            for extra in self.extra_models:
                tabs.add(f"model:{extra.id}")
                if extra.ui_extras is not None:
                    tabs.add(f"extra:{extra.id}")
        elif self.kind == "conversational_rag":
            tabs.add("assistant")  # the chat, with its knowledge graph beside it when there is one
            if isinstance(self.ui_extras, SourceLibraryExtra):
                tabs.add("library")
            if isinstance(self.ui_extras, ArchitectureMapExtra):
                tabs.add("architecture")
        elif self.kind == "assisted_form":
            tabs.add("assistant")  # the form and the assistant filling it
            if isinstance(self.ui_extras, CaseTrackerExtra):
                tabs.add("cases")
        elif self.kind == "deep_learning":
            tabs |= {"data", "predict", "insights"}
            if self.ui_extras is not None:
                tabs.add("extra")
        elif self.kind == "data_product" and self.data_product is not None:
            tabs |= {"assistant", "tour", "data", "flow", "dashboards", "explore", "quality"}
            if self.data_product.apps.insights is not None:
                tabs.add("insights")
            if self.data_product.apps.storefront is not None:
                tabs.add("shop")
        if self.mcp is not None and self.mcp.expose:
            tabs.add("mcp")
        return tabs

    @model_validator(mode="after")
    def _story_references_real_tabs_and_models(self) -> ScenarioDefinition:
        """Every tab a story links to must exist in this scenario's workspace (its kind's tabs, see `story_tabs`),
        a demo step's `section` only picks a tabular model tab's half, and every model it describes is one of the
        scenario's models (`main` alone for the other kinds)."""
        story = self.story
        if story is None:
            return self
        extras = {m.id for m in self.extra_models}
        tabs = self.story_tabs()
        linked = [(f"flow step {step.title!r}", step.tab) for step in story.flow if step.tab is not None]
        if story.demo is not None:
            linked += [(f"demo step {step.title!r}", step.tab) for step in story.demo.steps]
        for where, tab in linked:
            if tab not in tabs:
                raise ValueError(f"story {where}: tab {tab!r} is not one of this scenario's tabs {sorted(tabs)}.")
        for step in story.demo.steps if story.demo is not None else []:
            if step.section is not None and not (self.kind == "tabular_ml" and step.tab.startswith("model")):
                raise ValueError(f"story demo step {step.title!r}: `section` applies to a model tab only.")
        for model in story.models:
            if model.model != "main" and model.model not in extras:
                raise ValueError(f"story model {model.model!r} is neither 'main' nor an extra_models id.")
        return self

    @model_validator(mode="after")
    def _tutorial_references_real_columns(self) -> ScenarioDefinition:
        """A tutorial is tabular_ml-only (its widgets read prediction's endpoints); its
        charts must name real columns and its examples must be scoreable."""
        tutorial = self.tutorial
        if tutorial is None:
            return self
        if self.kind != "tabular_ml" or self.dataset is None:
            raise ValueError("`tutorial` is only available for kind='tabular_ml' scenarios.")
        for step in tutorial.steps:
            for chart in step.charts:
                check_chart_columns(chart, self.dataset, f"tutorial step {step.title!r}")
            if "top_terms" in step.widgets and not self.dataset.text_columns():
                raise ValueError(f"tutorial step {step.title!r} shows top_terms but the dataset has no text feature.")
            if "examples" in step.widgets and not tutorial.examples:
                raise ValueError(
                    f"tutorial step {step.title!r} shows the examples widget but tutorial.examples is empty."
                )
        for example in tutorial.examples:
            self._check_example(example, "tutorial example")
        return self

    @model_validator(mode="after")
    def _classification_needs_a_retrieval_source(self) -> ScenarioDefinition:
        """A form that classifies via RAG needs something to retrieve against —
        fail fast at load time rather than the agent silently having no tool for it.
        """
        needs_retrieval = self.form is not None and self.form.classification_field is not None
        if needs_retrieval and (self.documents is None or self.vector_store is None):
            raise ValueError(
                "form.classification_field is set but documents/vector_store is missing — "
                "classification needs a document catalog to retrieve against."
            )
        return self

    @model_validator(mode="after")
    def _documents_tool_is_a_tabular_assistant_tool(self) -> ScenarioDefinition:
        """`documents.tool` is how a tabular_ml scenario's assistant searches documents —
        and the only way it does: such a scenario's documents need the tool, a vector
        store to search, and plain chunk retrieval (graph retrieval lives in rag-agent).
        """
        documents = self.documents
        tool = documents.tool if documents is not None else None
        if self.kind not in ("tabular_ml", "data_product"):
            if tool is not None:
                raise ValueError("documents.tool is only available for kind='tabular_ml'/'data_product' scenarios.")
            return self
        if documents is None:
            if self.vector_store is not None:
                raise ValueError("vector_store is set but documents is missing.")
            return self
        if tool is None or self.vector_store is None:
            raise ValueError(f"A {self.kind} scenario's documents need documents.tool and a vector_store.")
        if documents.knowledge_graph is not None:
            raise ValueError(f"documents.knowledge_graph is not available for kind={self.kind!r} scenarios.")
        if tool.name in TABULAR_ASSISTANT_TOOL_NAMES:
            raise ValueError(f"documents.tool.name {tool.name!r} clashes with a built-in assistant tool.")
        return self

    @model_validator(mode="after")
    def _mcp_matches_kind(self) -> ScenarioDefinition:
        """A door exposes its kind's tools; a document door reads what the scenario already indexed."""
        if self.mcp is None:
            return self
        allowed = MCP_TOOLS_BY_KIND.get(self.kind)
        if allowed is None:
            raise ValueError(f"mcp is not available for kind={self.kind!r} scenarios (docs/adr/0019).")
        unknown = [tool for tool in self.mcp.expose if tool not in allowed]
        if unknown:
            raise ValueError(f"mcp.expose: {unknown} are not {self.kind} tools (one of {list(allowed)}).")
        if self.mcp.consume and self.kind != "conversational_rag":
            raise ValueError("mcp.consume is only available for kind='conversational_rag' scenarios.")
        if self.kind == "conversational_rag" and self.mcp.expose and self.vector_store is None:
            raise ValueError("mcp needs a vector_store: its tools read the scenario's indexed documents.")
        if self.kind == "tabular_ml":
            drought = [tool for tool in self.mcp.expose if tool in MCP_DROUGHT_TOOLS]
            if drought and self.analysis_toolset != "drought_watch":
                raise ValueError(f"mcp.expose: {drought} need analysis_toolset: drought_watch.")
            task = self.model.task_type if self.model is not None else None
            if "score_record" in self.mcp.expose and task not in ("classification", "regression"):
                raise ValueError("mcp.expose: score_record scores one record, for a classifier or a regressor only.")
        return self

    @model_validator(mode="after")
    def _private_stays_local(self) -> ScenarioDefinition:
        """A private scenario lives in `scenarios/private_<...>/`, the folder pattern .gitignore leaves out, and only
        a private scenario may use that prefix: the slug names the folder, so neither can slip into the repository."""
        if (self.industry == "private") != self.slug.startswith("private_"):
            raise ValueError("industry: private and a slug starting with 'private_' go together (see .gitignore).")
        return self

    @classmethod
    def load(cls, path: Path) -> ScenarioDefinition:
        """Parse and validate a single `scenario.yaml` file."""
        raw = yaml.safe_load(path.read_text())
        return cls.model_validate(raw)


def expand_model_views(definitions: dict[str, ScenarioDefinition]) -> dict[str, ScenarioDefinition]:
    """`resolve_scenarios`' result with every model of every scenario, by address (docs/adr/0018)."""
    return {address: view for definition in definitions.values() for address, view in definition.model_views().items()}


def load_all(scenarios_dir: Path) -> list[ScenarioDefinition]:
    """Load every `scenario.yaml` under `scenarios_dir` (one subdirectory per scenario)."""
    return [ScenarioDefinition.load(p) for p in sorted(scenarios_dir.glob("*/scenario.yaml"))]


def resolve_scenarios(scenarios_dir: Path, raw_scenarios_env: str, kind: str) -> dict[str, ScenarioDefinition]:
    """Resolve a `SCENARIOS` env var (comma-separated slugs; empty/unset = "all") to a
    `{slug: ScenarioDefinition}` dict filtered to the given `kind`.

    One consolidated `prediction`/`assistant`/`rag-agent`/`etl-tabular`/`training`/
    `etl-vectorize` instance loads/processes every scenario this resolves to — see
    the root plan's "Consolidation mechanism" decision for why.

    Only files whose raw `kind` matches are validated at all: `scenarios/` is mounted
    live into every service, so a service must never fail to start because *another*
    kind's scenario uses schema it doesn't know yet (e.g. a newly added `kind`, deployed
    before this service's image is rebuilt). platform-registry's `load_all` stays strict.
    """
    wanted = {slug.strip() for slug in raw_scenarios_env.split(",") if slug.strip()}
    definitions = {}
    for path in sorted(scenarios_dir.glob("*/scenario.yaml")):
        raw = yaml.safe_load(path.read_text())
        if not isinstance(raw, dict) or raw.get("kind") != kind:
            continue
        definition = ScenarioDefinition.model_validate(raw)
        if not wanted or definition.slug in wanted:
            definitions[definition.slug] = definition
    return definitions
